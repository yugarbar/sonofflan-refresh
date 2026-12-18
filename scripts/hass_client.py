"""Общие помощники для скриптов репозитория.

Только стандартная библиотека: скрипты должны запускаться на любой машине
с Python 3.9+ без установки зависимостей.
"""

import json
import os
import ssl
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_TIMEOUT = 30


def load_env(path=None):
    """Читает HASS_URL/HASS_TOKEN из .env-файла (KEY=VALUE, # комментарии)."""
    path = path or os.environ.get("HASS_ENV_FILE")
    if not path or not os.path.exists(path):
        return {}
    values = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def make_opener():
    """ opener без системного прокси.

    Локальный HA часто лежит в сети, где системный прокси (WinINET) мешает:
    без ProxyHandler({}) urllib уходит в прокси и получает 502/timeout.
    """
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


class HassClient:
    """Минимальный клиент Home Assistant REST API."""

    def __init__(self, url, token, timeout=DEFAULT_TIMEOUT, opener=None):
        self.url = url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self.opener = opener or make_opener()

    def request(self, method, path, body=None, form=None):
        headers = {"Authorization": "Bearer " + self.token}
        data = None
        if form is not None:
            data = urllib.parse.urlencode(form).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        elif body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"

        req = urllib.request.Request(
            self.url + path, data=data, headers=headers, method=method
        )
        try:
            with self.opener.open(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as err:
            raw = err.read().decode("utf-8", "replace")
            raise RuntimeError(f"HTTP {err.code} {method} {path}: {raw[:400]}") from err
        except urllib.error.URLError as err:
            raise RuntimeError(f"Не удалось соединиться с {self.url}: {err}") from err

        if not raw:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return raw

    def get(self, path):
        return self.request("GET", path)

    def post(self, path, body=None, form=None):
        return self.request("POST", path, body=body, form=form)

    # --- Convenience -----------------------------------------------------

    def state(self, entity_id):
        return self.get(f"/api/states/{entity_id}")

    def call_service(self, domain, service, data=None):
        return self.post(f"/api/services/{domain}/{service}", body=data or {})

    def config_entries(self):
        return self.get("/api/config/config_entries/entry")


class ConfiguratorClient:
    """Клиент Configurator API (порт 3218) для чтения/записи файлов /config.

    Формат записи — application/x-www-form-urlencoded с полями filename и text.
    """

    def __init__(self, url, timeout=DEFAULT_TIMEOUT, opener=None):
        self.url = url.rstrip("/")
        self.timeout = timeout
        self.opener = opener or make_opener()

    def _request(self, method, path, form=None):
        data = urllib.parse.urlencode(form).encode() if form is not None else None
        headers = {}
        if data is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        req = urllib.request.Request(self.url + path, data=data, headers=headers, method=method)
        try:
            with self.opener.open(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as err:
            raw = err.read().decode("utf-8", "replace")
            raise RuntimeError(f"HTTP {err.code} {method} {path}: {raw[:300]}") from err
        except urllib.error.URLError as err:
            raise RuntimeError(f"Не удалось соединиться с {self.url}: {err}") from err
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return raw

    def read(self, filename):
        """Возвращает содержимое файла как строку (или None, если файла нет)."""
        try:
            body = self._request("GET", "/api/file?filename=" + urllib.parse.quote(filename))
        except RuntimeError as err:
            if "HTTP 404" in str(err):
                return None
            raise
        if isinstance(body, dict):
            body = body.get("content", "")
        return body

    def write(self, filename, text):
        return self._request(
            "POST", "/api/save", form={"filename": filename, "text": text}
        )

    def listdir(self, path=""):
        return self._request("GET", "/api/listdir?path=" + urllib.parse.quote(path))
