from datetime import UTC, date, datetime

from app.services import retention


def test_due_once_per_ist_day():
    retention._reset_for_tests(None)
    t = datetime(2027, 1, 10, 18, 29, tzinfo=UTC)  # 23:59 IST on the 10th
    assert retention.due(t)
    retention._reset_for_tests(retention.ist_day(t))
    assert not retention.due(t)
    assert retention.due(datetime(2027, 1, 10, 18, 31, tzinfo=UTC))  # 00:01 IST on the 11th
    retention._reset_for_tests(None)


def test_rules_cover_section_7_4_and_keep_lifetime_quota_rows():
    names = {n for n, _ in retention.RULES}
    assert {
        "sessions_inactive_14d",
        "travellers_7d_after_journey",
        "chat_messages_7d",
        "options_without_journey_3d",
        "idempotency_24h",
        "sim_ledger_14d",
        "provider_cache_expired",
        "usage_counters_2d",
    } <= names
    usage = dict(retention.RULES)["usage_counters_2d"]
    assert "1970-01-02" in usage  # epoch-window lifetime counters (Ignav cap) are never purged
    assert retention.ist_day(datetime(2027, 1, 10, 19, 0, tzinfo=UTC)) == date(2027, 1, 11)
