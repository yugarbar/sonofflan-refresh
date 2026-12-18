#!/usr/bin/env python3
"""Проверяет, обновляются ли показания Sonoff, и показывает, что реле не трогали.

Скрипт запоминает состояние сенсоров и реле, отправляет запрос uiActive,
ждёт обновления и печатает сравнение «до / после».

Пример:
  python scripts/check_refresh.py \\
      --hass-url http://homeassistant.local:8123 --token "$HASS_TOKEN" \\
      --device 1002124094 --wait 40

Код возврата: 0 — показания обновились, 1 — не обновились, 2 — ошибка.
"""

import argparse
import datetime
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from hass_client import HassClient, load_env  # noqa: E402

SENSOR_SUFFIXES = ("power", "current", "voltage")


def parse_args():
    env = load_env()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--hass-url", default=env.get("HASS_URL", "http://homeassistant.local:8123"))
    p.add_argument("--token", default=env.get("HASS_TOKEN"))
    p.add_argument("--env-file", default=None)
    p.add_argument("--device", required=True, help="deviceid Sonoff (10 цифр)")
    p.add_argument("--wait", type=int, default=40, help="сколько секунд ждать обновления")
    p.add_argument(
        "--mode",
        default="api",
        choices=("api", "cloud"),
        help="режим запроса (api — рабочий, cloud — для сравнения)",
    )
    p.add_argument("--ui-active", type=int, default=60)
    p.add_argument(
        "--watch-switch",
        action="store_true",
        help="явно показать, изменилось ли состояние switch.* (не должно меняться)",
    )
    return p.parse_args()


def find_entities(hass, device):
    """Находит сенсоры мощности/тока/напряжения и switch по deviceid."""
    sensors, switches = {}, {}
    for state in hass.get("/api/states") or []:
        eid = state["entity_id"]
        if device not in eid:
            continue
        if eid.startswith("sensor."):
            for suffix in SENSOR_SUFFIXES:
                if eid.endswith("_" + suffix):
                    sensors[suffix] = state
        elif eid.startswith("switch."):
            switches[eid] = state
    return sensors, switches


def parse_ts(value):
    if not value:
        return None
    try:
        return datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def age_text(state):
    ts = parse_ts(state.get("last_updated"))
    if ts is None:
        return "?"
    delta = datetime.datetime.now(datetime.timezone.utc) - ts
    minutes, seconds = divmod(int(delta.total_seconds()), 60)
    if minutes >= 60:
        hours, minutes = divmod(minutes, 60)
        return f"{hours}h{minutes}m"
    return f"{minutes}m{seconds:02d}s"


def snapshot(sensors, switches):
    return {
        "sensors": {k: (v.get("state"), v.get("last_updated")) for k, v in sensors.items()},
        "switches": {k: (v.get("state"), v.get("last_updated")) for k, v in switches.items()},
    }


def main():
    args = parse_args()
    if args.env_file:
        env = load_env(args.env_file)
        args.hass_url = env.get("HASS_URL", args.hass_url)
        args.token = args.token or env.get("HASS_TOKEN")
    if not args.token:
        print("Не указан HASS_TOKEN (--token или --env-file)", file=sys.stderr)
        return 2

    hass = HassClient(args.hass_url, args.token)
    sensors, switches = find_entities(hass, args.device)
    if not sensors:
        print(f"Не найдено сенсоров Sonoff по deviceid {args.device}", file=sys.stderr)
        return 2

    before = snapshot(sensors, switches)
    print(f"Устройство {args.device}, сенсоров: {', '.join(sorted(sensors))}")
    print("\n--- ДО ---")
    for name, (value, ts) in before["sensors"].items():
        st = sensors[name]
        unit = st.get("attributes", {}).get("unit_of_measurement", "")
        print(f"  {name:<8} {value} {unit:<4} (обновлено {ts[11:19]}, возраст {age_text(st)})")
    for eid, (value, ts) in before["switches"].items():
        print(f"  {eid.rsplit('.', 1)[-1]:<8} {value} (состояние на {ts[11:19]})")

    payload = {"device": args.device, "mode": args.mode}
    if args.mode == "cloud":
        payload["uiActive"] = args.ui_active
    else:
        payload["uiActive"] = args.ui_active
    print(f"\nЗапрос: sonoff.send_command {json.dumps(payload)}")
    hass.call_service("sonoff", "send_command", payload)

    print(f"Жду до {args.wait} с ...")
    time.sleep(args.wait)

    sensors2, switches2 = find_entities(hass, args.device)
    after = snapshot(sensors2, switches2)

    print("\n--- ПОСЛЕ ---")
    changed = []
    for name in sorted(before["sensors"]):
        old_value, old_ts = before["sensors"][name]
        new_value, new_ts = after["sensors"].get(name, (None, None))
        st = sensors2.get(name, {})
        unit = st.get("attributes", {}).get("unit_of_measurement", "")
        moved = old_ts != new_ts
        if moved:
            changed.append(name)
        print(
            f"  {name:<8} {old_value} {unit:<4} -> {new_value} {unit:<4} "
            f"({'обновлено' if moved else 'БЕЗ ИЗМЕНЕНИЙ'}, {new_ts[11:19] if new_ts else '?'}, "
            f"возраст {age_text(st)})"
        )

    if args.watch_switch:
        print("\n--- СОСТОЯНИЕ РЕЛЕ ---")
        for eid, (new_value, new_ts) in after["switches"].items():
            old_value, old_ts = before["switches"].get(eid, (None, None))
            flag = "ИЗМЕНИЛОСЬ!" if old_ts != new_ts else "не менялось"
            print(f"  {eid}: {old_value} -> {new_value} ({flag})")

    print()
    if changed:
        print(f"OK: обновились показания: {', '.join(changed)}")
        return 0
    print("Показания не обновились.")
    if args.mode == "cloud":
        print("Подсказка: режим 'cloud' не обновляет показания — используйте mode=api.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
