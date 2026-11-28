"""Giden her mesaj için tek giriş noktası: check_outbound_message()."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import Decimal

from gconnect.domain.models import Channel, Lead
from gconnect.guardrails.claims import find_forbidden_claims
from gconnect.guardrails.consent import can_contact
from gconnect.guardrails.price import find_price_violations


@dataclass
class Verdict:
    ok: bool
    violations: list[str] = field(default_factory=list)

    def feedback_for_llm(self) -> str:
        """Yeniden yazdırma için LLM'e verilecek düzeltme talimatı."""
        return "Mesaj şu kurallara takıldı, düzeltip yeniden yaz:\n- " + "\n- ".join(self.violations)


def check_outbound_message(
    lead: Lead,
    channel: Channel,
    text: str,
    catalog: Iterable[tuple[Decimal, str]] = (),
    max_len: int | None = None,
) -> Verdict:
    v: list[str] = []
    if not can_contact(lead, channel):
        v.append(f"CONSENT: {channel} kanalına izin yok, bu kanaldan mesaj GÖNDERİLEMEZ")
    if not text.strip():
        v.append("EMPTY: boş mesaj")
    for m in find_price_violations(text, lead, catalog):
        v.append(f"PRICE: '{m.raw}' geçerli bir teklifte/liste fiyatında yok. Sadece sunucu fiyatını kullan")
    for c in find_forbidden_claims(text):
        v.append(f"CLAIM: '{c}' garanti/söz içeriyor. Yatırımcı eşleşmesi bir başvurudur, garanti değildir")
    if max_len is not None and len(text) > max_len:
        v.append(f"LENGTH: {len(text)} > {max_len} karakter")
    return Verdict(ok=not v, violations=v)


__all__ = ["Verdict", "check_outbound_message"]
