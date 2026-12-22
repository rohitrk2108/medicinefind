from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, Numeric, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.db import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


AVAILABILITY_RANK = {
    "In Stock": 0,
    "Low Stock": 1,
    "Availability Not Confirmed": 2,
    "Out of Stock": 3,
}


def compute_availability_status(
    quantity: int,
    last_updated: datetime | None = None,
    confirmed: bool = True,
    stale_days: int = 7,
) -> str:
    """Apply required pharmacy stock rules:
    - In Stock: quantity > 10
    - Low Stock: 1 <= quantity <= 10
    - Out of Stock: quantity == 0
    - Availability Not Confirmed: unconfirmed or stale (> stale_days)
    """
    if not confirmed:
        return "Availability Not Confirmed"
    if last_updated is not None:
        cutoff = _utcnow() - timedelta(days=stale_days)
        if last_updated < cutoff:
            return "Availability Not Confirmed"
    if quantity > 10:
        return "In Stock"
    if 1 <= quantity <= 10:
        return "Low Stock"
    return "Out of Stock"


def format_relative_time(dt: datetime | None) -> str:
    if dt is None:
        return "Unknown"
    delta = _utcnow() - dt
    seconds = max(0, int(delta.total_seconds()))
    if seconds < 60:
        return "Just now"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} min{'s' if minutes != 1 else ''} ago"
    hours = minutes // 60
    if hours < 24:
        return f"{hours} hour{'s' if hours != 1 else ''} ago"
    days = hours // 24
    return f"{days} day{'s' if days != 1 else ''} ago"


class PharmacyInventory(Base):
    __tablename__ = "pharmacy_inventory"
    __table_args__ = (
        UniqueConstraint("pharmacy_id", "medicine_id", name="uq_pharmacy_medicine"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pharmacy_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("pharmacies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    medicine_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("medicines.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    price: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    last_updated: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utcnow, onupdate=_utcnow
    )
    availability_status: Mapped[str] = mapped_column(
        Enum(
            "In Stock",
            "Low Stock",
            "Out of Stock",
            "Availability Not Confirmed",
            name="availability_status_enum",
        ),
        nullable=False,
        default="Availability Not Confirmed",
        index=True,
    )

    pharmacy = relationship("Pharmacy", back_populates="inventory_items")
    medicine = relationship("Medicine", back_populates="inventory_records")

    def effective_status(self, stale_days: int = 7) -> tuple[str, bool]:
        """Compute live effective status considering staleness."""
        is_confirmed = self.availability_status != "Availability Not Confirmed"
        is_stale = False
        if self.last_updated is not None:
            if self.last_updated < (_utcnow() - timedelta(days=stale_days)):
                is_stale = True
        status = compute_availability_status(
            quantity=self.quantity,
            last_updated=self.last_updated,
            confirmed=is_confirmed,
            stale_days=stale_days,
        )
        return status, is_stale

    def to_dict(
        self,
        user_lat: float | None = None,
        user_lng: float | None = None,
        stale_days: int = 7,
    ) -> dict:
        status, is_stale = self.effective_status(stale_days=stale_days)
        pharm_dict = (
            self.pharmacy.to_dict(user_lat=user_lat, user_lng=user_lng)
            if self.pharmacy
            else None
        )
        med_dict = self.medicine.to_dict() if self.medicine else None
        return {
            "id": self.id,
            "pharmacy_id": self.pharmacy_id,
            "medicine_id": self.medicine_id,
            "quantity": int(self.quantity),
            "price": float(self.price) if self.price is not None else None,
            "availability_status": status,
            "stored_status": self.availability_status,
            "is_stale": is_stale,
            "last_updated": self.last_updated.isoformat() if self.last_updated else None,
            "last_updated_relative": format_relative_time(self.last_updated),
            "confirmation_notice": "Please contact the pharmacy to confirm availability before visiting.",
            "pharmacy": pharm_dict,
            "medicine": med_dict,
        }
