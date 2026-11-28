"""Faz 0: Her GET endpoint'ine bir istek at, yanıtı docs/api/ altına kaydet.

Kullanım:  python scripts/probe.py            (sadece GET: /policies, /events, /leads)
Yazma endpoint'lerini (quotes, messages, orders) burada DENEMEYİN; onları dokümana bakarak
tek bir test lead'iyle elle deneyip çıktıyı docs/api/ altına kaydedin.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gconnect.api.client import ApiError, SandboxClient
from gconnect.config import get_settings

OUT = Path(__file__).resolve().parents[1] / "docs" / "api"
GET_PATHS = ["/policies", "/events", "/leads"]


async def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    async with SandboxClient(get_settings()) as c:
        for path in GET_PATHS:
            name = path.strip("/").replace("/", "_")
            try:
                body = await c.get(path)
                (OUT / f"{name}.json").write_text(json.dumps(body, indent=2, ensure_ascii=False))
                print(f"OK   {path} -> docs/api/{name}.json")
            except ApiError as e:
                print(f"FAIL {path} -> {e.status}: {str(e.body)[:200]}")
            except Exception as e:  # noqa: BLE001 - probe her hatayı raporlayıp devam eder
                print(f"ERR  {path} -> {type(e).__name__}: {e}")


if __name__ == "__main__":
    asyncio.run(main())
