**English:** [README.md](README.md) | **Русский:** [README.ru.md](README.ru.md)

<p align="center"><img src="custom_components/sonoff_power_refresh/brand/icon@2x.png" width="256" alt="Иконка SonoffLAN Cloud Power Refresh"></p>

# sonofflan-cloud-power-refresh

Живые показания мощности/тока/напряжения для Sonoff-устройств, работающих через
облако eWeLink, в Home Assistant.

Интеграция [AlexxIT/SonoffLAN](https://github.com/AlexxIT/SonoffLAN) в облачном режиме
не обновляет `sensor.*_power`, `sensor.*_current` и `sensor.*_voltage`, пока устройство
само не запросит актуальные данные. В приложении eWeLink это происходит при открытии
экрана устройства — поэтому показания «оживают» только когда вы заходите в приложение
со смартфона.

Этот репозиторий содержит готовое решение: периодический запрос `uiActive` к облаку,
который будит поток данных устройства. **Состояние реле при этом не меняется** — розетка
остаётся включённой.

## Проблема

Типичные симптомы:

* `sensor.*_power` застыл на `0.0` (или на старом значении), хотя розетка под нагрузкой;
* `sensor.*_voltage` застыл на значении, полученном несколько часов назад;
* в логах Home Assistant нет ошибок, устройство `online: true`;
* перезагрузка конфиг-энтри интеграции не помогает — показания остаются `0.0`;
* в приложении eWeLink те же показания обновляются сразу.

Диагностика в Home Assistant:

```bash
# текущее состояние сенсоров и время последнего обновления
curl -s -H "Authorization: Bearer $HASS_TOKEN" \
  "$HASS_URL/api/states/sensor.<device>_power" | python -m json.tool

# что облако eWeLink хранит по устройству (данные могут быть stale)
curl -s -H "Authorization: Bearer $HASS_TOKEN" \
  "$HASS_URL/api/diagnostics/config_entry/<entry_id>" | python -m json.tool
```

## Причина

eWeLink Cloud — не push-источник для параметров потребления. Он хранит последнее
значение и обновляет его, когда устройство сообщает о себе. Для устройств с
энергоучётом (Sonoff S40, POWR3 и т.п.) устройство шлёт значения `power`, `current`,
`voltage` только в «активном» окне, которое открывается параметром `uiActive`.

Приложение eWeLink открывает это окно при открытии экрана устройства:

```
POST https://<region>-apia.coolkit.cc/v2/device/thing/status
{"type": 1, "id": "<deviceid>", "params": {"uiActive": 60}}
```

Home Assistant через SonoffLAN умеет отправлять ровно такой же запрос — сервисом
`sonoff.send_command`.

## Решение

Периодически отправлять `uiActive` через `sonoff.send_command` в режиме `api`.

```yaml
action: sonoff.send_command
data:
  device: '<deviceid>'   # 10 цифр, как в SonoffLAN
  mode: api              # обязательно: mode: cloud не обновляет показания
  uiActive: 60           # окно активности, секунды
```

Ключевые детали (проверено экспериментально):

| Параметр | Значение | Почему |
|---|---|---|
| `mode` | `api` | `api` → `XRegistryCloud.set_device()` → `POST /v2/device/thing/status`. Режим `cloud` и пустой `query` показания **не** обновляют. |
| `uiActive` | `60` | Рабочее значение. `300` не продлевает окно — поток данных всё равно прекращается примерно через минуту. |
| Повторные вызовы | разрешены | Каждый запрос заново открывает окно. |

Что происходит после запроса:

1. Устройство примерно 60 секунд шлёт актуальные `power` / `current` / `voltage`;
2. Home Assistant обновляет сенсоры;
3. Через минуту поток прекращается, и значения снова остаются замороженными — до следующего запроса.

Поэтому интервал автоматизации стоит выбирать по желаемой частоте обновления. Значение
10 минут — разумный компромисс: свежесть данных в пределах 10 минут при одном вызове
сервиса.

### Безопасность

Запрос затрагивает только чтение данных:

* в `params` передаётся **только** `uiActive` — параметры `switch`/`switches` не затрагиваются;
* `last_updated` сущности `switch.*` после запросов не меняется — реле не трогали;
* команда `sonoff.send_command` в режиме `api` не меняет состояние розетки.

Если розетка питает критичное оборудование (например, компьютер, с которого идёт
управление), это решение безопасно: выключения не происходит ни при установке, ни при
работе автоматизации.

## Интеграция для Home Assistant (HACS)

Репозиторий также содержит полноценную custom-интеграцию `sonoff_power_refresh`.
Она делает то же, что и автоматизация ниже, но без правки YAML: по расписанию
(и по кнопке) отправляет `sonoff.send_command` в режиме `api` с параметром
`uiActive`, чтобы облако eWeLink отдавало свежие показания `power` / `current` /
`voltage` выбранных устройств. **Состояние реле не меняется** — в облако уходит
только `uiActive`.

### Установка через HACS (пользовательский репозиторий)

1. HACS → ⋮ → «Пользовательские репозитории» (Custom repositories);
2. вставьте URL этого репозитория, категория — «Интеграция» (Integration);
3. установите «SonoffLAN Cloud Power Refresh» и перезапустите Home Assistant.

> **Важно:** перед установкой SonoffLAN (AlexxIT) должен быть уже установлен и
> загружен в Home Assistant. Установка через HACS сама пройдёт, но без
> SonoffLAN интеграция не заработает: настройка завершится ошибкой
> `no_sonoff_devices`, а refresh невозможен — единственный канал обновления
> это `sonoff.send_command` от SonoffLAN.

### Настройка

**Настройки → Устройства и службы → Добавить интеграцию → SonoffLAN Cloud Power
Refresh**. Поля:

* `devices` — устройства SonoffLAN, чьи сенсоры мощности/тока/напряжения обновлять;
* `period_min` — период обновления в минутах, по умолчанию `15`;
* `window_sec` — окно активности `uiActive` в секундах, по умолчанию `10`:
  столько секунд после каждого обновления устройство передаёт свежие показания.

Все три значения можно изменить позже: **Настройки → Устройства и службы →
SonoffLAN Cloud Power Refresh → Настроить**.

Для каждого выбранного устройства создаётся кнопка ручного обновления
(`Refresh: <имя устройства>`) — на карточке устройства интеграции.

### Альтернатива — автоматизация и CLI-скрипты

Если ставить custom-интеграцию не хочется, описанный ниже вариант с
автоматизацией в `automations.yaml` и скриптами `scripts/` полностью рабочий и
делает то же самое.

## Установка

### Вариант 1 — скриптом (альтернатива интеграции)

```bash
python scripts/install_automation.py \
  --hass-url http://homeassistant.local:8123 \
  --token "$HASS_TOKEN" \
  --device 1002124094 \
  --interval 10
```

Скрипт:

1. прочитает текущий `automations.yaml` через Configurator API;
2. добавит (или заменит) блок автоматизации с указанным `id`;
3. сохранит файл обратно и перезагрузит автоматизации (`automation.reload`);
4. проверит, что сущность автоматизации появилась в HA.

Перед записью делается резервная копия `automations.yaml`.

### Вариант 2 — вручную

Добавьте в `/config/automations.yaml`:

```yaml
- id: sonoff_power_refresh
  alias: 'Обновление показаний Sonoff (каждые 10 минут)'
  description: 'Запрашивает живые данные мощности у Sonoff через eWeLink Cloud.
    Состояние реле не меняется.'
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

Затем перезагрузите автоматизации: **Настройки → Автоматизации → ⋮ → Перезагрузить**
или `POST /api/services/automation/reload`.

Готовый файл с примером: [`examples/automations.yaml`](examples/automations.yaml).

## Проверка

Полный пошаговый разбор диагностики — в [docs/diagnostics.md](docs/diagnostics.md): как
отличить «облако не присылает данные» от «устройство оффлайн», как проверить локальный
канал и как поставить контролируемый A/B-тест.

Быстрая проверка:

```bash
# 1) запустить запрос и посмотреть, что показания изменились
python scripts/check_refresh.py \
  --hass-url http://homeassistant.local:8123 --token "$HASS_TOKEN" \
  --device 1002124094 --wait 40

# 2) убедиться, что состояние реле не изменилось (last_updated до и после)
python scripts/check_refresh.py ... --watch-switch
```

Скрипт печатает время последнего обновления каждого сенсора до и после запроса и
явно показывает, менялось ли состояние `switch.*`.

Ожидаемый вывод:

```
sonoff  power     before=0.0 W   (stale, 4h12m)  after=86.13 W  updated=+2s
sonoff  current   before=0.0 A   (stale, 4h12m)  after=0.43 A  updated=+2s
sonoff  voltage   before=230.65 V (stale, 4h12m) after=225.52 V updated=+2s
switch  state     before=on (unchanged)         after=on (unchanged)
```

## Требования

* Home Assistant с интеграцией `sonoff` (AlexxIT/SonoffLAN), версия 3.13.3 или новее;
* устройство Sonoff, работающее через облако eWeLink (`cloud_auth: true`);
* доступ к Configurator API (порт 3218) для варианта 1 — или правка `automations.yaml`
  вручную.

Интеграция должна быть именно `sonoff` из AlexxIT. Если Sonoff у вас настроен через
другой домен (`tuya`, `localtuya`), решение не применимо.

## Как узнать `deviceid`

`deviceid` — это 10 цифр в `entity_id` сущностей Sonoff:

```
sensor.gostinaia_rozetka_pk_sonoff_1002124094_power
                                  ^^^^^^^^^^ deviceid
```

Либо из диагностики config entry интеграции `sonoff`:
`GET /api/diagnostics/config_entry/<entry_id>` → `data.devices` → ключ устройства.

## Ограничения

* Решение работает только для устройств в **облачном** режиме. Для LAN-режима SonoffLAN
  опрашивает устройство сам, и проблемы обычно нет.
* Показания обновляются только в пределах окна активности (~60 секунд) после запроса.
  Между запросами значения остаются последними полученными.
* `uiActive` — undocumented-параметр eWeLink Cloud. Он может измениться в будущем;
  при обновлении интеграции стоит перепроверить поведение.

## Лицензия

MIT — см. [LICENSE](LICENSE).

Этот репозиторий не содержит кода интеграции SonoffLAN. Он описывает способ вызвать
её публичный сервис `sonoff.send_command`.
