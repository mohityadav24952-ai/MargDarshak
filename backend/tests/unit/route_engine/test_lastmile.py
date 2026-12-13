from datetime import UTC, datetime, timedelta

from app.domain.enums import Mode, Provenance
from app.route_engine import lastmile
from tests.factories import leg

DEL_CENTRE = (28.6139, 77.2090)
DEL_AIRPORT = (28.5562, 77.1000)  # ~13 km from centre
DEL_ISBT = (28.6670, 77.2280)  # ~6 km from centre
BLR_AIRPORT = (13.1986, 77.7066)
BLR_CENTRE = (12.9716, 77.5946)  # ~28 km


def test_suggests_cabs_over_8_km_only_and_labels_estimated():
    t = datetime(2027, 1, 15, 6, 0, tzinfo=UTC)
    bus = leg(Mode.BUS, "city:dehradun", "city:delhi", t, 360, from_loc="bp:ddn", to_loc="bp:del-isbt")
    fl = leg(
        Mode.FLIGHT,
        "city:delhi",
        "city:bengaluru",
        t + timedelta(hours=9),
        180,
        from_loc="air:DEL",
        to_loc="air:BLR",
    )
    coords = {
        "city:dehradun": (30.3165, 78.0322),
        "bp:ddn": (30.2880, 78.0010),
        "city:delhi": DEL_CENTRE,
        "bp:del-isbt": DEL_ISBT,
        "air:DEL": DEL_AIRPORT,
        "air:BLR": BLR_AIRPORT,
        "city:bengaluru": BLR_CENTRE,
    }
    out = lastmile.suggest([bus, fl], coords)
    kinds = {(s.where, s.from_loc, s.to_loc) for s in out}
    assert ("transfer", "bp:del-isbt", "air:DEL") in kinds
    assert ("end", "air:BLR", "city:bengaluru") in kinds
    assert all(s.provenance == Provenance.ESTIMATED and s.fare.min_minor < s.fare.max_minor for s in out)
    assert all(s.map_url.startswith("https://www.google.com/maps/dir/?api=1") for s in out)
    assert not any(s.where == "start" for s in out)  # Dehradun stand ~4 km from centre


def test_unknown_coordinates_give_no_suggestion():
    t = datetime(2027, 1, 15, 6, 0, tzinfo=UTC)
    fl = leg(Mode.FLIGHT, "city:delhi", "city:bengaluru", t, 180, from_loc="air:DEL", to_loc="air:BLR")
    assert lastmile.suggest([fl], {}) == []
