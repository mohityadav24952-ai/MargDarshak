"""Stays added to a journey (D-035): the city-level stay snapshot is a handoff with no price or availability."""

from datetime import date
from urllib.parse import parse_qs, urlparse

import pytest

from app.errors import ValidationFailed
from app.providers.hotels.stay_handoff import stay_search_url
from app.services.hotel_service import city_stay_snapshot


def test_city_stay_is_a_handoff_with_no_price():
    s = city_stay_snapshot("city:delhi", "Delhi", date(2027, 1, 10), date(2027, 1, 12), 3, 2)
    assert s["mode"] == "HOTEL" and s["offer_provider_id"] == "stay_handoff"
    assert s["booking_mode"] == "HANDOFF" and s["is_simulated"] is False
    assert s["price"] is None and s["property"] is None
    assert s["provenance"]["price"]["label"] == "UNAVAILABLE"
    assert s["provenance"]["availability"]["label"] == "UNAVAILABLE"
    assert s["provenance"]["booking"]["label"] == "HANDOFF"
    assert s["attributes"] == {"guests": 3, "rooms": 2}
    assert s["depart_at"].startswith("2027-01-10T14:00") and s["arrive_at"].startswith("2027-01-12T11:00")
    assert s["to_city"] == "city:delhi"


def test_search_url_carries_city_dates_and_party():
    q = parse_qs(urlparse(stay_search_url("New Delhi", date(2027, 1, 10), date(2027, 1, 11), 2, 1)).query)
    assert (
        urlparse(stay_search_url("x", date(2027, 1, 10), date(2027, 1, 11), 1, 1)).netloc == "www.booking.com"
    )
    assert q["ss"] == ["New Delhi"] and q["checkin"] == ["2027-01-10"] and q["checkout"] == ["2027-01-11"]
    assert q["group_adults"] == ["2"] and q["no_rooms"] == ["1"]


@pytest.mark.parametrize("nights", [0, -1, 31])
def test_bad_nights_are_refused(nights):
    from datetime import timedelta

    ci = date(2027, 1, 10)
    with pytest.raises(ValidationFailed):
        city_stay_snapshot("city:delhi", "Delhi", ci, ci + timedelta(days=nights), 1, 1)
