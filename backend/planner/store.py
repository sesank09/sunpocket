"""Site models and the shadow-window cache, on DynamoDB when configured.

The bundled JSON always works on its own. DynamoDB problems are logged and then
ignored, because a cache outage must not stop a plan.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections import OrderedDict
from pathlib import Path

from .model import canonical_json, validate_site

log = logging.getLogger("sunpocket")

CACHE_TTL_SEC = 7 * 24 * 3600
_REPO_DATA = Path(__file__).resolve().parents[2] / "data"


def load_bundled(data_dir: str | Path | None = None) -> dict[str, dict]:
    folder = Path(data_dir or os.environ.get("SUNPOCKET_DATA_DIR") or _REPO_DATA)
    site = validate_site(json.loads((folder / "demo-courtyard.json").read_text("utf-8")))
    return {site["id"]: site}


class MemoryCache:
    """Small least-recently-used cache, reused while a Lambda instance stays warm."""

    def __init__(self, size: int = 64):
        self._size = size
        self._items: OrderedDict[str, dict] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key: str) -> dict | None:
        with self._lock:
            if key not in self._items:
                return None
            self._items.move_to_end(key)
            return self._items[key]

    def put(self, key: str, value: dict) -> None:
        with self._lock:
            self._items[key] = value
            self._items.move_to_end(key)
            while len(self._items) > self._size:
                self._items.popitem(last=False)


class Store:
    def __init__(self, bundled: dict[str, dict], table=None):
        self._bundled = bundled
        self._table = table
        self._memory = MemoryCache()

    @classmethod
    def from_environment(cls) -> Store:
        table = None
        name = os.environ.get("SUNPOCKET_TABLE")
        if name:
            import boto3  # Provided by the Lambda runtime.
            from botocore.config import Config

            config = Config(connect_timeout=1, read_timeout=1, retries={"total_max_attempts": 2})
            table = boto3.resource("dynamodb", config=config).Table(name)
        return cls(load_bundled(), table)

    def _try(self, action: str, call):
        """Run one DynamoDB call. A failure is logged by type only and treated as absent."""
        if self._table is None:
            return None
        try:
            return call()
        except Exception as error:
            event = {"event": "store_fallback", "action": action, "error": type(error).__name__}
            log.warning(json.dumps(event))
            return None

    def get_site(self, site_id: str) -> dict | None:
        def read():
            item = self._table.get_item(Key={"pk": "SITE", "sk": site_id}).get("Item")
            return validate_site(json.loads(item["body"])) if item else None

        return self._try("get_site", read) or self._bundled.get(site_id)

    def list_sites(self) -> list[dict]:
        def read():
            rows = self._table.query(
                KeyConditionExpression="pk = :p",
                ExpressionAttributeValues={":p": "SITE"},
                Limit=50,
            )["Items"]
            return [validate_site(json.loads(row["body"])) for row in rows]

        stored = {site["id"]: site for site in self._try("list_sites", read) or []}
        return [site for _, site in sorted({**self._bundled, **stored}.items())]

    def get(self, key: str) -> dict | None:
        found = self._memory.get(key)
        if found is not None:
            return found

        def read():
            item = self._table.get_item(Key={"pk": f"CACHE#{key}", "sk": "day"}).get("Item")
            # DynamoDB removes expired rows late, so check the expiry here too.
            if not item or int(item["expiresAt"]) <= time.time():
                return None
            return json.loads(item["body"])

        found = self._try("get_cache", read)
        if found is not None:
            self._memory.put(key, found)
        return found

    def put(self, key: str, value: dict) -> None:
        self._memory.put(key, value)
        item = {
            "pk": f"CACHE#{key}",
            "sk": "day",
            "body": canonical_json(value),
            "expiresAt": int(time.time()) + CACHE_TTL_SEC,
        }
        self._try("put_cache", lambda: self._table.put_item(Item=item))
