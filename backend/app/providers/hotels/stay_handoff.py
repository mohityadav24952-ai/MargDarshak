"""Stay search handoff (D-035): a stay planned for a city without a chosen mapped property. No inventory, no
prices: it opens a public hotel search on Booking.com with the city, dates, guests and rooms filled in."""

from __future__ import annotations

from datetime import date
from urllib.parse import urlencode

from app.domain.enums import Mode, Provenance
from app.providers.base import Capability, CapabilityNotSupported, ProviderAdapter, SearchResult


def stay_search_url(city_name: str, check_in: date, check_out: date, guests: int, rooms: int) -> str:
    q = {
        "ss": city_name,
        "checkin": check_in.isoformat(),
        "checkout": check_out.isoformat(),
        "group_adults": guests,
        "no_rooms": rooms,
        "group_children": 0,
    }
    return "https://www.booking.com/searchresults.html?" + urlencode(q)


def stay_provenance() -> dict[str, dict]:
    src = "stay_handoff"
    return {
        "schedule": {"label": str(Provenance.STATIC), "source": src, "note": "dates you chose"},
        "price": {
            "label": str(Provenance.UNAVAILABLE),
            "source": src,
            "note": "prices are on the provider's site",
        },
        "availability": {"label": str(Provenance.UNAVAILABLE), "source": src},
        "booking": {"label": str(Provenance.HANDOFF), "source": src},
    }


class StayHandoffAdapter(ProviderAdapter):
    id = "stay_handoff"
    mode = Mode.HOTEL
    display_name = "Hotel search (handoff)"
    capabilities = Capability.HANDOFF
    default_provenance = Provenance.HANDOFF

    async def search(self, q) -> SearchResult:  # stays are planned on a journey, never searched here
        raise CapabilityNotSupported("stay_handoff has no search; it only links to a provider search.")
