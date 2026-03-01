from dataclasses import dataclass, field, asdict
from typing import Optional
from datetime import datetime, timezone


@dataclass
class PropertyListing:
    # Identity
    listing_id: str
    source: str  # "oikotie" | "etuovi"
    url: str

    # Location
    city: str
    district: Optional[str] = None
    postal_code: Optional[str] = None
    address: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None

    # Property attributes
    property_type: Optional[str] = None  # "kerrostalo", "omakotitalo", etc.
    rooms: Optional[int] = None
    room_configuration: Optional[str] = None  # "3h+k+s"
    size_sqm: Optional[float] = None
    lot_size_sqm: Optional[float] = None
    build_year: Optional[int] = None
    floor: Optional[int] = None
    floors_total: Optional[int] = None
    condition: Optional[str] = None

    # Financials
    price_eur: Optional[int] = None
    debt_free_price_eur: Optional[int] = None
    monthly_charge_eur: Optional[float] = None
    price_per_sqm: Optional[float] = None  # auto-computed

    # Metadata
    description: Optional[str] = None
    image_url: Optional[str] = None
    published_at: Optional[str] = None
    scraped_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    broker_name: Optional[str] = None

    def __post_init__(self):
        if self.price_eur and self.size_sqm and self.size_sqm > 0:
            self.price_per_sqm = round(self.price_eur / self.size_sqm, 2)

    def to_dict(self) -> dict:
        return asdict(self)

    def to_summary(self) -> str:
        parts = [
            f"[{self.source.upper()}]",
            self.address or self.city,
            f"{self.rooms}h" if self.rooms else "",
            f"{self.size_sqm}m²" if self.size_sqm else "",
            f"{self.price_eur:,}€" if self.price_eur else "Price N/A",
            f"({self.price_per_sqm:.0f}€/m²)" if self.price_per_sqm else "",
            f"Built {self.build_year}" if self.build_year else "",
        ]
        return "  ".join(p for p in parts if p)
