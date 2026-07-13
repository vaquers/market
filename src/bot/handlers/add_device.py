"""FSM handler for /add command — step-by-step device creation."""

import logging
import uuid
from decimal import Decimal

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InputMediaPhoto,
    InputMediaVideo,
    Message,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from src.bot.keyboards import (
    CB_BACK,
    CB_CANCEL,
    brand_kb,
    colors_kb,
    condition_kb,
    defects_kb,
    edit_field_kb,
    lineup_kb,
    media_done_kb,
    models_kb,
    preview_kb,
    sim_kb,
    storage_kb,
)
from src.bot.post_renderer import render_channel_post_from_data
from src.bot.states.add_device import AddDeviceFSM
from src.config import settings
from src.db.base import async_session
from src.db.models import (
    AuditLog,
    Device,
    DeviceMedia,
    DeviceStatus,
    Manager,
    MediaKind,
    Model,
    SimType,
)

logger = logging.getLogger(__name__)
router = Router()


# ---------- Helpers ----------


def _header(data: dict) -> str:
    """Build progress header from FSM data."""
    parts = []
    if data.get("model_short"):
        parts.append(data["model_short"])
    if data.get("storage_gb"):
        gb = data["storage_gb"]
        parts.append("1TB" if gb == 1024 else f"{gb}")
    if data.get("color"):
        parts.append(data["color"])
    if data.get("condition"):
        parts.append(f"{data['condition']}/10")
    if data.get("battery"):
        parts.append(f"АКБ {data['battery']}%")
    if data.get("price_usd"):
        parts.append(f"{data['price_usd']} у.е.")
    return " · ".join(parts)


def _step_text(data: dict, prompt: str) -> str:
    header = _header(data)
    if header:
        return f"<b>{header}</b>\n\n{prompt}"
    return prompt


async def _edit_or_send(
    target: Message | CallbackQuery, text: str, markup, data: dict, state: FSMContext
) -> None:
    """Edit existing bot message or send new one. Track message_id in state."""
    msg_id = data.get("bot_message_id")
    chat_id = target.message.chat.id if isinstance(target, CallbackQuery) else target.chat.id

    bot: Bot = target.bot  # type: ignore[assignment]
    try:
        if msg_id:
            await bot.edit_message_text(
                text=text, chat_id=chat_id, message_id=msg_id,
                reply_markup=markup, parse_mode="HTML",
            )
        else:
            raise ValueError("no msg")
    except Exception:
        # Send new message
        if isinstance(target, CallbackQuery):
            sent = await target.message.answer(text, reply_markup=markup, parse_mode="HTML")
        else:
            sent = await target.answer(text, reply_markup=markup, parse_mode="HTML")
        await state.update_data(bot_message_id=sent.message_id)


# ---------- /add entry ----------


@router.message(Command("add"))
async def cmd_add(message: Message, state: FSMContext, manager: Manager) -> None:
    await state.clear()
    await state.set_state(AddDeviceFSM.brand)

    sent = await message.answer(
        _step_text({}, "Выберите бренд:"), reply_markup=brand_kb(), parse_mode="HTML"
    )
    await state.update_data(bot_message_id=sent.message_id, manager_id=str(manager.id))


# ---------- Cancel / Back ----------


@router.callback_query(F.data == CB_CANCEL)
async def on_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("❌ Добавление отменено.")
    await callback.answer()


@router.callback_query(F.data == CB_BACK)
async def on_back(callback: CallbackQuery, state: FSMContext) -> None:
    current = await state.get_state()
    data = await state.get_data()

    # State ordering for back navigation
    steps = [
        AddDeviceFSM.brand,
        AddDeviceFSM.lineup,
        AddDeviceFSM.model,
        AddDeviceFSM.storage,
        AddDeviceFSM.color,
        AddDeviceFSM.condition,
        AddDeviceFSM.battery,
        AddDeviceFSM.price,
        AddDeviceFSM.sim_type,
        AddDeviceFSM.defects,
        AddDeviceFSM.media,
    ]
    state_names = [s.state for s in steps]

    if current not in state_names:
        await callback.answer()
        return

    idx = state_names.index(current)
    if idx == 0:
        await state.clear()
        await callback.message.edit_text("❌ Добавление отменено.")
        await callback.answer()
        return

    prev_state = steps[idx - 1]
    await state.set_state(prev_state)
    await callback.answer()

    # Re-render previous step
    await _render_step(callback, state, prev_state, data)


