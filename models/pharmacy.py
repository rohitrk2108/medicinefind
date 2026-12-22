from __future__ import annotations

import math
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.db import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# Reference coordinate lookup for manual location fallback when geolocation is denied
KNOWN_LOCATION_COORDS: dict[str, tuple[float, float, str]] = {
    "bengaluru": (12.9716, 77.5946, "Bengaluru Central"),
    "bangalore": (12.9716, 77.5946, "Bengaluru Central"),
    "560001": (12.9716, 77.5946, "MG Road / Central Bengaluru (560001)"),
    "indiranagar": (12.9784, 77.6408, "Indiranagar, Bengaluru"),
    "560038": (12.9784, 77.6408, "Indiranagar (560038)"),
    "koramangala": (12.9352, 77.6245, "Koramangala, Bengaluru"),
    "560034": (12.9352, 77.6245, "Koramangala (560034)"),
    "560095": (12.9352, 77.6245, "Koramangala 6th Block (560095)"),
    "jayanagar": (12.9299, 77.5824, "Jayanagar, Bengaluru"),
    "560011": (12.9299, 77.5824, "Jayanagar (560011)"),
    "whitefield": (12.9698, 77.7500, "Whitefield, Bengaluru"),
    "560066": (12.9698, 77.7500, "Whitefield (560066)"),
    "malleshwaram": (13.0031, 77.5643, "Malleshwaram, Bengaluru"),
    "560003": (13.0031, 77.5643, "Malleshwaram (560003)"),
    "hsr": (12.9121, 77.6446, "HSR Layout, Bengaluru"),
    "hsr layout": (12.9121, 77.6446, "HSR Layout, Bengaluru"),
    "560102": (12.9121, 77.6446, "HSR Layout (560102)"),
}


def haversine_km(
    lat1: float, lon1: float, lat2: float, lon2: float
) -> float:
    """Compute great-circle distance in kilometers between two lat/lng points."""
    r = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def resolve_manual_location_coords(query: str | None) -> tuple[float, float, str] | None:
    """Match a city, locality, or PIN code string to approximate coordinates if known."""
    if not query:
        return None
    cleaned = query.strip().lower()
    if cleaned in KNOWN_LOCATION_COORDS:
        return KNOWN_LOCATION_COORDS[cleaned]
    for key, val in KNOWN_LOCATION_COORDS.items():
        if key in cleaned:
            return val
    return None


class Pharmacy(Base):
    __tablename__ = "pharmacies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    pharmacy_name: Mapped[str] = mapped_column(String(160), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    email: Mapped[str] = mapped_column(String(190), nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    pincode: Mapped[str] = mapped_column(String(12), nullable=False, index=True)
    latitude: Mapped[float | None] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[float | None] = mapped_column(Numeric(9, 6), nullable=True)
    registration_number: Mapped[str] = mapped_column(
        String(80), unique=True, nullable=False
    )
    approval_status: Mapped[str] = mapped_column(
        Enum("pending", "approved", "rejected", name="pharmacy_approval_enum"),
        nullable=False,
        default="pending",
        index=True,
    )
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utcnow
    )

    owner = relationship("User", back_populates="pharmacies")
    inventory_items = relationship(
        "PharmacyInventory", back_populates="pharmacy", cascade="all, delete-orphan"
    )
    approval_logs = relationship(
        "PharmacyApprovalLog",
        back_populates="pharmacy",
        cascade="all, delete-orphan",
        order_by="PharmacyApprovalLog.created_at.desc()",
    )

    def to_dict(
        self,
        user_lat: float | None = None,
        user_lng: float | None = None,
        include_owner: bool = False,
    ) -> dict:
        lat = float(self.latitude) if self.latitude is not None else None
        lng = float(self.longitude) if self.longitude is not None else None
        distance_km = None
        if (
            user_lat is not None
            and user_lng is not None
            and lat is not None
            and lng is not None
        ):
            distance_km = haversine_km(user_lat, user_lng, lat, lng)

        data = {
            "id": self.id,
            "owner_user_id": self.owner_user_id,
            "pharmacy_name": self.pharmacy_name,
            "phone": self.phone,
            "email": self.email,
            "address": self.address,
            "city": self.city,
            "pincode": self.pincode,
            "latitude": lat,
            "longitude": lng,
            "registration_number": self.registration_number,
            "approval_status": self.approval_status,
            "is_verified": bool(self.is_verified),
            "distance_km": distance_km,
            "google_maps_url": (
                f"https://www.google.com/maps/dir/?api=1&destination={lat},{lng}"
                if lat is not None and lng is not None
                else f"https://www.google.com/maps/search/?api=1&query={self.pharmacy_name}+{self.address}+{self.city}"
            ),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_owner and self.owner:
            data["owner_name"] = self.owner.full_name
            data["owner_active"] = bool(self.owner.is_active)
        return data


class PharmacyApprovalLog(Base):
    __tablename__ = "pharmacy_approval_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pharmacy_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("pharmacies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    admin_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    action: Mapped[str] = mapped_column(
        Enum("approved", "rejected", "verified", "updated", name="approval_action_enum"),
        nullable=False,
    )
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utcnow
    )

    pharmacy = relationship("Pharmacy", back_populates="approval_logs")
    admin = relationship("User")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "pharmacy_id": self.pharmacy_id,
            "pharmacy_name": self.pharmacy.pharmacy_name if self.pharmacy else None,
            "admin_id": self.admin_id,
            "admin_name": self.admin.full_name if self.admin else None,
            "action": self.action,
            "remarks": self.remarks,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
