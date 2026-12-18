# SonoffLAN Cloud Power Refresh integration design

## Intent

Turn the existing automation/CLI utility into a full Home Assistant custom integration installable through HACS/Marketplace. It periodically wakes selected SonoffLAN cloud devices so their power/current/voltage sensors refresh, and provides one manual refresh button per selected device.

## Core behavior

- One config entry manages a group of SonoffLAN devices.
- Device discovery uses only the Home Assistant Device Registry and looks for SonoffLAN identifiers of the form `("sonoff", "<10-digit deviceid>")`. It does not read SonoffLAN runtime data, storage files, or private Python modules.
- Every refresh calls the public SonoffLAN service:

```yaml
action: sonoff.send_command
data:
  device: "<deviceid>"
  mode: api
  uiActive: <window seconds>
```

- The integration performs one refresh immediately on setup, then repeats on the configured interval.
- Each selected device gets its own manual refresh button.
- Manual refresh uses the same service call with the currently configured `uiActive` window.
- The relay state is never changed: only `uiActive` is sent.

## Configuration

Fields are the same in the initial config flow and options flow:

- `devices`: multiple selection of devices registered by SonoffLAN.
- `period_min`: refresh period in minutes.
- `window_sec`: duration of the `uiActive` activity window in seconds.

Defaults:

- `period_min`: `15`
- `window_sec`: `10`

Validation:

- at least one device must be selected;
- `period_min >= 1`;
- `window_sec >= 1`;
- `period_min * 60 >= window_sec`, so a scheduled window does not overlap the next scheduled refresh.

Changing options reloads the config entry and replaces buttons and the timer without requiring a Home Assistant restart.

## Entity model

- Buttons are grouped under one integration-owned device, `SonoffLAN Cloud Power Refresh`, to avoid creating duplicate copies of devices already owned by SonoffLAN.
- Button friendly name: `Refresh: <Sonoff device name>`.
- Button unique ID: `<config entry id>_<deviceid>`.
- Button icon: `mdi:cloud-refresh`.

## Integration boundaries

- The integration depends on the public `sonoff.send_command` service.
- It does not call eWeLink cloud APIs directly and does not copy the SonoffLAN cloud protocol.
- It does not import `custom_components.sonoff.*` or read `hass.data["sonoff"]`.
- The service returns no success/failure result, so the integration treats a completed service call as delivered and relies on Home Assistant state updates for observable results.

## Packaging

- Integration domain: `sonoff_power_refresh`.
- HACS category: `integration`.
- Metadata files: `custom_components/sonoff_power_refresh/manifest.json`, root-level `hacs.json`, `strings.json`, and `translations/en.json` / `translations/ru.json`.
- GitHub metadata is prepared for account `@yugarbar`, repository `sonofflan-refresh`, and developer display name `Yuriy78`; publishing is not part of this task.
- CI runs pytest, ruff, hassfest, and the HACS validation action.
- Existing CLI scripts and the YAML example remain as optional helpers; HACS installs only `custom_components/`.
