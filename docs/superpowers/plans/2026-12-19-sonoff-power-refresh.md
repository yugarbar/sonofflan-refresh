# SonoffLAN Cloud Power Refresh Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a HACS-installable Home Assistant integration that periodically refreshes selected SonoffLAN cloud devices and exposes one manual refresh button per device.

**Architecture:** One config entry stores devices plus timing settings. A coordinator starts an immediate refresh and an `async_track_time_interval` timer, calling only the public `sonoff.send_command` service. The button platform creates one stateless refresh button per configured device.

**Tech Stack:** Python 3.13, Home Assistant custom integration APIs, pytest with `pytest-homeassistant-custom-component`, ruff, hassfest, HACS Action.

**Spec:** `docs/superpowers/specs/2026-12-19-sonoff-power-refresh-design.md`

## Global Constraints

- Integration domain is exactly `sonoff_power_refresh`.
- Defaults are exactly `period_min = 15` and `window_sec = 10`.
- Config keys are exactly `devices`, `period_min`, and `window_sec`.
- Only `sonoff.send_command` is used for refresh; payload keys are `device`, `mode`, and `uiActive`.
- `mode` is always the string `api`.
- Do not import `custom_components.sonoff.*`, read `hass.data["sonoff"]`, or call eWeLink APIs directly.
- Existing CLI scripts under `scripts/` must remain functional.

## Review Focus

- Empty device selection must show a form error and not create an entry — covered by config-flow validation test.
- A missing SonoffLAN service must raise a clear `HomeAssistantError` instead of silently doing nothing — covered by coordinator error test.
- Scheduled refresh payload must always contain `mode: api` and `uiActive: window_sec` — covered by coordinator payload test.
- Options updates must preserve stable button unique IDs after reload — covered by button/reload test.
- Existing CLI smoke tests must still pass after CI changes — covered by the final integration test run.

---

### Task 1: Integration metadata and validation helpers

**Files:**
- Create: `custom_components/sonoff_power_refresh/const.py`
- Create: `custom_components/sonoff_power_refresh/manifest.json`
- Create: `custom_components/sonoff_power_refresh/strings.json`
- Create: `custom_components/sonoff_power_refresh/translations/en.json`
- Create: `custom_components/sonoff_power_refresh/translations/ru.json`
- Create: `hacs.json`
- Create: `tests/test_metadata.py`

**Interfaces:**
- Consumes: none.
- Produces:
  - `DOMAIN = "sonoff_power_refresh"`
  - `SONOFF_DOMAIN = "sonoff"`
  - `CONF_DEVICES = "devices"`
  - `CONF_PERIOD_MIN = "period_min"`
  - `CONF_WINDOW_SEC = "window_sec"`
  - `DEFAULT_PERIOD_MIN = 15`
  - `DEFAULT_WINDOW_SEC = 10`

- [ ] **Step 1: Write the failing metadata test**

Create `tests/test_metadata.py` asserting:

```python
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
    assert "sonoff" in manifest["dependencies"]


def test_hacs_metadata_is_valid() -> None:
    hacs = load_json(ROOT / "hacs.json")
    assert hacs["name"] == "SonoffLAN Cloud Power Refresh"
    assert hacs["render_readme"] is True


def test_english_and_russian_translations_exist() -> None:
    assert load_json(COMPONENT / "strings.json")["config"]["step"]["user"]["data"]
    assert load_json(COMPONENT / "translations" / "en.json")["config"]["step"]["user"]["data"]
    assert load_json(COMPONENT / "translations" / "ru.json")["config"]["step"]["user"]["data"]
```

- [ ] **Step 2: Run the metadata test and verify it fails**

Run: `pytest tests/test_metadata.py -q`
Expected: FAIL because the component files do not exist.

- [ ] **Step 3: Implement metadata and constants**

Create `const.py` with the exact constants listed in Interfaces. Create `manifest.json` with `domain`, `name`, `version`, `codeowners: ["@yugarbar"]`, `config_flow: true`, `dependencies: ["sonoff"]`, `documentation` pointing to `https://github.com/yugarbar/sonofflan-refresh`, `integration_type: service`, `iot_class: cloud_polling`, `issue_tracker`, `requirements: []`, `single_config_entry: true`, and `version: "0.1.0"`. Create `hacs.json` and translations with labels/descriptions for the three config fields.

