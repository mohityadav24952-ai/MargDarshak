"""Guard: the test suite never sees real provider keys, so it can never make live calls (D-022)."""

from app.agents.llm.providers import build_providers
from app.config import get_settings
from tests.conftest import PROVIDER_SECRETS


def test_no_provider_keys_visible_to_tests():
    s = get_settings()
    assert not any(getattr(s, n.lower()) for n in PROVIDER_SECRETS)
    assert not any(p.configured() for p in build_providers().values())
