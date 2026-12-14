"""D-015 heritage seed: matching, licence filtering and attribution rules (pure functions, no network)."""

from scripts.build_heritage_seed import (
    accept_match,
    attribution_line,
    categorize,
    first_shared_position,
    image_record,
    name_similarity,
    normalize_state,
    pick_extra_images,
)
from scripts.load_heritage import build_rows


def _info(license_name="CC BY-SA 4.0", artist='<a href="u">A. Photographer</a>', w=4000, h=2600, **kw):
    meta = {"LicenseShortName": license_name, "LicenseUrl": "https://creativecommons.org/licenses/by-sa/4.0"}
    if artist is not None:
        meta["Artist"] = artist
    meta.update(kw)
    return {
        "url": "https://upload.wikimedia.org/x.jpg",
        "thumburl": "https://upload.wikimedia.org/thumb/x.jpg/1920px-x.jpg",
        "descriptionurl": "https://commons.wikimedia.org/wiki/File:X.jpg",
        "width": w,
        "height": h,
        "mime": "image/jpeg",
        "extmetadata": {k: {"value": v} for k, v in meta.items()},
    }


def test_image_record_keeps_author_licence_and_strips_html():
    rec = image_record(_info(), "File:X.jpg")
    assert rec["author"] == "A. Photographer"
    assert rec["license"] == "CC BY-SA 4.0"
    assert rec["hero_suitable"] is True
    assert rec["preview_url"].endswith("/500px-x.jpg")
    assert attribution_line(rec) == "Photo: A. Photographer · Wikimedia Commons · CC BY-SA 4.0"


def test_image_without_author_or_free_licence_is_dropped():
    assert image_record(_info(artist=None), "File:X.jpg") is None
    assert image_record(_info(license_name="Fair use"), "File:X.jpg") is None
    assert image_record(_info(NonFree="true"), "File:X.jpg") is None
    assert image_record(_info(license_name="FAL"), "File:X.jpg") is not None
    assert image_record(_info(license_name="GODL-India"), "File:X.jpg") is not None


def test_portrait_or_small_images_are_not_hero():
    assert image_record(_info(w=2000, h=3000), "File:X.jpg")["hero_suitable"] is False
    assert image_record(_info(w=1200, h=800), "File:X.jpg")["hero_suitable"] is False


def test_matching_requires_shared_name_or_generic_name_at_same_point():
    assert accept_match(name_similarity("Mirjan Fort", "Mirjan Fort"), 0.01, "Mirjan Fort")
    assert accept_match(0.0, 0.001, "FORT AS A WHOLE")
    assert not accept_match(0.0, 0.001, "Saheli Burj No.2")
    assert not accept_match(0.5, 3.0, "Fort")


def test_main_entry_beats_annex_with_same_token():
    label = "Taj Mahal"
    assert first_shared_position("Taj and grounds including the masjid", label) < first_shared_position(
        "Saheli Burj No.2 on the south-east corner of the Taj", label
    )


def test_categories_and_states():
    assert categorize("Taj Mahal") == "Tomb"
    assert categorize("Hawa Mahal") == "Palace"
    assert categorize("Chand Baori") == "Stepwell"
    assert normalize_state("Chhatisgarh") == "Chhattisgarh"
    assert normalize_state("DAMAN & DIU") == "Dadra and Nagar Haveli and Daman and Diu"


def test_extra_images_skip_maps_and_duplicates():
    cands = {
        "File:Fort map.jpg": _info(),
        "File:Fort view.jpg": _info(),
        "File:Already.jpg": _info(),
    }
    picked = pick_extra_images(cands, {"File:Already.jpg"}, 3)
    assert [p["file_title"] for p in picked] == ["File:Fort view.jpg"]


def test_loader_drops_unknown_city_links():
    doc = {
        "sites": [
            {
                "id": "asi:X1",
                "name": "Mirjan Fort",
                "asi_name": "Fort",
                "category": "Fort",
                "city_id": "city:nowhere",
                "city_distance_km": 12.0,
                "lat": 14.4,
                "lon": 74.4,
                "images": [],
            }
        ]
    }
    (row,) = build_rows(doc, known_cities={"city:goa"})
    assert row["city_id"] is None and row["provenance"] == "STATIC"
    assert "mirjan fort" in row["search_text"]


def test_curated_main_image_leads_and_reorder_keeps_analysis():
    from scripts.build_heritage_seed import image_order, reorder_existing

    imgs = [
        {
            "file_title": "File:Fountain.jpg",
            "hero_suitable": True,
            "width": 6000,
            "quality": {"usable": True},
        },
        {"file_title": "File:Taj.jpg", "hero_suitable": True, "width": 3000, "quality": {"usable": True}},
        {"file_title": "File:Small.jpg", "hero_suitable": False, "width": 900},
    ]
    doc = {"sites": [{"wikidata_id": "Q9141", "images": [dict(i) for i in imgs]}]}
    assert reorder_existing(doc, {"Q9141": ["File:Taj.jpg"]}) == 1
    out = doc["sites"][0]["images"]
    assert [i["file_title"] for i in out] == ["File:Taj.jpg", "File:Fountain.jpg", "File:Small.jpg"]
    assert out[0]["role"] == "wikidata_main" and out[0]["quality"] == {"usable": True}
    assert image_order(out[1]) < image_order(out[2])  # hero-suitable beats curated-but-small


def test_service_prefers_curated_photo():
    from app.services.heritage_service import photo_quality

    big = {"hero_suitable": True, "width": 6000, "quality": {"sharpness": 3000}, "role": "commons_category"}
    main = {"hero_suitable": True, "width": 3000, "quality": {"sharpness": 3000}, "role": "wikidata_main"}
    assert photo_quality(main) > photo_quality(big)
