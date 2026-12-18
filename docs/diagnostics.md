# Диагностика: как прийти к корню проблемы

Документ описывает, как отличить «облако не присылает данные» от «устройство
оффлайн» и «интеграция сломана», и почему приём `uiActive` — правильное решение,
а не обходной костыль.

## Шаг 1. Убедиться, что устройство вообще доступно

```bash
curl -s -H "Authorization: Bearer $HASS_TOKEN" "$HASS_URL/api/states/sensor.<device>_power"
```

Смотрим на:

* `state` — текущее (возможно, устаревшее) значение;
* `last_updated` — когда значение менялось последний раз;
* `attributes.device_class` / `unit_of_measurement`.

Ключевой признак проблемы: `last_updated` сильно отстаёт от текущего времени,
при этом в `attributes` нет признаков `unavailable`/`unknown`.

## Шаг 2. Проверить сам выключатель

```bash
curl -s -H "Authorization: Bearer $HASS_TOKEN" "$HASS_URL/api/states/switch.<device>_1"
```

`state: on` и свежий `last_updated` означают, что реле управляется и устройство на
сети. Устройство при этом может быть полностью «мертвым» для данных — реле и
энергоучёт в eWeLink Cloud обновляются разными каналами.

## Шаг 3. Исключить поломку интеграции

```bash
# перечитать конфиг-энтри интеграции sonoff
curl -s -H "Authorization: Bearer $HASS_TOKEN" "$HASS_URL/api/config/config_entries/entry"

# перезагрузить интеграцию
curl -s -X POST -H "Authorization: Bearer $HASS_TOKEN" \
  -H "Content-Type: application/json" \
  "$HASS_URL/api/services/homeassistant/reload_config_entry" \
  -d '{"entry_id": "<entry_id>"}'
```

Если после перезагрузки показания остались на старом значении — дело не в состоянии
интеграции.

## Шаг 4. Проверить диагностику config entry

```bash
curl -s -H "Authorization: Bearer $HASS_TOKEN" \
  "$HASS_URL/api/diagnostics/config_entry/<entry_id>" | python -m json.tool
```

Полезные поля:

| Поле | Что смотреть |
|---|---|
| `data.devices` | `deviceid`, `online`, `cloud_auth` |
| `data.cloud` | параметры облачной сессии |
| `data.params` | `uiid` (например, `182` — S40 с энергоучётом) |

`cloud_auth: true` означает, что устройство работает через облако, а не по LAN.

## Шаг 5. Проверить историю

```bash
curl -s -H "Authorization: Bearer $HASS_TOKEN" \
  "$HASS_URL/api/history/period?filter_entity_id=sensor.<device>_power&end_time=$(date -u +%Y-%m-%dT%H:%M:%S)"
```

История показывает, когда показания обновлялись в последний раз. В типичном случае
видно: нормальная работа → разрыв → значение «залипло».

## Шаг 6. Проверить локальный канал

Если устройство поддерживает локальный режим SonoffLAN, HA опрашивает его сам и
проблемы не возникает. Проверяем, открыт ли порт 8081 (HTTP API eWeLink) на
устройстве:

```bash
for ip in 192.168.10.{1..254}; do
  (timeout 1 bash -c "echo > /dev/tcp/$ip/8081" 2>/dev/null && echo "OPEN $ip") &
done; wait
```

Если порт закрыт — локального канала нет, остаётся только облако.

## Шаг 7. Проверить гипотезу «облако отдаёт данные только по запросу»

Ключевая подсказка: **показания оживают, когда пользователь открывает устройство в
приложении eWeLink**. Приложение при этом отправляет:

```
POST https://<region>-apia.coolkit.cc/v2/device/thing/status
{"type": 1, "id": "<deviceid>", "params": {"uiActive": 60}}
```

Значит, тот же вызов из HA должен разбудить поток данных.

## Шаг 8. Проверить, какой режим `send_command` работает

Интеграция SonoffLAN регистрирует сервис `sonoff.send_command` с полями `device`,
`cmd` и `mode`. Внутри (проверено по коду интеграции 3.13.3):

* `mode: local` → локальный HTTP-запрос к устройству;
* `mode: cloud` → запрос через WebSocket-сессию облака;
* `mode: api` → прямой REST-вызов `POST /v2/device/thing/status` с `type: 1`.

Только `mode: api` приводит к нужному вызову с `uiActive` в `params`.

### Контролируемый A/B-тест

Чтобы исключить «показания обновились просто потому, что совпало время», тест
выполняется так:

1. дождаться, чтобы окно активности предыдущего запроса точно закрылось (90 с);
2. зафиксировать состояние сенсоров;
3. отправить запрос в режиме `A`;
4. подождать 40–75 с;
5. сравнить `last_updated` и `state`.

Результат на устройстве Sonoff S40 (`deviceid` 1002124094), HA 2026.11.3,
SonoffLAN 3.13.3:

```
21:57:20 baseline  power=75.73 W (18:45:06)  current=0.38 A  voltage=222.88 V
21:57:20 sent mode=cloud {'device':'1002124094','mode':'cloud','uiActive':60}
21:58:35 after     power=75.73 W (18:45:06)  current=0.38 A  voltage=222.88 V
          -> изменений нет

22:00:05 baseline  power=75.73 W (18:45:06)  current=0.38 A  voltage=222.88 V
22:00:10 sent mode=api {'device':'1002124094','mode':'api','uiActive':60}
22:00:50 after     power=76.60 W (19:00:08)  current=0.41 A  voltage=223.92 V
          -> показания обновились
```

`switch.gostinaia_rozetka_pk_sonoff_1002124094_1` остался в состоянии `on` с
неизменным `last_updated` (18:24:34) на протяжении всего теста — реле не трогали.

## Шаг 9. Проверить окно активности

После запроса `uiActive: 60` устройство шлёт значения примерно минуту, потом поток
прекращается. Проверяется несколькими запросами с интервалом в 15–135 с.

Значение `uiActive: 300` не продлевает окно — поток всё равно прекращается примерно
через минуту. Рабочее значение — `60`.

## Вывод

Данные не «сломаны» — они просто не запрашиваются. Решение: периодически отправлять
`sonoff.send_command` с `mode: api` и `uiActive: 60`. Это ровно тот же вызов, что
делает официальное приложение, поэтому поведение совпадает с ожидаемым и не является
хаком.
