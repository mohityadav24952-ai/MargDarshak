"""D-015 destination-aware heritage backdrops (Wikimedia Commons photos with attribution)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

BackdropTier = Literal["city", "nearby", "corridor", "origin", "state"]


class HeritagePhoto(BaseModel):
    file_title: str
    image_url: str  # desktop: 1920 px Commons thumbnail (or the original when smaller)
    mobile_url: str  # 960 px Commons thumbnail, cropped in the browser around the focal point
    preview_url: str  # 500 px, for a blurred placeholder
    source_page: str
    author: str
    license: str
    license_url: str | None = None
    attribution: str  # "Photo: <author> · Wikimedia Commons · <licence>"
    width: int
    height: int
    focal_x: float = 0.5  # 0–1, centre of architectural detail (edge energy); CSS object-position
    focal_y: float = 0.5
    tone_brightness: float = 1.0  # mild correction from the image check, clamped to 0.94–1.08
    tone_contrast: float = 1.0


class HeritageBackdrop(BaseModel):
    site_id: str
    site_name: str
    category: str
    district: str | None = None
    state: str | None = None
    place: str  # caption line, e.g. "Jaipur, Rajasthan"
    tier: (
        BackdropTier  # relation to the journey: destination city, ≤200 km, route corridor, origin, same state
    )
    distance_km: float
    is_unesco: bool = False
    provenance: Literal["STATIC"] = "STATIC"
    photo: HeritagePhoto


class HeritageBackdropResponse(BaseModel):
    destination_id: str
    destination_name: str
    items: list[HeritageBackdrop]
