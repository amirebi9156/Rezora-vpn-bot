from sqlalchemy import Integer, String, Text, DateTime, Boolean, ForeignKey, Numeric, Table, Column
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func
from app.db import Base

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tg_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at = mapped_column(DateTime(timezone=True), server_default=func.now())

class Panel(Base):
    __tablename__ = "panels"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_tg_id: Mapped[int] = mapped_column(Integer, index=True)
    label: Mapped[str] = mapped_column(String(100))
    base_url: Mapped[str] = mapped_column(String(255))
    api_token_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    username_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    password_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    priority: Mapped[int] = mapped_column(Integer, default=100)
    currency: Mapped[str] = mapped_column(String(10), default="IRT")
    created_at = mapped_column(DateTime(timezone=True), server_default=func.now())
    plans = relationship("Plan", back_populates="panel", cascade="all, delete-orphan")
    inbounds = relationship("Inbound", back_populates="panel", cascade="all, delete-orphan")

class Inbound(Base):
    __tablename__ = "inbounds"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    panel_id: Mapped[int] = mapped_column(ForeignKey("panels.id", ondelete="CASCADE"))
    tag: Mapped[str] = mapped_column(String(100))
    protocol: Mapped[str] = mapped_column(String(30))
    listen: Mapped[str | None] = mapped_column(String(100), nullable=True)
    port: Mapped[str | None] = mapped_column(String(30), nullable=True)
    panel = relationship("Panel", back_populates="inbounds")

plan_inbounds = Table(
    "plan_inbounds", Base.metadata,
    Column("plan_id", ForeignKey("plans.id", ondelete="CASCADE"), primary_key=True),
    Column("inbound_id", ForeignKey("inbounds.id", ondelete="CASCADE"), primary_key=True),
)

class Plan(Base):
    __tablename__ = "plans"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    panel_id: Mapped[int] = mapped_column(ForeignKey("panels.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    duration_days: Mapped[int] = mapped_column(Integer)
    data_gb: Mapped[int] = mapped_column(Integer)
    price: Mapped[Numeric] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(10), default="IRT")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at = mapped_column(DateTime(timezone=True), server_default=func.now())
    panel = relationship("Panel", back_populates="plans")
    inbounds = relationship("Inbound", secondary=plan_inbounds)

class Order(Base):
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_tg_id: Mapped[int] = mapped_column(Integer, index=True)
    plan_id: Mapped[int | None] = mapped_column(ForeignKey("plans.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    provider: Mapped[str] = mapped_column(String(30))
    amount: Mapped[Numeric] = mapped_column(Numeric(12,2))
    currency: Mapped[str] = mapped_column(String(10), default="IRT")
    provider_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at = mapped_column(DateTime(timezone=True), server_default=func.now())

class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(20), default="created")
    raw_cb_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified_at = mapped_column(DateTime(timezone=True), nullable=True)
