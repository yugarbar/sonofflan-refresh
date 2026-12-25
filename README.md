**English:** [README.md](README.md) | **Русский:** [README.ru.md](README.ru.md)

<p align="center"><img src="custom_components/sonoff_power_refresh/brand/icon@2x.png" width="256" alt="SonoffLAN Cloud Power Refresh icon"></p>

# sonofflan-cloud-power-refresh

Live power/current/voltage readings for Sonoff devices running through
eWeLink Cloud, in Home Assistant.

The [AlexxIT/SonoffLAN](https://github.com/AlexxIT/SonoffLAN) integration in cloud mode
does not refresh `sensor.*_power`, `sensor.*_current` and `sensor.*_voltage` until the device
itself requests fresh data. In the eWeLink app this happens when the device screen is opened —
so the readings "wake up" only when you open the app from a smartphone.

This repository contains a ready solution: a periodic `uiActive` request to the cloud
that wakes the device's data stream. **The relay state does not change** — the outlet
stays switched on.

## Problem

Typical symptoms:

* `sensor.*_power` is stuck at `0.0` (or at a stale value), although the outlet is under load;
* `sensor.*_voltage` is stuck at a value obtained several hours ago;
* there are no errors in the Home Assistant logs, the device is `online: true`;
* reloading the integration config entry does not help — the readings stay at `0.0`;
* in the eWeLink app the same readings refresh immediately.

Diagnosis in Home Assistant:

```bash
# current sensor state and time of the last update
curl -s -H "Authorization: Bearer $HASS_TOKEN" \
  "$HASS_URL/api/states/sensor.<device>_power" | python -m json.tool

# what eWeLink Cloud stores for the device (the data may be stale)
curl -s -H "Authorization: Bearer $HASS_TOKEN" \
  "$HASS_URL/api/diagnostics/config_entry/<entry_id>" | python -m json.tool
```

## Cause

eWeLink Cloud is not a push source for consumption parameters. It stores the last
value and updates it when the device reports itself. For devices with energy metering
(Sonoff S40, POWR3, etc.) the device sends `power`, `current` and `voltage` values only
in an "active" window, opened by the `uiActive` parameter.

The eWeLink app opens this window when the device screen is opened:

```
POST https://<region>-apia.coolkit.cc/v2/device/thing/status
{"type": 1, "id": "<deviceid>", "params": {"uiActive": 60}}
```

Home Assistant via SonoffLAN can send exactly the same request — with the
`sonoff.send_command` service.

## Solution

Periodically send `uiActive` via `sonoff.send_command` in `api` mode.

```yaml
action: sonoff.send_command
data:
  device: '<deviceid>'   # 10 digits, as in SonoffLAN
  mode: api              # required: mode: cloud does not refresh the readings
  uiActive: 60           # activity window, seconds
```

Key details (verified experimentally):

| Parameter | Value | Why |
|---|---|---|
| `mode` | `api` | `api` → `XRegistryCloud.set_device()` → `POST /v2/device/thing/status`. Mode `cloud` and an empty `query` do **not** refresh the readings. |
| `uiActive` | `60` | Working value. `300` does not extend the window — the data stream still stops after about a minute. |
| Repeated calls | allowed | Each request reopens the window. |

What happens after the request:

1. The device sends fresh `power` / `current` / `voltage` for about 60 seconds;
2. Home Assistant updates the sensors;
3. After a minute the stream stops, and the values freeze again — until the next request.

So the automation interval should be chosen by the desired refresh frequency. A value
of 10 minutes is a reasonable compromise: data freshness within 10 minutes with a single
service call.

### Safety

The request only affects reading data:

* in `params` **only** `uiActive` is passed — the `switch`/`switches` parameters are untouched;
* the `last_updated` of the `switch.*` entity does not change after the requests — the relay was not touched;
* the `sonoff.send_command` command in `api` mode does not change the outlet state.

If the outlet powers critical equipment (for example, a computer from which
control comes), this solution is safe: there is no shutdown either at installation or
while the automation runs.

## Home Assistant integration (HACS)

The repository also contains a full custom integration `sonoff_power_refresh`.
It does the same as the automation below, but without editing YAML: on schedule
(and by button) it sends `sonoff.send_command` in `api` mode with the `uiActive`
parameter, so eWeLink Cloud returns fresh `power` / `current` /
`voltage` readings for the selected devices. **The relay state does not change** — only
`uiActive` is sent to the cloud.

### Install via HACS (custom repository)

1. HACS → ⋮ → "Custom repositories";
2. paste the URL of this repository, category — "Integration";
3. install "SonoffLAN Cloud Power Refresh" and restart Home Assistant.

> **Important:** SonoffLAN (AlexxIT) must already be installed and
> loaded in Home Assistant before installation. Installing via HACS itself will
> succeed, but without SonoffLAN the integration will not work: setup will fail with
> the `no_sonoff_devices` error, and refresh is impossible — the only refresh
> channel is `sonoff.send_command` from SonoffLAN.

### Setup

**Settings → Devices & Services → Add Integration → SonoffLAN Cloud Power
Refresh**. Fields:

* `devices` — SonoffLAN devices whose power/current/voltage sensors to refresh;
* `period_min` — refresh period in minutes, default `15`;
* `window_sec` — `uiActive` activity window in seconds, default `10`:
  that many seconds after each refresh the device transmits fresh readings.

All three values can be changed later: **Settings → Devices & Services →
SonoffLAN Cloud Power Refresh → Configure**.

For each selected device a manual refresh button is created
(`Refresh: <device name>`) — on the integration device card.

### Alternative — automation and CLI scripts

If you do not want to install the custom integration, the variant below with
an automation in `automations.yaml` and the `scripts/` scripts is fully working and
does the same thing.

## Installation

### Variant 1 — by script (alternative to the integration)

```bash
python scripts/install_automation.py \
  --hass-url http://homeassistant.local:8123 \
  --token "$HASS_TOKEN" \
  --device 1002124094 \
  --interval 10
```

The script:

1. reads the current `automations.yaml` via the Configurator API;
2. adds (or replaces) the automation block with the specified `id`;
3. saves the file back and reloads automations (`automation.reload`);
4. verifies that the automation entity appeared in HA.

A backup of `automations.yaml` is made before writing.

### Variant 2 — manually

Add to `/config/automations.yaml`:

```yaml
- id: sonoff_power_refresh
  alias: 'Refresh Sonoff readings (every 10 minutes)'
  description: 'Requests live power readings from Sonoff via eWeLink Cloud.
    The relay state is not changed.'
  triggers:
  - trigger: time_pattern
    minutes: /10
  - trigger: homeassistant
    event: start
  actions:
  - action: sonoff.send_command
    data:
      device: '1002124094'
      mode: api
      uiActive: 60
    continue_on_error: true
  mode: single
```

Then reload automations: **Settings → Automations → ⋮ → Reload**
or `POST /api/services/automation/reload`.

Ready example file: [`examples/automations.yaml`](examples/automations.yaml).

## Verification

The full step-by-step diagnostics breakdown is in [docs/diagnostics.md](docs/diagnostics.md): how
to distinguish "the cloud does not send data" from "the device is offline", how to check the local
channel and how to run a controlled A/B test.

Quick check:

```bash
# 1) run a request and see that the readings changed
python scripts/check_refresh.py \
  --hass-url http://homeassistant.local:8123 --token "$HASS_TOKEN" \
  --device 1002124094 --wait 40

# 2) make sure the relay state did not change (last_updated before and after)
python scripts/check_refresh.py ... --watch-switch
```

The script prints the time of the last update of each sensor before and after the request and
explicitly shows whether the `switch.*` state changed.

Expected output:

```
sonoff  power     before=0.0 W   (stale, 4h12m)  after=86.13 W  updated=+2s
sonoff  current   before=0.0 A   (stale, 4h12m)  after=0.43 A  updated=+2s
sonoff  voltage   before=230.65 V (stale, 4h12m) after=225.52 V updated=+2s
switch  state     before=on (unchanged)         after=on (unchanged)
```

## Requirements

* Home Assistant with the `sonoff` integration (AlexxIT/SonoffLAN), version 3.13.3 or newer;
* a Sonoff device running through eWeLink Cloud (`cloud_auth: true`);
* access to the Configurator API (port 3218) for variant 1 — or manual editing of `automations.yaml`.

The integration must be exactly `sonoff` from AlexxIT. If Sonoff is configured through
another domain (`tuya`, `localtuya`), the solution does not apply.

## How to find `deviceid`

`deviceid` is the 10 digits in the `entity_id` of Sonoff entities:

```
sensor.gostinaia_rozetka_pk_sonoff_1002124094_power
                                   ^^^^^^^^^^ deviceid
```

Or from the diagnostics of the `sonoff` integration config entry:
`GET /api/diagnostics/config_entry/<entry_id>` → `data.devices` → device key.

## Limitations

* The solution works only for devices in **cloud** mode. For LAN mode SonoffLAN
  polls the device itself, and there is usually no problem.
* Readings are refreshed only within the activity window (~60 seconds) after a request.
  Between requests the values remain the last received ones.
* `uiActive` is an undocumented eWeLink Cloud parameter. It may change in the future;
  when updating the integration, re-check the behavior.

## License

MIT — see [LICENSE](LICENSE).

This repository does not contain SonoffLAN integration code. It describes how to call
its public `sonoff.send_command` service.