async def _render_step(
    callback: CallbackQuery, state: FSMContext, step: str, data: dict
) -> None:
    """Re-render a given step."""
    if step == AddDeviceFSM.brand.state:
        text = _step_text(data, "Выберите бренд:")
        await callback.message.edit_text(text, reply_markup=brand_kb(), parse_mode="HTML")

    elif step == AddDeviceFSM.lineup.state:
        models = await _get_models(data.get("brand", "Apple"))
        text = _step_text(data, "Выберите линейку:")
        await callback.message.edit_text(
            text, reply_markup=lineup_kb(models), parse_mode="HTML"
        )

    elif step == AddDeviceFSM.model.state:
        models = await _get_models(data.get("brand", "Apple"))
        lineup = data.get("lineup", "")
        filtered = [m for m in models if m.short_name.split()[0] == lineup]
        text = _step_text(data, "Выберите модель:")
        await callback.message.edit_text(
            text, reply_markup=models_kb(filtered), parse_mode="HTML"
        )

    elif step == AddDeviceFSM.storage.state:
        text = _step_text(data, "Объём памяти:")
        await callback.message.edit_text(text, reply_markup=storage_kb(), parse_mode="HTML")

    elif step == AddDeviceFSM.color.state:
        colors = await _get_colors(data.get("model_id", ""))
        text = _step_text(data, "Цвет:")
        await callback.message.edit_text(text, reply_markup=colors_kb(colors), parse_mode="HTML")

    elif step == AddDeviceFSM.condition.state:
        text = _step_text(data, "Состояние (из 10):")
        await callback.message.edit_text(text, reply_markup=condition_kb(), parse_mode="HTML")

    elif step == AddDeviceFSM.battery.state:
        text = _step_text(data, "Введите % аккумулятора (1–100):")
        await callback.message.edit_text(text, reply_markup=None, parse_mode="HTML")

    elif step == AddDeviceFSM.price.state:
        text = _step_text(data, "Введите цену в у.е.:")
        await callback.message.edit_text(text, reply_markup=None, parse_mode="HTML")

    elif step == AddDeviceFSM.sim_type.state:
        text = _step_text(data, "Тип SIM:")
        await callback.message.edit_text(text, reply_markup=sim_kb(), parse_mode="HTML")

    elif step == AddDeviceFSM.defects.state:
        text = _step_text(data, "Дефекты (текстом или пропустите):")
        await callback.message.edit_text(text, reply_markup=defects_kb(), parse_mode="HTML")

    elif step == AddDeviceFSM.media.state:
        count = len(data.get("media_files", []))
        text = _step_text(data, f"Пришлите фото/видео. Загружено: {count}\nНажмите Готово.")
        await callback.message.edit_text(text, reply_markup=media_done_kb(), parse_mode="HTML")


# ---------- Step handlers ----------


async def _get_models(brand: str) -> list[Model]:
    async with async_session() as session:
        result = await session.execute(
            select(Model)
            .where(Model.brand == brand, Model.is_active.is_(True))
            .order_by(Model.sort_order)
        )
        return list(result.scalars().all())


async def _get_colors(model_id: str):
    async with async_session() as session:
        result = await session.execute(
            select(Model).where(Model.id == uuid.UUID(model_id)).options(selectinload(Model.colors))
        )
        model = result.scalar_one_or_none()
        return model.colors if model else []


# Step 1: Brand
@router.callback_query(AddDeviceFSM.brand, F.data.startswith("brand:"))
async def on_brand(callback: CallbackQuery, state: FSMContext) -> None:
    brand = callback.data.split(":", 1)[1]
    await state.update_data(brand=brand)
    await state.set_state(AddDeviceFSM.lineup)
    await callback.answer()

    data = await state.get_data()
    models = await _get_models(brand)
    text = _step_text(data, "Выберите линейку:")
    await callback.message.edit_text(text, reply_markup=lineup_kb(models), parse_mode="HTML")


