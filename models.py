from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from database import Base


def utc_now():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(120), unique=True, index=True, nullable=False)
    full_name = Column(String(100), nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    menus = relationship("KitchenMenu", back_populates="owner", cascade="all, delete-orphan")


class KitchenMenu(Base):
    __tablename__ = "kitchen_menus"

    id = Column(Integer, primary_key=True, index=True)
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(120), nullable=False)
    target_servings = Column(Integer, nullable=False, default=1)
    # Status valid: draft -> active -> completed | archived
    status = Column(String(20), nullable=False, default="draft")
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    owner = relationship("User", back_populates="menus")
    items = relationship("MenuItem", back_populates="menu", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="menu", cascade="all, delete-orphan")


class MenuItem(Base):
    __tablename__ = "menu_items"
    __table_args__ = (
        UniqueConstraint("menu_id", "name", name="uq_menu_item_name"),
    )

    id = Column(Integer, primary_key=True, index=True)
    menu_id = Column(Integer, ForeignKey("kitchen_menus.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    quantity = Column(Float, nullable=False)
    unit = Column(String(24), nullable=False)
    is_prepared = Column(Boolean, nullable=False, default=False)

    menu = relationship("KitchenMenu", back_populates="items")


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    menu_id = Column(Integer, ForeignKey("kitchen_menus.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_name = Column(String(100), nullable=False)
    servings = Column(Integer, nullable=False, default=1)
    note = Column(String(255), default="", nullable=False)
    # Status pesanan: pending -> cooking -> ready | cancelled
    status = Column(String(20), default="pending", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    menu = relationship("KitchenMenu", back_populates="orders")