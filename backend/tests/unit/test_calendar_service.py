"""D-027 calendar events: only genuinely confirmed tickets, IST/UTC times, overnight legs, reminders, stable UIDs."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import pytest

from app.services import calendar_service as cal

DEP = datetime(2026, 12, 23, 16, 0, tzinfo=UTC)  # 21:30 IST
ARR = datetime(2026, 12, 24, 1, 30, tzinfo=UTC)  # 07:00 IST next day


def booking(status="CONFIRMED", source="USER_REPORTED", ref="PNR4412"):
    return SimpleNamespace(status=status, confirmation_source=source, supplier_ref=ref)


@pytest.mark.parametrize(
    ("leg_status", "b", "demo", "expected"),
    [
        ("CONFIRMED", booking(), False, None),
        ("CONFIRMED", booking(source="SUPPLIER"), False, None),
        ("CONFIRMED", booking(source="SIMULATED"), True, None),
        ("CONFIRMED", booking(source="SIMULATED"), False, "Not a real ticket."),
        (
            "AWAITING_EXTERNAL_CONFIRMATION",
            booking("AWAITING_EXTERNAL_CONFIRMATION", None, None),
            False,
            "Not confirmed yet",
        ),
        ("HANDOFF_REQUIRED", None, False, "Not confirmed yet"),
        ("NOT_STARTED", None, False, "Not booked yet."),
        ("PROCESSING", booking("PROCESSING"), False, "Not booked yet."),
        ("CONFIRMED", booking("PROCESSING"), False, "Not booked yet."),
        ("CANCELLATION_PENDING_APPROVAL", booking(), False, "Cancelled or being cancelled."),
        ("CANCELLED", booking("CANCELLED"), False, "Cancelled or being cancelled."),
        ("DISRUPTED", booking(), False, "This leg needs attention"),
        ("CONFIRMED", booking(source=None), False, "The confirmation source is unknown."),
    ],
)
def test_only_confirmed_tickets_become_events(leg_status, b, demo, expected):
    reason = cal.exclusion_reason(leg_status, b, demo, True)
    if expected is None:
        assert reason is None
    else:
        assert reason is not None and reason.startswith(expected)


def test_missing_times_are_left_out():
    assert (
        cal.exclusion_reason("CONFIRMED", booking(), False, False)
        == "Departure or arrival time is not known."
    )


def test_google_link_uses_utc_instants_and_ist_display():
    url = cal.google_link("Train 12015: Jaipur to Delhi", DEP, ARR, "Departs: Jaipur", "Jaipur Junction (JP)")
    u = urlparse(url)
    assert u.netloc == "calendar.google.com" and u.path == "/calendar/render"
    q = {k: v[0] for k, v in parse_qs(u.query).items()}
    assert q["action"] == "TEMPLATE"
    assert q["dates"] == "20261223T160000Z/20261224T013000Z"  # overnight: ends the next day
    assert q["ctz"] == "Asia/Kolkata"
    assert q["location"] == "Jaipur Junction (JP)"


def ev(seq: int, start: datetime, end: datetime, demo=False):
    return {
        "leg_id": uuid.UUID(int=seq),
        "seq": seq,
        "title": f"Leg {seq}",
        "start": start,
        "end": end,
        "location": "Jaipur Junction (JP)",
        "details": "Departs: Jaipur, Wed\nBooking: reference X",
        "is_demo_booking": demo,
        "version": 3,
    }


def test_ics_has_stable_uid_reminders_and_escaped_text():
    text = cal.to_ics([ev(1, DEP, ARR)], [1440, 180, 180], now=DEP)
    assert text.endswith("\r\n") and "\r\n" in text
    assert f"UID:{uuid.UUID(int=1)}@margdarshak" in text
    assert "SEQUENCE:3" in text and "STATUS:CONFIRMED" in text
    assert "DTSTART:20261223T160000Z" in text and "DTEND:20261224T013000Z" in text
    assert text.count("BEGIN:VALARM") == 2  # duplicate reminder collapsed
    assert "TRIGGER:-PT180M" in text and "TRIGGER:-PT1440M" in text
    assert "Departs: Jaipur\\, Wed\\nBooking: reference X" in text.replace("\r\n ", "")


def test_ics_lines_are_folded_to_75_octets():
    long = ev(1, DEP, ARR)
    long["details"] = "x" * 400
    for line in cal.to_ics([long], [], now=DEP).split("\r\n"):
        assert len(line.encode()) <= 75


def test_whole_journey_spans_first_departure_to_last_arrival():
    j = SimpleNamespace(title="Jaipur to Goa")
    later = datetime(2026, 12, 24, 6, 0, tzinfo=UTC)
    end = datetime(2026, 12, 24, 8, 30, tzinfo=UTC)
    whole = cal.whole_journey(j, [ev(1, DEP, ARR), ev(2, later, end)])
    assert whole is not None
    assert (whole["start"], whole["end"]) == (DEP, end)
    assert "2 confirmed legs" in whole["details"]
    assert "20261223T160000Z/20261224T083000Z" in whole["google_url"].replace("%2F", "/")
    assert cal.whole_journey(j, []) is None


def test_demo_whole_journey_is_labelled():
    whole = cal.whole_journey(SimpleNamespace(title="Trip"), [ev(1, DEP, ARR, demo=True)])
    assert whole is not None and whole["title"].startswith("[Demo] ")
    assert "No ticket was issued." in whole["details"]
