"""Render channel post and summary post from Jinja2 templates."""

from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from src.db.models import Device, SimType

TEMPLATES_DIR = Path(__file__).resolve().parent.parent.parent / "templates"

_env = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)), autoescape=False)

SIM_LABELS: dict[SimType, str] = {
    SimType.sim_esim: "sim+esim",
    SimType.dual_esim: "2 eSim",
    SimType.dual_sim: "2 sim",
}


def render_channel_post(device: Device) -> str:
    template = _env.get_template("channel_post.j2")
    storage_label = "1TB" if device.storage_gb == 1024 else f"{device.storage_gb}"
    return template.render(
        model_short=device.model.short_name,
        storage_label=storage_label,
        color=device.color,
        sim_label=SIM_LABELS.get(device.sim_type, device.sim_type.value),
        condition=device.condition,
        battery=device.battery_pct,
        defects=device.defects,
        price_usd=int(device.price_usd),
    ).strip()


def render_channel_post_from_data(
    model_short: str,
    storage_gb: int,
    color: str,
    sim_type: str,
    condition: float,
    battery: int,
    defects: str | None,
    price_usd: int,
) -> str:
    """Render post from raw FSM data (before device is saved)."""
    template = _env.get_template("channel_post.j2")
    storage_label = "1TB" if storage_gb == 1024 else f"{storage_gb}"
    sim_label = SIM_LABELS.get(SimType(sim_type), sim_type)
    return template.render(
        model_short=model_short,
        storage_label=storage_label,
        color=color,
        sim_label=sim_label,
        condition=condition,
        battery=battery,
        defects=defects,
        price_usd=price_usd,
    ).strip()


def render_summary_post(
    groups: list[tuple[str, list[Device]]],
    site_url: str,
    max_length: int = 4096,
) -> str:
    template = _env.get_template("summary_post.j2")
    text = template.render(groups=groups, site_url=site_url).strip()

    if len(text) <= max_length:
        return text

    # Truncate and add link
    suffix = f"\n\n… Полный список на сайте → {site_url}"
    return text[: max_length - len(suffix)] + suffix