- [ ] **Step 4: Run the metadata test and verify it passes**

Run: `pytest tests/test_metadata.py -q`
Expected: PASS, 3 tests.

- [ ] **Step 5: Commit**

```bash
git add custom_components/sonoff_power_refresh hacs.json tests/test_metadata.py
git commit -m "feat: add Sonoff Power Refresh integration metadata"
```

---

### Task 2: Device option helpers

**Files:**
- Create: `custom_components/sonoff_power_refresh/helpers.py`
- Create: `tests/test_helpers.py`

**Interfaces:**
- Consumes: constants from Task 1.
- Produces:
  - `build_sonoff_device_options(devices: Iterable[Any]) -> list[dict[str, str]]`
  - `validate_refresh_settings(data: Mapping[str, Any]) -> dict[str, str]`
  - `merged_settings(entry: Any) -> dict[str, Any]`

- [ ] **Step 1: Write failing helper tests**

Create tests using simple `SimpleNamespace` devices:

```python
def test_build_sonoff_device_options_filters_and_sorts():
    devices = [
        SimpleNamespace(identifiers={("other", "x")}, name="Ignored"),
        SimpleNamespace(identifiers={("sonoff", "222")}, name="Plug B"),
        SimpleNamespace(identifiers={("sonoff", "111")}, name_by_user="Plug A"),
    ]
    options = build_sonoff_device_options(devices)
    assert options == [
        {"value": "111", "label": "Plug A"},
        {"value": "222", "label": "Plug B"},
    ]


def test_validate_refresh_settings_rejects_bad_values():
    assert validate_refresh_settings({"devices": [], "period_min": 15, "window_sec": 10}) == {"base": "no_devices"}
    assert validate_refresh_settings({"devices": ["111"], "period_min": 1, "window_sec": 120}) == {"base": "period_too_short"}


def test_merged_settings_prefers_options():
    entry = SimpleNamespace(
        data={"devices": ["111"], "period_min": 30, "window_sec": 20},
        options={"period_min": 45},
    )
    assert merged_settings(entry) == {"devices": ["111"], "period_min": 45, "window_sec": 20}
```

- [ ] **Step 2: Run helper tests and verify they fail**

Run: `pytest tests/test_helpers.py -q`
Expected: FAIL because `helpers.py` does not exist.

- [ ] **Step 3: Implement helpers**

`build_sonoff_device_options` filters device identifiers whose domain is `sonoff`, uses `name_by_user or name or deviceid`, and sorts by label case-insensitively. `validate_refresh_settings` returns an error dictionary or an empty dictionary and enforces all validation rules from the spec. `merged_settings` reads `entry.options` first, then `entry.data`, then defaults.

- [ ] **Step 4: Run helper tests and verify they pass**

Run: `pytest tests/test_helpers.py -q`
Expected: PASS, 3 tests.

- [ ] **Step 5: Commit**

```bash
git add custom_components/sonoff_power_refresh/helpers.py tests/test_helpers.py
git commit -m "feat: add Sonoff device and settings helpers"
```

---

### Task 3: Config and options flow

**Files:**
- Create: `custom_components/sonoff_power_refresh/config_flow.py`
- Create: `tests/test_config_flow.py`

**Interfaces:**
- Consumes: `build_sonoff_device_options`, `validate_refresh_settings`, `merged_settings`, and constants from Tasks 1–2.
- Produces:
  - `SonoffPowerRefreshConfigFlow` registered for `DOMAIN`
  - `SonoffPowerRefreshOptionsFlow` with automatic config-entry reload

- [ ] **Step 1: Write failing config-flow tests**

Use the `hass` fixture from `pytest-homeassistant-custom-component`. Create a SonoffLAN device in the Device Registry, initialize the `user` flow, submit valid input, and assert:

- result type is `CREATE_ENTRY`;
- entry data equals `{"devices": ["1234567890"], "period_min": 15, "window_sec": 10}`;
- submitting empty devices returns `errors == {"base": "no_devices"}`.