# Step 2: Lineup
@router.callback_query(AddDeviceFSM.lineup, F.data.startswith("lineup:"))
async def on_lineup(callback: CallbackQuery, state: FSMContext) -> None:
    lineup = callback.data.split(":", 1)[1]
    await state.update_data(lineup=lineup)
    await state.set_state(AddDeviceFSM.model)
    await callback.answer()

    data = await state.get_data()
    all_models = await _get_models(data["brand"])
    filtered = [m for m in all_models if m.short_name.split()[0] == lineup]
    text = _step_text(data, "Выберите модель:")
    await callback.message.edit_text(text, reply_markup=models_kb(filtered), parse_mode="HTML")


# Step 3: Model (with pagination)
@router.callback_query(AddDeviceFSM.model, F.data.startswith("model_page:"))
async def on_model_page(callback: CallbackQuery, state: FSMContext) -> None:
    page = int(callback.data.split(":", 1)[1])
    data = await state.get_data()
    all_models = await _get_models(data["brand"])
    lineup = data.get("lineup", "")
    filtered = [m for m in all_models if m.short_name.split()[0] == lineup]
    text = _step_text(data, "Выберите модель:")
    await callback.message.edit_text(
        text, reply_markup=models_kb(filtered, page=page), parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(AddDeviceFSM.model, F.data.startswith("model:"))
async def on_model(callback: CallbackQuery, state: FSMContext) -> None:
    model_id = callback.data.split(":", 1)[1]
    # Fetch model name
    async with async_session() as session:
        result = await session.execute(select(Model).where(Model.id == uuid.UUID(model_id)))
        model = result.scalar_one()

    await state.update_data(model_id=model_id, model_short=model.short_name, model_name=model.name)
    await state.set_state(AddDeviceFSM.storage)
    await callback.answer()

    data = await state.get_data()
    text = _step_text(data, "Объём памяти:")
    await callback.message.edit_text(text, reply_markup=storage_kb(), parse_mode="HTML")


# Step 3: Storage
@router.callback_query(AddDeviceFSM.storage, F.data.startswith("storage:"))
async def on_storage(callback: CallbackQuery, state: FSMContext) -> None:
    gb = int(callback.data.split(":", 1)[1])
    await state.update_data(storage_gb=gb)
    await state.set_state(AddDeviceFSM.color)
    await callback.answer()

    data = await state.get_data()
    colors = await _get_colors(data["model_id"])
    text = _step_text(data, "Цвет:")
    await callback.message.edit_text(text, reply_markup=colors_kb(colors), parse_mode="HTML")


# Step 4: Color
@router.callback_query(AddDeviceFSM.color, F.data.startswith("color:"))
async def on_color(callback: CallbackQuery, state: FSMContext) -> None:
    color = callback.data.split(":", 1)[1]
    await state.update_data(color=color)
    await state.set_state(AddDeviceFSM.condition)
    await callback.answer()

    data = await state.get_data()
    text = _step_text(data, "Состояние (из 10):")
    await callback.message.edit_text(text, reply_markup=condition_kb(), parse_mode="HTML")


# Step 5: Condition
@router.callback_query(AddDeviceFSM.condition, F.data.startswith("condition:"))
async def on_condition(callback: CallbackQuery, state: FSMContext) -> None:
    condition = float(callback.data.split(":", 1)[1])
    await state.update_data(condition=condition)
    await state.set_state(AddDeviceFSM.battery)
    await callback.answer()

    data = await state.get_data()
    text = _step_text(data, "Введите % аккумулятора (1–100):")
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="← Назад", callback_data=CB_BACK),
        InlineKeyboardButton(text="✕ Отмена", callback_data=CB_CANCEL),
    )
    await callback.message.edit_text(text, reply_markup=builder.as_markup(), parse_mode="HTML")


