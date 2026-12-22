from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.db import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Medicine(Base):
    __tablename__ = "medicines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    medicine_name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    brand_name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    generic_name: Mapped[str | None] = mapped_column(String(160), nullable=True, index=True)
    category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utcnow
    )

    inventory_records = relationship(
        "PharmacyInventory", back_populates="medicine", cascade="all, delete-orphan"
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "medicine_name": self.medicine_name,
            "brand_name": self.brand_name,
            "generic_name": self.generic_name,
            "category": self.category,
            "description": self.description,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class SearchHistory(Base):
    __tablename__ = "search_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    medicine_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("medicines.id", ondelete="SET NULL"), nullable=True
    )
    search_query: Mapped[str | None] = mapped_column(String(160), nullable=True)
    searched_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utcnow
    )

    user = relationship("User", back_populates="search_history")
    medicine = relationship("Medicine")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "medicine_id": self.medicine_id,
            "search_query": self.search_query
            or (self.medicine.medicine_name if self.medicine else ""),
            "medicine": self.medicine.to_dict() if self.medicine else None,
            "searched_at": self.searched_at.isoformat() if self.searched_at else None,
        }
