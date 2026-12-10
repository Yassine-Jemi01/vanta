import json

from vanta.core.settings import SettingsStore


def test_missing_file_has_defaults(tmp_path):
    store = SettingsStore(tmp_path / "settings.json")
    assert store.load() == {
        "version": 2,
        "favorites": [],
        "recent": [],
        "theme": "system",
    }


def test_round_trip_and_deduplicate(tmp_path):
    store = SettingsStore(tmp_path / "settings.json")
    store.save(["a", "a", "", "b"], ["b", "b"], "dark")
    assert store.load() == {
        "version": 2,
        "favorites": ["a", "b"],
        "recent": ["b"],
        "theme": "dark",
    }


def test_invalid_file_falls_back_safely(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{invalid", encoding="utf-8")
    store = SettingsStore(path)
    assert store.load()["favorites"] == []
    assert store.load()["theme"] == "system"


def test_atomic_file_is_valid_json(tmp_path):
    path = tmp_path / "settings.json"
    SettingsStore(path).save(["one"], [], "light")
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["favorites"] == ["one"]
    assert payload["theme"] == "light"


def test_version_one_settings_are_migrated_without_losing_data(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps({"version": 1, "favorites": ["a"], "recent": ["b"]}),
        encoding="utf-8",
    )
    assert SettingsStore(path).load() == {
        "version": 2,
        "favorites": ["a"],
        "recent": ["b"],
        "theme": "system",
    }


def test_unknown_version_falls_back_to_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps({"version": 99, "favorites": ["a"], "recent": ["b"]}),
        encoding="utf-8",
    )
    assert SettingsStore(path).load() == {
        "version": 2,
        "favorites": [],
        "recent": [],
        "theme": "system",
    }


def test_non_list_values_are_ignored(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps({"version": 2, "favorites": "abc", "recent": {"x": 1}}),
        encoding="utf-8",
    )
    assert SettingsStore(path).load() == {
        "version": 2,
        "favorites": [],
        "recent": [],
        "theme": "system",
    }


def test_ids_are_stripped_and_filtered(tmp_path):
    path = tmp_path / "settings.json"
    SettingsStore(path).save([" a ", "a", 5, None, ""], [" b "])
    assert SettingsStore(path).load() == {
        "version": 2,
        "favorites": ["a"],
        "recent": ["b"],
        "theme": "system",
    }


def test_unknown_theme_falls_back_to_system(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps(
            {
                "version": 2,
                "favorites": [],
                "recent": [],
                "theme": "ultraviolet",
            }
        ),
        encoding="utf-8",
    )
    assert SettingsStore(path).load()["theme"] == "system"
