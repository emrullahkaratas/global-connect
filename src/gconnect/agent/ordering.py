"""Sipariş akışı: guardrail -> DB rezervasyonu -> API -> onay. Tek sipariş 3 katmanda korunur:
1) Lead.order_placed bayrağı, 2) orders tablosunda lead_id PRIMARY KEY, 3) aynı Idempotency-Key.
"""

from __future__ import annotations

from dataclasses import dataclass

from gconnect.api.client import ApiError, make_idempotency_key
from gconnect.api.endpoints import Api
from gconnect.domain.models import Lead, Stage
from gconnect.guardrails.errors import OrderNotAllowed
from gconnect.guardrails.order import assert_can_order
from gconnect.store.repo import AuditRepo, LeadRepo, OrderRepo


@dataclass
class OrderResult:
    placed: bool
    reason: str
    order_id: str | None = None


async def place_order(lead: Lead, api: Api, leads: LeadRepo, orders: OrderRepo, audit: AuditRepo,
                      *, event_id: str | None) -> OrderResult:
    try:
        quote_id = assert_can_order(lead)
    except OrderNotAllowed as e:
        audit.log("order", "blocked", lead_id=lead.lead_id, event_id=event_id, detail=str(e))
        return OrderResult(False, str(e))

    yes = lead.explicit_yes
    assert yes is not None
    # Key quote'a bağlı (event'e değil): iki kanaldan gelen "evet" aynı key'i üretir.
    key = make_idempotency_key(lead.lead_id, "order", None, {"quote_id": quote_id})
    if not orders.reserve(lead.lead_id, quote_id, key, yes.text, yes.channel.value):
        audit.log("order", "blocked", lead_id=lead.lead_id, event_id=event_id, detail="DB: zaten sipariş var")
        return OrderResult(False, "zaten sipariş var")

    try:
        resp = await api.confirm_order(lead.lead_id, quote_id, idempotency_key=key)
    except ApiError as e:
        if 400 <= e.status < 500:
            orders.release(lead.lead_id)  # sunucu kesin reddetti -> rezervasyonu kaldır
        audit.log("order", "error", lead_id=lead.lead_id, event_id=event_id,
                  detail={"status": e.status, "body": e.body})
        return OrderResult(False, f"API {e.status}")
    # Ağ hatası (timeout vb.) yukarı fırlar: rezervasyon 'pending' kalır, retry aynı key ile yapılır.

    order_id = str((resp or {}).get("order_id") or (resp or {}).get("id") or key)  # TODO(api): alan adı
    orders.confirm(lead.lead_id, order_id)
    lead.order_placed, lead.order_id, lead.stage = True, order_id, Stage.ORDERED
    lead.notes.append(f"Sipariş {order_id}: '{yes.text}' ({yes.channel}, {yes.at.isoformat()})")
    leads.upsert(lead)
    audit.log("order", "sent", lead_id=lead.lead_id, event_id=event_id,
              detail={"order_id": order_id, "quote_id": quote_id, "yes": yes.text})
    return OrderResult(True, "ok", order_id)
