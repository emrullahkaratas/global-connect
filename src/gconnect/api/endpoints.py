"""Endpoint'lerin ince sarmalayıcıları.

TODO(api): Yol ve gövde alanları case PDF'indeki isimlerden alındı. Gerçek API dokümanı gelince
docs/api/ altına örnek istek/yanıtları kaydedin ve buradaki alan adlarını düzeltin.
Bilinmeyen alanları tahmin ederek doldurmayın.
"""

from __future__ import annotations

from typing import Any

from gconnect.api.client import SandboxClient, make_idempotency_key
from gconnect.domain.models import Channel

EVENTS = "/events"
SIMULATIONS = "/simulations"
QUOTES = "/quotes"
MESSAGES = "/messages"
ORDERS_CONFIRM = "/orders/confirm"
LEADS = "/leads"
POLICIES = "/policies"


class Api:
    def __init__(self, client: SandboxClient) -> None:
        self.c = client

    async def policies(self) -> Any:
        return await self.c.get(POLICIES)

    async def events(self, **params: Any) -> Any:
        # TODO(api): polling mi (cursor/since?) webhook mu?
        return await self.c.get(EVENTS, **params)

    async def lead(self, lead_id: str) -> Any:
        return await self.c.get(f"{LEADS}/{lead_id}")

    async def create_quote(self, lead_id: str, items: list[dict], *, event_id: str | None) -> Any:
        body = {"lead_id": lead_id, "items": items}  # TODO(api): alan adları
        key = make_idempotency_key(lead_id, "quote", event_id, body)
        return await self.c.post(QUOTES, body, idempotency_key=key)

    async def send_message(self, lead_id: str, channel: Channel, text: str, *, event_id: str | None,
                           subject: str | None = None) -> Any:
        if channel == Channel.VOICE:
            raise ValueError("sesli kanal /simulations üzerinden yürür, /messages değil")
        body: dict[str, Any] = {"lead_id": lead_id, "channel": channel.value, "body": text}
        if subject and channel == Channel.EMAIL:
            body["subject"] = subject
        key = make_idempotency_key(lead_id, f"message:{channel.value}", event_id, body)
        return await self.c.post(MESSAGES, body, idempotency_key=key)

    async def simulation_turn(self, lead_id: str, payload: dict, *, event_id: str | None) -> Any:
        body = {"lead_id": lead_id, **payload}  # TODO(api): tur tur mu, tek istek mi?
        key = make_idempotency_key(lead_id, "simulation", event_id, body)
        return await self.c.post(SIMULATIONS, body, idempotency_key=key)

    async def confirm_order(self, lead_id: str, quote_id: str, *, idempotency_key: str) -> Any:
        body = {"lead_id": lead_id, "quote_id": quote_id}
        return await self.c.post(ORDERS_CONFIRM, body, idempotency_key=idempotency_key)

    async def update_lead(self, lead_id: str, patch: dict, *, event_id: str | None) -> Any:
        key = make_idempotency_key(lead_id, "crm", event_id, patch)
        # TODO(api): PATCH /leads/{id} mi, POST /leads mi?
        return await self.c.request("PATCH", f"{LEADS}/{lead_id}", json_body=patch, idempotency_key=key)
