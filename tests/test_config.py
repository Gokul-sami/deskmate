import json

from desktop_companion.config import Settings, load_settings, save_settings


def test_startup_is_enabled_by_default():
    assert Settings().launch_at_startup is True


def test_settings_round_trip_and_normalization(tmp_path):
    path = tmp_path / "settings.json"
    expected = Settings(excluded_apps=["Code.EXE", "C:\\Tools\\Private.exe"], avatar_scale=1.2)
    save_settings(expected, path)
    actual = load_settings(path)
    assert actual.exclusions == {"code.exe", "private.exe"}
    assert actual.avatar_scale == 1.2
    assert actual.retention_days == 90


def test_invalid_or_malformed_settings_fall_back_safely(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"poll_interval_seconds": "bad", "avatar_scale": 100,
                                "idle_threshold_seconds": -10, "unknown": "ignored"}))
    settings = load_settings(path)
    assert settings.poll_interval_seconds == 1
    assert settings.avatar_scale == 2
    assert settings.idle_threshold_seconds == 30
    path.write_text("not json")
    assert load_settings(path).poll_interval_seconds == 1
