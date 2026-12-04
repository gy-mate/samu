import json
from pathlib import Path

from samu.storage import Storage


def test_data_from_when_game_length_was_a_setting_still_loads(tmp_path: Path):
    path = tmp_path / "samu.json"
    old_settings = {"language": "hu", "minutes": 5, "pause_on_handover": False}
    path.write_text(json.dumps({"settings": old_settings}), encoding="utf-8")

    settings = Storage(path, default_language="en").data.settings

    assert settings.language == "hu" and not settings.pause_on_handover
    assert not hasattr(settings, "minutes")
