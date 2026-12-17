"""D-029 ticket card: built only from the snapshot; never claims availability or a booking."""

from app.providers.buses.handoff import bus_route_links, city_slug
from app.services.handoff_service import IRCTC_SEARCH, card

TRAIN = {
    "mode": "TRAIN",
    "service_name": "12016 Ajmer Shatabdi",
    "service_id": "12016",
    "from_loc": "stn:JP",
    "to_loc": "stn:NDLS",
    "from_city": "Jaipur",
    "to_city": "Delhi",
    "depart_at": "2026-12-23T00:15:00+00:00",
    "arrive_at": "2026-12-23T04:50:00+00:00",
    "price": {"min_minor": 85000, "max_minor": 160000},
    "provenance": {"price": {"label": "ESTIMATED"}},
    "attributes": {"train_number": "12016", "classes_available": ["CC", "EC"]},
}


def _d(c):
    return {x["label"]: x["value"] for x in c["details"]}


def test_train_card_carries_train_stations_date_class_and_estimated_fare():
    c = card(TRAIN)
    d = _d(c)
    assert d["Train number"] == "12016" and d["Train name"] == "Ajmer Shatabdi"
    assert d["From station"] == "JP" and d["To station"] == "NDLS"
    assert d["Journey date"] == "23 Dec 2026" and d["Departs"].endswith("05:45 IST")
    assert d["Classes on this train"] == "CC, EC"
    assert d["Fare"] == "₹850–₹1,600 (estimate)"
    assert c["links"][0]["url"] == IRCTC_SEARCH
    assert "availability" in c["note"].lower()


def test_unknown_values_are_left_out_not_guessed():
    c = card({"mode": "BUS", "from_city": "Jaipur", "to_city": "Delhi", "attributes": {}})
    assert set(_d(c)) == {"From", "To"}


def test_bus_card_has_route_pages_first_and_home_page_fallbacks():
    links = bus_route_links("Jaipur", "New Delhi")
    assert links[0]["url"] == "https://www.redbus.com/bus-ticket/jaipur-to-new-delhi"
    assert links[1]["url"] == "https://www.cleartrip.com/bus/jaipur-to-new-delhi-bus-tickets"
    assert links[-2]["url"] == "https://www.redbus.in/" and links[-1]["url"] == "https://www.abhibus.com/"
    assert city_slug("Jaipur (Rajasthan)") == "jaipur"
    assert bus_route_links(None, "Delhi")[0]["url"] == "https://www.redbus.in/"


def test_bus_card_reads_attribute_values_with_their_provenance_wrapper():
    snap = {
        "mode": "BUS",
        "from_city": "Jaipur",
        "to_city": "Delhi",
        "attributes": {
            "operator_name": {"value": "RSRTC", "provenance": "LIVE"},
            "ac": {"value": True},
            "boarding_points": {"value": ["Sindhi Camp"]},
        },
    }
    d = _d(card(snap))
    assert d["Operator"] == "RSRTC" and d["Bus type"] == "AC" and d["Boarding points"] == "Sindhi Camp"


def test_simulated_leg_has_no_provider_site():
    c = card({**TRAIN, "is_simulated": True})
    assert c["links"] == [] and "demo" in c["note"].lower()


def test_flight_keeps_its_exact_fare_link_and_hotel_its_property_link():
    f = card(
        {
            "mode": "FLIGHT",
            "handoff_url": "https://x.example/fare",
            "attributes": {"airline": "IndiGo", "flight_numbers": ["6E 2131"]},
        }
    )
    assert f["links"][0]["url"] == "https://x.example/fare" and _d(f)["Flight"] == "6E 2131"
    g = card(
        {
            "mode": "FLIGHT",
            "from_loc": "apt:JAI",
            "to_loc": "apt:DEL",
            "depart_at": "2026-12-23T05:00:00+00:00",
            "attributes": {},
        }
    )
    assert "google.com/travel/flights" in g["links"][0]["url"] and "JAI" in g["links"][0]["url"]
    h = card({"mode": "HOTEL", "handoff_url": "https://hotel.example", "property": {"name": "Hotel A"}})
    assert h["links"][0]["url"] == "https://hotel.example" and "own site" in h["note"]


def test_live_ignav_flight_leg_gets_a_supplier_link():
    """D-032: an Ignav fare has no handoff_url; the journey leg falls back to the card's flight search link."""
    from app.services.journey_service import _handoff_url

    snap = {
        "mode": "FLIGHT",
        "offer_provider_id": "ignav",
        "from_loc": "apt:DEL",
        "to_loc": "apt:LKO",
        "depart_at": "2027-01-08T01:25:00+00:00",
        "arrive_at": "2027-01-08T02:40:00+00:00",
        "attributes": {"airline": "IndiGo", "flight_numbers": ["6E6304"]},
        "handoff_url": None,
    }
    url = _handoff_url(snap, "HANDOFF")
    assert url and url.startswith("https://www.google.com/travel/flights?q=")
    assert "DEL" in url and "LKO" in url and "2027-01-08" in url
    assert _handoff_url(snap, "SIMULATED") is None  # demo bookings run in the simulator, no supplier page
    assert _handoff_url({**snap, "handoff_url": "https://x.example/f"}, "HANDOFF") == "https://x.example/f"
