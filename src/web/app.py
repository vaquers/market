"""FastAPI web application — catalog, device card, sold archive."""

from pathlib import Path

from fastapi import FastAPI, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from src.config import settings
from src.db.base import async_session
from src.db.models import Device, DeviceStatus, Model, Setting

app = FastAPI(title=settings.site_name)

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
STATIC_DIR = Path(__file__).resolve().parent / "static"

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Serve uploaded media
MEDIA_DIR = Path(settings.local_media_path)
MEDIA_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=str(MEDIA_DIR)), name="media")


async def _get_rate() -> float:
    async with async_session() as session:
        result = await session.execute(
            select(Setting).where(Setting.key == "usd_byn_rate")
        )
        s = result.scalar_one_or_none()
        return float(s.value) if s else 3.25  # fallback




async def _get_models() -> list[Model]:
    async with async_session() as session:
        result = await session.execute(
            select(Model).where(Model.is_active.is_(True)).order_by(Model.sort_order)
        )
        return list(result.scalars().all())


@app.get("/", response_class=HTMLResponse)
async def catalog(
    request: Request,
    model: str = Query(""),
    storage: str = Query(""),
    price_min: str = Query(""),
    price_max: str = Query(""),
    battery_min: str = Query(""),
    condition_min: str = Query(""),
    sort: str = Query("newest"),
):
    # Parse optional numeric filters (empty string = None)
    storage_val = int(storage) if storage else None
    price_min_val = int(price_min) if price_min else None
    price_max_val = int(price_max) if price_max else None
    battery_min_val = int(battery_min) if battery_min else None
    condition_min_val = float(condition_min) if condition_min else None
    query = (
        select(Device)
        .where(Device.status == DeviceStatus.active)
        .options(selectinload(Device.model), selectinload(Device.media))
    )

    if model:
        query = query.where(Device.model_id == model)
    if storage_val:
        query = query.where(Device.storage_gb == storage_val)
    if price_min_val:
        query = query.where(Device.price_usd >= price_min_val)
    if price_max_val:
        query = query.where(Device.price_usd <= price_max_val)
    if battery_min_val:
        query = query.where(Device.battery_pct >= battery_min_val)
    if condition_min_val:
        query = query.where(Device.condition >= condition_min_val)

    if sort == "price_asc":
        query = query.order_by(Device.price_usd.asc())
    elif sort == "price_desc":
        query = query.order_by(Device.price_usd.desc())
    else:
        query = query.order_by(Device.created_at.desc())

    async with async_session() as session:
        result = await session.execute(query)
        devices = list(result.scalars().all())

    rate = await _get_rate()
    models = await _get_models()

    filters = {
        "model": model, "storage": storage_val,
        "price_min": price_min_val, "price_max": price_max_val,
        "battery_min": battery_min_val, "condition_min": condition_min_val,
        "sort": sort,
    }
    return templates.TemplateResponse(
        request, "catalog.html",
        context={
            "devices": devices,
            "rate": rate,
            "models": models,
            "filters": filters,
        },
    )


@app.get("/device/{slug}", response_class=HTMLResponse)
async def device_page(request: Request, slug: str):
    # slug format: model-slug-uuid (last segment is id)
    parts = slug.rsplit("-", 5)  # UUID has 5 groups
    # Try to extract UUID from end
    device_id = None
    # Simple approach: last 36 chars might be UUID
    if len(slug) >= 36:
        maybe_uuid = slug[-36:]
        try:
            import uuid
            device_id = uuid.UUID(maybe_uuid)
        except ValueError:
            pass

    if not device_id:
        # Fallback: try entire slug as UUID
        try:
            import uuid
            device_id = uuid.UUID(slug)
        except ValueError:
            from fastapi.responses import RedirectResponse
            return RedirectResponse("/")

    async with async_session() as session:
        result = await session.execute(
            select(Device)
            .where(Device.id == device_id)
            .options(selectinload(Device.model), selectinload(Device.media))
        )
        device = result.scalar_one_or_none()

    if not device:
        from fastapi.responses import RedirectResponse
        return RedirectResponse("/")

    rate = await _get_rate()

    # Build Telegram deep link
    storage_label = "1TB" if device.storage_gb == 1024 else f"{device.storage_gb}"
    tg_text = (
        f"Здравствуйте! Интересует {device.model.name} {storage_label} "
        f"{device.color} за {int(device.price_usd)} у.е."
    )
    import urllib.parse
    tg_link = f"https://t.me/market_chanel_minsk?text={urllib.parse.quote(tg_text)}"

    return templates.TemplateResponse(
        request, "device.html",
        context={"device": device, "rate": rate, "tg_link": tg_link},
    )


@app.get("/sold", response_class=HTMLResponse)
async def sold_archive(request: Request):
    from datetime import datetime, timedelta, timezone

    month_ago = datetime.now(timezone.utc) - timedelta(days=30)

    async with async_session() as session:
        result = await session.execute(
            select(Device)
            .where(Device.status == DeviceStatus.sold, Device.sold_at >= month_ago)
            .options(selectinload(Device.model))
            .order_by(Device.sold_at.desc())
            .limit(50)
        )
        devices = list(result.scalars().all())

    return templates.TemplateResponse(
        request, "sold.html",
        context={"devices": devices, "count": len(devices)},
    )
