"""Inline keyboard builders for FSM steps."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from src.db.models import Model, ModelColor

# Callback data prefixes
CB_CANCEL = "add:cancel"
CB_BACK = "add:back"


def _nav_row() -> list[InlineKeyboardButton]:
    return [
        InlineKeyboardButton(text="← Назад", callback_data=CB_BACK),
        InlineKeyboardButton(text="✕ Отмена", callback_data=CB_CANCEL),
    ]


def brand_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="Apple", callback_data="brand:Apple")
    builder.button(text="Samsung", callback_data="brand:Samsung")
    builder.adjust(2)
    builder.row(InlineKeyboardButton(text="✕ Отмена", callback_data=CB_CANCEL))
    return builder.as_markup()


def lineup_kb(models: list[Model]) -> InlineKeyboardMarkup:
    """Show unique lineups extracted from model short_name (e.g. '12', '13', '16')."""
    builder = InlineKeyboardBuilder()
    seen = []
    for m in models:
        # Extract lineup number: "16 Pro Max" → "16", "12 mini" → "12"
        parts = m.short_name.split()
        lineup = parts[0] if parts else m.short_name
        if lineup not in seen:
            seen.append(lineup)
            builder.button(text=f"iPhone {lineup}", callback_data=f"lineup:{lineup}")
    builder.adjust(2)
    builder.row(*_nav_row())
    return builder.as_markup()


def models_kb(models: list[Model], page: int = 0, per_page: int = 8) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    start = page * per_page
    page_models = models[start : start + per_page]

    for m in page_models:
        builder.button(text=m.short_name, callback_data=f"model:{m.id}")
    builder.adjust(2)

    # Pagination
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="◀️", callback_data=f"model_page:{page - 1}"))
    if start + per_page < len(models):
        nav.append(InlineKeyboardButton(text="▶️", callback_data=f"model_page:{page + 1}"))
    if nav:
        builder.row(*nav)

    builder.row(*_nav_row())
    return builder.as_markup()


def storage_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for gb in [128, 256, 512, 1024]:
        label = "1TB" if gb == 1024 else f"{gb}"
        builder.button(text=label, callback_data=f"storage:{gb}")
    builder.adjust(4)
    builder.row(*_nav_row())
    return builder.as_markup()


def colors_kb(colors: list[ModelColor]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for c in colors:
        builder.button(text=c.color_name, callback_data=f"color:{c.color_name}")
    builder.adjust(2)
    builder.row(*_nav_row())
    return builder.as_markup()


def condition_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for val in ["7", "7.5", "8", "8.5", "9", "9.5", "10"]:
        builder.button(text=val, callback_data=f"condition:{val}")
    builder.adjust(4)
    builder.row(*_nav_row())
    return builder.as_markup()


def sim_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="Sim+eSim", callback_data="sim:sim_esim")
    builder.button(text="2 eSim", callback_data="sim:dual_esim")
    builder.button(text="2 Sim", callback_data="sim:dual_sim")
    builder.adjust(3)
    builder.row(*_nav_row())
    return builder.as_markup()


def defects_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="Пропустить", callback_data="defects:skip")
    builder.row(*_nav_row())
    return builder.as_markup()


def media_done_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Готово", callback_data="media:done")
    builder.row(*_nav_row())
    return builder.as_markup()


def preview_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="📤 Опубликовать в канал", callback_data="preview:publish")
    builder.button(text="📋 Скопировать текст", callback_data="preview:copy")
    builder.button(text="✏️ Изменить", callback_data="preview:edit")
    builder.adjust(1)
    return builder.as_markup()


def edit_field_kb() -> InlineKeyboardMarkup:
    """Choose which field to re-edit from preview."""
    builder = InlineKeyboardBuilder()
    fields = [
        ("Бренд", "editfield:brand"),
        ("Линейка", "editfield:lineup"),
        ("Модель", "editfield:model"),
        ("Память", "editfield:storage"),
        ("Цвет", "editfield:color"),
        ("Состояние", "editfield:condition"),
        ("АКБ", "editfield:battery"),
        ("Цена", "editfield:price"),
        ("SIM", "editfield:sim_type"),
        ("Дефекты", "editfield:defects"),
        ("Медиа", "editfield:media"),
    ]
    for label, cb in fields:
        builder.button(text=label, callback_data=cb)
    builder.adjust(2)
    builder.row(InlineKeyboardButton(text="← К превью", callback_data="editfield:back"))
    return builder.as_markup()