# Step 6: Battery (text input)
@router.message(AddDeviceFSM.battery)
async def on_battery_text(message: Message, state: FSMContext) -> None:
    try:
        val = int(message.text.strip())
        if not 1 <= val <= 100:
            raise ValueError
    except (ValueError, TypeError):
        await message.answer("⚠️ Введите число от 1 до 100.")
        return

    await message.delete()
    await state.update_data(battery=val)
    await state.set_state(AddDeviceFSM.price)

    data = await state.get_data()
    text = _step_text(data, "Введите цену в у.е.:")
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="← Назад", callback_data=CB_BACK),
        InlineKeyboardButton(text="✕ Отмена", callback_data=CB_CANCEL),
    )

    bot_msg_id = data.get("bot_message_id")
    if bot_msg_id:
        await message.bot.edit_message_text(
            text=text, chat_id=message.chat.id, message_id=bot_msg_id,
            reply_markup=builder.as_markup(), parse_mode="HTML",
        )
    else:
        sent = await message.answer(text, reply_markup=builder.as_markup(), parse_mode="HTML")
        await state.update_data(bot_message_id=sent.message_id)


# Step 7: Price (text input)
@router.message(AddDeviceFSM.price)
async def on_price_text(message: Message, state: FSMContext) -> None:
    try:
        val = int(message.text.strip())
        if val <= 0:
            raise ValueError
    except (ValueError, TypeError):
        await message.answer("⚠️ Введите положительное число.")
        return

    await message.delete()
    await state.update_data(price_usd=val)
    await state.set_state(AddDeviceFSM.sim_type)

    data = await state.get_data()
    text = _step_text(data, "Тип SIM:")
    bot_msg_id = data.get("bot_message_id")
    if bot_msg_id:
        await message.bot.edit_message_text(
            text=text, chat_id=message.chat.id, message_id=bot_msg_id,
            reply_markup=sim_kb(), parse_mode="HTML",
        )


# Step 8: SIM type
@router.callback_query(AddDeviceFSM.sim_type, F.data.startswith("sim:"))
async def on_sim(callback: CallbackQuery, state: FSMContext) -> None:
    sim = callback.data.split(":", 1)[1]
    await state.update_data(sim_type=sim)
    await state.set_state(AddDeviceFSM.defects)
    await callback.answer()

    data = await state.get_data()
    text = _step_text(data, "Дефекты (текстом или пропустите):")
    await callback.message.edit_text(text, reply_markup=defects_kb(), parse_mode="HTML")


