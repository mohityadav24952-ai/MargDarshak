import uuid
from datetime import UTC, datetime

from app.services.itinerary_service import to_ics


def test_ics_carries_provenance_and_demo_label_without_traveller_names():
    e = {
        "journey_id": uuid.uuid4(),
        "direction": "outbound",
        "is_demo": True,
        "seq": 1,
        "kind": "transport",
        "mode": "BUS",
        "title": "Himgiri Travels (demo)",
        "from_city": "city:dehradun",
        "to_city": "city:delhi",
        "start": datetime(2027, 1, 15, 3, 0, tzinfo=UTC),
        "end": datetime(2027, 1, 15, 9, 0, tzinfo=UTC),
        "status": "CONFIRMED",
        "provenance": {"schedule": {"label": "SIMULATED"}, "price": {"label": "SIMULATED"}},
        "booking": {
            "status": "CONFIRMED",
            "supplier_ref": "SIMBUS-1",
            "confirmation_source": "SIMULATED",
            "is_demo_booking": True,
        },
        "property": None,
        "handoff_url": None,
    }
    ics = to_ics({"entries": [e], "generated_at": datetime(2027, 1, 10, tzinfo=UTC)})
    assert ics.startswith("BEGIN:VCALENDAR\r\n") and ics.endswith("END:VCALENDAR\r\n")
    assert "DTSTART:20270115T030000Z" in ics
    unfolded = ics.replace("\r\n ", "")
    assert "schedule: Simulation" in unfolded and "Demo booking\\, no ticket issued." in unfolded
    assert "[Demo]" in unfolded
    assert all(len(line.encode()) <= 75 for line in ics.split("\r\n"))
