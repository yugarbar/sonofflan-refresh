import json
from pathlib import Path

ROOT = Path(__file__).parents[1]
COMPONENT = ROOT / "custom_components" / "sonoff_power_refresh"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_manifest_is_hacs_ready() -> None:
    manifest = load_json(COMPONENT / "manifest.json")
    assert manifest["domain"] == "sonoff_power_refresh"
    assert manifest["version"] == "0.1.0"
    assert manifest["config_flow"] is True
    assert manifest["iot_class"] == "cloud_polling"
    assert "sonoff" in manifest["after_dependencies"]


def test_hacs_metadata_is_valid() -> None:
    hacs = load_json(ROOT / "hacs.json")
    assert hacs["name"] == "SonoffLAN Cloud Power Refresh"
    assert hacs["render_readme"] is True


def test_english_and_russian_translations_exist() -> None:
    assert load_json(COMPONENT / "strings.json")["config"]["step"]["user"]["data"]
    assert load_json(COMPONENT / "translations" / "en.json")["config"]["step"]["user"]["data"]
    assert load_json(COMPONENT / "translations" / "ru.json")["config"]["step"]["user"]["data"]