Add an options-flow test that opens options for an existing entry, submits `{"devices": ["1234567890"], "period_min": 20, "window_sec": 10}`, and asserts the returned entry data is updated.

- [ ] **Step 2: Run config-flow tests and verify they fail**

Run: `pytest tests/test_config_flow.py -q`
Expected: FAIL because `config_flow.py` does not exist.

- [ ] **Step 3: Implement config and options flow**

Build one form containing a multi-select for Sonoff devices and two number selectors. Reuse `merged_settings` to prefill options. Options flow extends `config_entries.OptionsFlowWithReload`, so no manual update listener is needed. Abort with reason `no_sonoff_devices` when no SonoffLAN devices exist.

- [ ] **Step 4: Run config-flow tests and verify they pass**

Run: `pytest tests/test_config_flow.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add custom_components/sonoff_power_refresh/config_flow.py tests/test_config_flow.py
git commit -m "feat: add Sonoff Power Refresh configuration flow"
```

---

### Task 4: Refresh coordinator and scheduler

**Files:**
- Create: `custom_components/sonoff_power_refresh/coordinator.py`
- Create: `tests/test_coordinator.py`

**Interfaces:**
- Consumes: `SONOFF_DOMAIN`, `CONF_WINDOW_SEC`, and merged settings.
- Produces:
  - `async_refresh_devices(hass: HomeAssistant, devices: Sequence[str], window_sec: int) -> None`
  - `class RefreshCoordinator` with:
    - `async_start() -> None`
    - `async_stop() -> None`
    - `async_refresh() -> None`
    - `async_refresh_device(device_id: str) -> None`

- [ ] **Step 1: Write failing coordinator tests**

Mock `sonoff.send_command` with `async_mock_service`. Assert:

```python
await async_refresh_devices(hass, ["111", "222"], 10)

assert [call.data for call in calls] == [
    {"device": "111", "mode": "api", "uiActive": 10},
    {"device": "222", "mode": "api", "uiActive": 10},
]
```

Add tests that a missing service raises `HomeAssistantError`, that `async_refresh_device("111")` sends exactly one payload, and that setup schedules one immediate refresh followed by another refresh after 15 minutes using `async_fire_time_changed`.

- [ ] **Step 2: Run coordinator tests and verify they fail**

Run: `pytest tests/test_coordinator.py -q`
Expected: FAIL because `coordinator.py` does not exist.

- [ ] **Step 3: Implement coordinator**

For each device, verify `hass.services.has_service(SONOFF_DOMAIN, "send_command")`, then call the service with `blocking=True`. Insert a 0.6-second delay between devices to respect eWeLink's minimum call interval. `RefreshCoordinator` uses `async_track_time_interval` with `timedelta(minutes=period_min)`, creates the immediate refresh as a task, and cancels both timer and task on `async_stop()`.

- [ ] **Step 4: Run coordinator tests and verify they pass**

Run: `pytest tests/test_coordinator.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add custom_components/sonoff_power_refresh/coordinator.py tests/test_coordinator.py
git commit -m "feat: add scheduled Sonoff cloud refresh coordinator"
```

---

### Task 5: Integration setup and manual refresh buttons

**Files:**
- Create: `custom_components/sonoff_power_refresh/__init__.py`
- Create: `custom_components/sonoff_power_refresh/button.py`
- Create: `tests/test_init.py`
- Create: `tests/test_button.py`

**Interfaces:**
- Consumes: `RefreshCoordinator`, helpers, constants, and config flow from Tasks 1–4.
- Produces:
  - `async_setup_entry(hass, entry) -> bool`
  - `async_unload_entry(hass, entry) -> bool`
  - `PLATFORMS = [Platform.BUTTON]`
  - button unique ID format: `<entry.entry_id>_<deviceid>`

- [ ] **Step 1: Write failing setup and button tests**

For setup, create a `MockConfigEntry` with valid settings, set up the integration, and assert `entry.runtime_data` is a `RefreshCoordinator` and unloading cancels the timer without errors. For buttons, set up a config entry with two devices and assert two button entities are added, their unique IDs are stable, friendly names contain the selected device names, and pressing a button calls `sonoff.send_command` once with the expected payload.

- [ ] **Step 2: Run setup/button tests and verify they fail**

