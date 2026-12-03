from __future__ import annotations

import json

from app.services import ai_settings


def _use_tmp_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(ai_settings, "storage_dir", lambda: tmp_path)
    ai_settings.reset_cache()


def test_default_config_comes_from_env(tmp_path, monkeypatch):
    _use_tmp_storage(tmp_path, monkeypatch)
    monkeypatch.setattr(ai_settings.settings, "ai_provider", "claude")
    monkeypatch.setattr(ai_settings.settings, "anthropic_api_key", "key-123")
    ai_settings.reset_cache()
    config = ai_settings.get_ai_config()
    assert config.ai_provider == "claude"
    assert config.anthropic_api_key == "key-123"
    assert config.provider_label == "Claude"


def test_save_and_reload_config(tmp_path, monkeypatch):
    _use_tmp_storage(tmp_path, monkeypatch)
    saved = ai_settings.save_ai_config({"ai_provider": "manual"})
    assert saved.ai_provider == "manual"
    assert saved.provider_label == "Copier / coller manuellement"

    stored = json.loads((tmp_path / "ai_settings.json").read_text(encoding="utf-8"))
    assert stored["ai_provider"] == "manual"

    ai_settings.reset_cache()
    assert ai_settings.get_ai_config().ai_provider == "manual"


def test_save_rejects_unknown_provider(tmp_path, monkeypatch):
    _use_tmp_storage(tmp_path, monkeypatch)
    try:
        ai_settings.save_ai_config({"ai_provider": "unknown"})
    except ValueError:
        return
    raise AssertionError("expected ValueError")
