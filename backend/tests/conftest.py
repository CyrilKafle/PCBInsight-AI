"""Hide any real Anthropic credentials from the tests.

The app accepts ANTHROPIC_API_KEY or a profile saved by `ant auth login`.
Tests that need a key set one themselves, so every test starts from a machine
with no credentials: no auth variables and an empty default config folder."""

import pytest


@pytest.fixture(autouse=True)
def _no_real_anthropic_credentials(monkeypatch, tmp_path):
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE",
                 "ANTHROPIC_FEDERATION_RULE_ID", "ANTHROPIC_IDENTITY_TOKEN", "ANTHROPIC_IDENTITY_TOKEN_FILE"):
        monkeypatch.delenv(name, raising=False)
    # Move the default config location (where `ant auth login` saves its
    # profile) to an empty folder. ANTHROPIC_CONFIG_DIR is not used because the
    # SDK treats an explicit directory without a config file as an error.
    monkeypatch.delenv("ANTHROPIC_CONFIG_DIR", raising=False)
    home = tmp_path / "home"
    home.mkdir()
    for name in ("APPDATA", "HOME", "USERPROFILE", "XDG_CONFIG_HOME"):
        monkeypatch.setenv(name, str(home))