# Step 9: Defects
@router.callback_query(AddDeviceFSM.defects, F.data == "defects:skip")
async def on_defects_skip(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(defects=None)
    await state.set_state(AddDeviceFSM.media)
    await callback.answer()

    data = await state.get_data()
    text = _step_text(data, "Пришлите фото/видео. Загружено: 0\nНажмите Готово.")
    await callback.message.edit_text(text, reply_markup=media_done_kb(), parse_mode="HTML")


@router.message(AddDeviceFSM.defects)
async def on_defects_text(message: Message, state: FSMContext) -> None:
    await message.delete()
    await state.update_data(defects=message.text.strip())
    await state.set_state(AddDeviceFSM.media)

    data = await state.get_data()
    text = _step_text(data, "Пришлите фото/видео. Загружено: 0\nНажмите Готово.")
    bot_msg_id = data.get("bot_message_id")
    if bot_msg_id:
        await message.bot.edit_message_text(
            text=text, chat_id=message.chat.id, message_id=bot_msg_id,
            reply_markup=media_done_kb(), parse_mode="HTML",
        )


# Step 10: Media (collect files)
@router.message(AddDeviceFSM.media, F.video)
async def on_media_video(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    media_files = data.get("media_files", [])
    media_files.append({"kind": "video", "tg_file_id": message.video.file_id})
    await state.update_data(media_files=media_files)
    await message.delete()

    data = await state.get_data()
    count = len(data["media_files"])
    text = _step_text(data, f"Пришлите фото/видео. Загружено: {count}\nНажмите Готово.")
    bot_msg_id = data.get("bot_message_id")
    if bot_msg_id:
        await message.bot.edit_message_text(
            text=text, chat_id=message.chat.id, message_id=bot_msg_id,
            reply_markup=media_done_kb(), parse_mode="HTML",
        )


@router.message(AddDeviceFSM.media, F.photo)
async def on_media_photo(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    media_files = data.get("media_files", [])
    # Take largest photo size
    media_files.append({"kind": "photo", "tg_file_id": message.photo[-1].file_id})
    await state.update_data(media_files=media_files)
    await message.delete()

    data = await state.get_data()
    count = len(data["media_files"])
    text = _step_text(data, f"Пришлите фото/видео. Загружено: {count}\nНажмите Готово.")
    bot_msg_id = data.get("bot_message_id")
    if bot_msg_id:
        await message.bot.edit_message_text(
            text=text, chat_id=message.chat.id, message_id=bot_msg_id,
            reply_markup=media_done_kb(), parse_mode="HTML",
        )


@router.callback_query(AddDeviceFSM.media, F.data == "media:done")
async def on_media_done(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    media_files = data.get("media_files", [])
    if not media_files:
        await callback.answer("Добавьте хотя бы одно фото или видео.", show_alert=True)
        return

    await state.set_state(AddDeviceFSM.preview)
    await callback.answer()
    await _show_preview(callback.message, state, data)


# ---------- Preview ----------


async def _show_preview(message: Message, state: FSMContext, data: dict) -> None:
    post_text = render_channel_post_from_data(
        model_short=data["model_short"],
        storage_gb=data["storage_gb"],
        color=data["color"],
        sim_type=data["sim_type"],
        condition=data["condition"],
        battery=data["battery"],
        defects=data.get("defects"),
        price_usd=data["price_usd"],
    )
    media_count = len(data.get("media_files", []))
    text = f"<b>Превью поста:</b>\n\n<pre>{post_text}</pre>\n\n📎 Медиа: {media_count}"
    await message.edit_text(text, reply_markup=preview_kb(), parse_mode="HTML")


# Preview: Copy text
@router.callback_query(AddDeviceFSM.preview, F.data == "preview:copy")
async def on_preview_copy(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    post_text = render_channel_post_from_data(
        model_short=data["model_short"],
        storage_gb=data["storage_gb"],
        color=data["color"],
        sim_type=data["sim_type"],
        condition=data["condition"],
        battery=data["battery"],
        defects=data.get("defects"),
        price_usd=data["price_usd"],
    )
    await callback.message.answer(f"<code>{post_text}</code>", parse_mode="HTML")
    await callback.answer()

    # Save device as active without channel_message_id
    await _save_device(state, data, channel_message_id=None, bot=callback.bot)
    await callback.message.edit_text("✅ Устройство сохранено (без публикации в канал).")
    await state.clear()


# Preview: Edit field
@router.callback_query(AddDeviceFSM.preview, F.data == "preview:edit")
async def on_preview_edit(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.message.edit_text(
        "Что изменить?", reply_markup=edit_field_kb(), parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("editfield:"))
async def on_editfield(callback: CallbackQuery, state: FSMContext) -> None:
    field = callback.data.split(":", 1)[1]
    data = await state.get_data()

    if field == "back":
        await state.set_state(AddDeviceFSM.preview)
        await _show_preview(callback.message, state, data)
        await callback.answer()
        return

    # Map field to state
    field_to_state = {
        "brand": AddDeviceFSM.brand,
        "lineup": AddDeviceFSM.lineup,
        "model": AddDeviceFSM.model,
        "storage": AddDeviceFSM.storage,
        "color": AddDeviceFSM.color,
        "condition": AddDeviceFSM.condition,
        "battery": AddDeviceFSM.battery,
        "price": AddDeviceFSM.price,
        "sim_type": AddDeviceFSM.sim_type,
        "defects": AddDeviceFSM.defects,
        "media": AddDeviceFSM.media,
    }
    target_state = field_to_state.get(field)
    if target_state:
        await state.set_state(target_state)
        await _render_step(callback, state, target_state.state, data)
    await callback.answer()


# Preview: Publish to channel
@router.callback_query(AddDeviceFSM.preview, F.data == "preview:publish")
async def on_preview_publish(callback: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()

    # Idempotency: disable button immediately
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer("Публикуем...")

    # Build media group
    media_files = data.get("media_files", [])
    post_text = render_channel_post_from_data(
        model_short=data["model_short"],
        storage_gb=data["storage_gb"],
        color=data["color"],
        sim_type=data["sim_type"],
        condition=data["condition"],
        battery=data["battery"],
        defects=data.get("defects"),
        price_usd=data["price_usd"],
    )

    channel_message_id = None
    try:
        if len(media_files) == 1:
            item = media_files[0]
            if item["kind"] == "video":
                msg = await bot.send_video(
                    chat_id=settings.channel_id,
                    video=item["tg_file_id"],
                    caption=post_text,
                )
            else:
                msg = await bot.send_photo(
                    chat_id=settings.channel_id,
                    photo=item["tg_file_id"],
                    caption=post_text,
                )
            channel_message_id = msg.message_id
        else:
            media_group = []
            for i, item in enumerate(media_files):
                caption = post_text if i == 0 else None
                if item["kind"] == "video":
                    media_group.append(
                        InputMediaVideo(media=item["tg_file_id"], caption=caption)
                    )
                else:
                    media_group.append(
                        InputMediaPhoto(media=item["tg_file_id"], caption=caption)
                    )
            msgs = await bot.send_media_group(
                chat_id=settings.channel_id, media=media_group
            )
            channel_message_id = msgs[0].message_id

    except Exception as e:
        logger.error(f"Failed to publish to channel: {e}")
        await callback.message.answer(
            f"⚠️ Не удалось опубликовать в канал: {e}\nУстройство сохранено в БД."
        )

    await _save_device(state, data, channel_message_id=channel_message_id, bot=bot)

    status_text = "✅ Опубликовано в канал!" if channel_message_id else "✅ Сохранено (без поста)."
    await callback.message.edit_text(status_text)
    await state.clear()

    # Trigger summary rebuild
    if channel_message_id:
        from src.bot.handlers.summary import rebuild_summary
        await rebuild_summary(bot)


# ---------- Save device to DB ----------


async def _save_device(
    state: FSMContext, data: dict, channel_message_id: int | None, bot: Bot | None = None
) -> Device:
    device_id = uuid.uuid4()

    # Download media files
    from src.bot.media_downloader import download_and_store

    media_urls: list[str | None] = []
    if bot:
        for i, item in enumerate(data.get("media_files", [])):
            url = await download_and_store(bot, item["tg_file_id"], str(device_id), i)
            media_urls.append(url)
    else:
        media_urls = [None] * len(data.get("media_files", []))

    async with async_session() as session:
        device = Device(
            id=device_id,
            model_id=uuid.UUID(data["model_id"]),
            storage_gb=data["storage_gb"],
            color=data["color"],
            condition=Decimal(str(data["condition"])),
            battery_pct=data["battery"],
            price_usd=Decimal(str(data["price_usd"])),
            sim_type=SimType(data["sim_type"]),
            defects=data.get("defects"),
            status=DeviceStatus.active,
            channel_message_id=channel_message_id,
            created_by=uuid.UUID(data["manager_id"]),
        )
        session.add(device)

        # Save media
        for i, item in enumerate(data.get("media_files", [])):
            media = DeviceMedia(
                id=uuid.uuid4(),
                device_id=device.id,
                kind=MediaKind(item["kind"]),
                tg_file_id=item["tg_file_id"],
                storage_url=media_urls[i] if i < len(media_urls) else None,
                order=i,
            )
            session.add(media)

        # Flush to satisfy FK before audit log
        await session.flush()

        # Audit log
        audit = AuditLog(
            manager_id=uuid.UUID(data["manager_id"]),
            action="device_created",
            device_id=device.id,
            payload={"channel_message_id": channel_message_id},
        )
        session.add(audit)

        await session.commit()
        return device