Run: `pytest tests/test_init.py tests/test_button.py -q`
Expected: FAIL because `__init__.py` and `button.py` do not exist.

- [ ] **Step 3: Implement integration setup and buttons**

Store `RefreshCoordinator` in `entry.runtime_data`, start it, forward `Platform.BUTTON`, and stop it during unload. The button platform creates one entity per configured device. Buttons use `_attr_has_entity_name = False`, `_attr_name = f"Refresh: {device_name}"`, `_attr_icon = "mdi:cloud-refresh"`, and one shared device identified by `(DOMAIN, entry.entry_id)` named `SonoffLAN Cloud Power Refresh`. `async_press()` calls `coordinator.async_refresh_device(device_id)`.

- [ ] **Step 4: Run setup/button tests and verify they pass**

Run: `pytest tests/test_init.py tests/test_button.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add custom_components/sonoff_power_refresh/__init__.py custom_components/sonoff_power_refresh/button.py tests/test_init.py tests/test_button.py
git commit -m "feat: add refresh buttons and config entry lifecycle"
```

---

### Task 6: CI, lint, documentation, and packaging validation

**Files:**
- Create: `requirements_test.txt`
- Create: `pyproject.toml`
- Modify: `.github/workflows/ci.yml`
- Modify: `README.md`
- Create: `custom_components/sonoff_power_refresh/brand/icon.png`

**Interfaces:**
- Consumes: all previous tasks.
- Produces: repeatable local and GitHub CI validation.

- [ ] **Step 1: Add test and lint configuration**

Create `requirements_test.txt` with `pytest`, `pytest-homeassistant-custom-component`, and `ruff`. Add a minimal `pyproject.toml` with pytest asyncio auto mode and ruff target Python 3.13. Keep dependency versions unpinned in this task and let the actual install choose current compatible versions.

- [ ] **Step 2: Update CI**

Extend the existing workflow to install `requirements_test.txt`, run `ruff check .`, run `pytest -q`, and add hassfest plus `hacs/action` with `category: integration`. Trigger on both `main` and `master`.

- [ ] **Step 3: Generate a neutral integration icon**

Create a 256x256 PNG at `custom_components/sonoff_power_refresh/brand/icon.png`. Use a simple neutral cloud/refresh placeholder; do not copy Home Assistant or Sonoff branding.

- [ ] **Step 4: Update README**

Add an integration section before the existing manual instructions: what it does, HACS custom-repository installation, setup fields, defaults (`15 minutes` / `10 seconds`), per-device buttons, and the note that relay state is unchanged. Explicitly mark the existing CLI/YAML flow as an alternative.

- [ ] **Step 5: Run full verification**

Run:

```bash
ruff check .
pytest -q
python -m compileall -q scripts
```

Expected: all commands exit 0. Then inspect `git status --short` and ensure only intended files are staged.

- [ ] **Step 6: Commit**

```bash
git add .github/workflows/ci.yml requirements_test.txt pyproject.toml README.md custom_components/sonoff_power_refresh/brand/icon.png
git commit -m "chore: add HACS packaging, validation, and docs"
```

---

### Task 7: Whole-branch review and release preparation

**Files:**
- Review: all files created or modified above.

**Interfaces:**
- Consumes: completed implementation.
- Produces: reviewed branch ready for a GitHub release.

- [ ] **Step 1: Run the complete test suite and validator**

Run `ruff check .`, `pytest -q`, `python -m compileall -q scripts`, and inspect `git log --oneline`. All must pass and commits must contain only their intended scope.

- [ ] **Step 2: Review integration behavior against the spec**

Verify all six spec requirements: config fields, defaults, public SonoffLAN service use, immediate refresh, interval refresh, and one manual button per device. Confirm no private SonoffLAN access or direct eWeLink calls were introduced.

- [ ] **Step 3: Prepare release metadata**

Confirm `manifest.json` version is `0.1.0`, `hacs.json` is valid, and documentation URL/issue tracker match the intended GitHub repository. Do not create the GitHub repository without an explicit user request.

- [ ] **Step 4: Commit any review fixes**

```bash
git add -A
git commit -m "fix: address integration review findings"
```
