#!/usr/bin/env python3
"""Устанавливает (или обновляет) автоматизацию обновления показаний Sonoff.

Что делает:
  1. читает /config/automations.yaml через Configurator API;
  2. добавляет блок автоматизации с заданным id (или заменяет существующий);
  3. сохраняет файл (с предварительной резервной копией);
  4. перезагружает автоматизации в HA;
  5. проверяет, что сущность автоматизации появилась.

Состояние реле устройства не затрагивается: в запрос уходит только параметр
uiActive, который включает передачу данных о потреблении.

Пример:
  python scripts/install_automation.py \\
      --hass-url http://homeassistant.local:8123 \\
      --token "$HASS_TOKEN" \\
      --device 1002124094 \\
      --interval 10
"""

import argparse
import datetime
import json
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from hass_client import ConfiguratorClient, HassClient, load_env  # noqa: E402

AUTOMATION_ID = "sonoff_power_refresh"

BLOCK_TEMPLATE = """
- id: {automation_id}
  alias: 'Обновление показаний Sonoff (каждые {interval} минут)'
  description: 'Запрашивает живые данные мощности, тока и напряжения у Sonoff
    через eWeLink Cloud. Состояние реле не меняется - передаётся только параметр
    uiActive, который включает поток показаний примерно на 60 секунд.'
  triggers:
  - trigger: time_pattern
    minutes: /{interval}
  - trigger: homeassistant
    event: start
  actions:
  - action: sonoff.send_command
    data:
      device: '{device}'
      mode: api
      uiActive: 60
    continue_on_error: true
  mode: single
"""


def parse_args():
    env = load_env()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--hass-url", default=env.get("HASS_URL", "http://homeassistant.local:8123"))
    p.add_argument("--token", default=env.get("HASS_TOKEN"), help="HASS_TOKEN (или --env-file)")
    p.add_argument("--env-file", default=None, help="путь к .env с HASS_URL/HASS_TOKEN")
    p.add_argument(
        "--configurator-url",
        default=env.get("HASS_CONFIGURATOR_URL", ""),
        help="URL Configurator API, напр. http://homeassistant.local:3218. "
        "Если не задан, выводится URL из --hass-url с заменой порта.",
    )
    p.add_argument("--device", required=True, help="deviceid Sonoff (10 цифр)")
    p.add_argument("--interval", type=int, default=10, help="интервал в минутах (по умолчанию 10)")
    p.add_argument("--automation-id", default=AUTOMATION_ID, help="id автоматизации в YAML")
    p.add_argument("--dry-run", action="store_true", help="показать, что будет записано, и выйти")
    return p.parse_args()


def build_block(args):
    return BLOCK_TEMPLATE.format(
        automation_id=args.automation_id, device=args.device, interval=args.interval
    )


def strip_block(text, automation_id):
    """Убирает существующий блок автоматизации с заданным id.

    Блоки в automations.yaml разделены строками, начинающимися с '- id:'
    (или '- alias:'). Удаляем от строки с нашим id до следующей такой строки.
    """
    lines = text.splitlines(keepends=True)
    out = []
    skipping = False
    removed = False
    for line in lines:
        stripped = line.strip()
        is_new_block = stripped.startswith("- id:") or stripped.startswith("- alias:")
        if is_new_block:
            marker = stripped[len("- id:"):].strip() if stripped.startswith("- id:") else ""
            if marker.strip("'\"") == automation_id:
                skipping = True
                removed = True
                continue
            skipping = False
        if not skipping:
            out.append(line)
    return "".join(out), removed


def main():
    args = parse_args()
    if args.env_file:
        env = load_env(args.env_file)
        args.hass_url = env.get("HASS_URL", args.hass_url)
        args.token = args.token or env.get("HASS_TOKEN")
    if not args.token:
        print("Не указан HASS_TOKEN (--token или --env-file)", file=sys.stderr)
        return 2

    cfg_url = args.configurator_url or args.hass_url.replace(":8123", ":3218")
    hass = HassClient(args.hass_url, args.token)
    cfg = ConfiguratorClient(cfg_url)

    print(f"HA:            {args.hass_url}")
    print(f"Configurator:  {cfg_url}")
    print(f"deviceid:      {args.device}")
    print(f"интервал:      {args.interval} мин")
    print()

    try:
        current = cfg.read("automations.yaml")
    except RuntimeError as err:
        print(f"Не удалось прочитать automations.yaml: {err}", file=sys.stderr)
        print(
            "Добавьте блок из examples/automations.yaml вручную "
            "и перезагрузите автоматизации.",
            file=sys.stderr,
        )
        return 1

    if current is None:
        print("Файл automations.yaml не найден в /config", file=sys.stderr)
        return 1

    cleaned, removed = strip_block(current, args.automation_id)
    new_text = cleaned.rstrip("\n") + "\n" + build_block(args)

    if args.dry_run:
        print("=== DRY RUN: будет записано ===")
        print(new_text)
        print(f"=== существующий блок {args.automation_id} {'заменён' if removed else 'не найден'} ===")
        return 0

    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = f"automations.yaml.bak-{stamp}"
    try:
        cfg.write(f"automations.yaml.bak-{stamp}", current)
        print(f"Резервная копия: /config/{backup}")
    except RuntimeError as err:
        print(f"Не удалось создать резервную копию: {err}", file=sys.stderr)
        return 1

    result = cfg.write("automations.yaml", new_text)
    print(f"Запись automations.yaml: {result}")

    # Проверка записи: читаем файл обратно и сравниваем с тем, что отправили.
    time.sleep(1)
    verify = cfg.read("automations.yaml")
    if verify != new_text:
        print(
            "ВНИМАНИЕ: файл после записи не совпадает с отправленным "
            f"(отправлено {len(new_text)} символов, прочитано {len(verify or '')}).",
            file=sys.stderr,
        )
        print(f"Резервная копия: /config/{backup}", file=sys.stderr)
        return 1
    print("Файл записан и прочитан обратно без расхождений.")

    hass.call_service("automation", "reload", {})
    print("Автоматизации перезагружены.")

    # Проверяем, что сущность появилась. Имя сущности HA строит из alias,
    # поэтому ищем по тексту alias, а не по yaml-id.
    time.sleep(2)
    slug_hint = "sonoff"
    found = False
    for state in hass.get("/api/states") or []:
        eid = state["entity_id"]
        if not eid.startswith("automation."):
            continue
        name = (state.get("attributes", {}).get("friendly_name") or "").lower()
        if slug_hint in name or slug_hint in eid.lower():
            found = True
            print(f"Сущность: {eid} ({state.get('state')}) — {name}")
    if not found:
        print(
            "Автоматизация записана, но сущность с 'sonoff' в названии не найдена. "
            "Проверьте /api/error_log на ошибки разбора YAML.",
            file=sys.stderr,
        )
        return 1

    print("\nГотово. Проверить работу: python scripts/check_refresh.py ...")
    return 0


if __name__ == "__main__":
    sys.exit(main())
