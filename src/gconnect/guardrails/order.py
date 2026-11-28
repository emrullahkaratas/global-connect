"""Sipariş guardrail'i: açık evet + geçerli quote + tek sipariş."""

from __future__ import annotations

from datetime import datetime

from gconnect.domain.models import Lead
from gconnect.guardrails.errors import OrderNotAllowed


def assert_can_order(lead: Lead, now: datetime | None = None) -> str:
    """Sipariş açılabiliyorsa onaylanacak quote_id'yi döner; yoksa OrderNotAllowed."""
    if lead.order_placed or lead.order_id:
        raise OrderNotAllowed("bu lead için zaten sipariş var (tek sipariş kuralı)")
    yes = lead.explicit_yes
    if yes is None:
        raise OrderNotAllowed("kayıtlı açık 'evet' yok")
    quote = lead.current_quote
    if quote is None:
        raise OrderNotAllowed("geçerli teklif yok")
    if yes.quote_id != quote.quote_id:
        raise OrderNotAllowed(f"'evet' eski teklife ait ({yes.quote_id}), güncel teklif {quote.quote_id}")
    if not quote.is_valid(now):
        raise OrderNotAllowed(f"teklifin süresi dolmuş ({quote.quote_id})")
    if yes.quantity is not None and yes.quantity != quote.total_quantity:
        raise OrderNotAllowed(f"adet uyuşmuyor: evet={yes.quantity}, teklif={quote.total_quantity}")
    if yes.ticket_type is not None and yes.ticket_type not in {l.ticket_type for l in quote.lines}:
        raise OrderNotAllowed(f"bilet tipi uyuşmuyor: evet={yes.ticket_type}")
    return quote.quote_id
