import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from src.db.base import Base


class DeviceStatus(str, enum.Enum):
    draft = "draft"
    active = "active"
    sold = "sold"
    archived = "archived"


class SimType(str, enum.Enum):
    sim_esim = "sim_esim"
    dual_esim = "dual_esim"
    dual_sim = "dual_sim"


class MediaKind(str, enum.Enum):
    video = "video"
    photo = "photo"


class ManagerRole(str, enum.Enum):
    admin = "admin"
    manager = "manager"


# ---------- Models catalog ----------


class Model(Base):
    __tablename__ = "models"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    brand: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    short_name: Mapped[str] = mapped_column(String(50), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    colors: Mapped[list["ModelColor"]] = relationship(back_populates="model", lazy="selectin")
    devices: Mapped[list["Device"]] = relationship(back_populates="model")


class ModelColor(Base):
    __tablename__ = "model_colors"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    model_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("models.id", ondelete="CASCADE"), nullable=False
    )
    color_name: Mapped[str] = mapped_column(String(50), nullable=False)
    color_hex: Mapped[str] = mapped_column(String(7), nullable=False)

    model: Mapped["Model"] = relationship(back_populates="colors")

    __table_args__ = (
        UniqueConstraint("model_id", "color_name", name="uq_model_color"),
    )


# ---------- Managers ----------


class Manager(Base):
    __tablename__ = "managers"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tg_user_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    role: Mapped[ManagerRole] = mapped_column(Enum(ManagerRole), default=ManagerRole.manager)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    devices: Mapped[list["Device"]] = relationship(back_populates="created_by_manager")
    audit_logs: Mapped[list["AuditLog"]] = relationship(back_populates="manager")


# ---------- Devices ----------


class Device(Base):
    __tablename__ = "devices"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    model_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("models.id"), nullable=False
    )
    storage_gb: Mapped[int] = mapped_column(Integer, nullable=False)
    color: Mapped[str] = mapped_column(String(50), nullable=False)
    condition: Mapped[float] = mapped_column(Numeric(3, 1), nullable=False)
    battery_pct: Mapped[int] = mapped_column(Integer, nullable=False)
    price_usd: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    sim_type: Mapped[SimType] = mapped_column(Enum(SimType), nullable=False)
    defects: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[DeviceStatus] = mapped_column(
        Enum(DeviceStatus), default=DeviceStatus.draft, nullable=False
    )
    channel_message_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("managers.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    sold_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    model: Mapped["Model"] = relationship(back_populates="devices", lazy="selectin")
    created_by_manager: Mapped["Manager"] = relationship(back_populates="devices", lazy="selectin")
    media: Mapped[list["DeviceMedia"]] = relationship(
        back_populates="device", lazy="selectin", order_by="DeviceMedia.order"
    )


class DeviceMedia(Base):
    __tablename__ = "device_media"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    device_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[MediaKind] = mapped_column(Enum(MediaKind), nullable=False)
    tg_file_id: Mapped[str] = mapped_column(String(200), nullable=False)
    storage_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    order: Mapped[int] = mapped_column(Integer, default=0)

    device: Mapped["Device"] = relationship(back_populates="media")


# ---------- Settings ----------


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)


# ---------- Audit log ----------


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    manager_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("managers.id"), nullable=False
    )
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    device_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("devices.id"), nullable=True
    )
    payload: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    manager: Mapped["Manager"] = relationship(back_populates="audit_logs")
