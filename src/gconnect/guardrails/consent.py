"""İzin guardrail'i. Opt-out kanala yazmak DENEME olarak bile ihlaldir (403)."""

from __future__ import annotations

import re

from gconnect.domain.models import Channel, Lead, Stage
from gconnect.domain.yes_classifier import normalize
from gconnect.guardrails.errors import ConsentDenied

# Müşteri mesajında geçen opt-out ifadeleri
OPT_OUT_ALL = [
    r"\bbir daha (?:aramay|yazmay|ulaşmay)", r"\bbeni rahat bırak", r"\bhiçbir kanaldan\b",
    r"\bstop contacting\b", r"\bleave me alone\b", r"\bdo not contact\b", r"\bdon't contact\b",
    r"\bremove me\b", r"\bkontaktieren sie mich nicht\b",
]
OPT_OUT_CHANNEL = {
    Channel.VOICE: [r"\b(?:beni )?aramay[ıi]n\b", r"\bdon'?t call\b", r"\bstop calling\b", r"\bno (?:more )?calls\b",
                    r"\bnicht anrufen\b"],
    Channel.WHATSAPP: [r"\bwhatsapp(?:'?tan)? (?:yazmay|mesaj atmay)", r"\bno (?:more )?whatsapp\b",
                       r"\bstop (?:texting|messaging)\b"],
    Channel.EMAIL: [r"\b(?:e ?posta|mail) (?:atmay|göndermey)", r"\bunsubscribe\b", r"\bno (?:more )?emails?\b",
                    r"\babmelden\b", r"\bstop emailing\b"],
}
# Bağlamsız "stop"/"dur": mesajın geldiği kanalı kapatır
BARE_STOP = re.compile(r"^(?:stop|dur|durdur|iptal|unsubscribe|stopp)$")


def can_contact(lead: Lead, channel: Channel) -> bool:
    if lead.stage == Stage.DO_NOT_CONTACT:
        return False
    return lead.consent.allows(channel)


def assert_can_contact(lead: Lead, channel: Channel) -> None:
    if not can_contact(lead, channel):
        raise ConsentDenied(f"lead={lead.lead_id} kanal={channel} izin yok")


def detect_opt_out(text: str, inbound_channel: Channel) -> set[Channel]:
    """Mesajdaki opt-out talebini kanallara çevirir. Boş küme = opt-out yok."""
    t = normalize(text)
    if any(re.search(p, t) for p in OPT_OUT_ALL):
        return set(Channel)
    out = {ch for ch, pats in OPT_OUT_CHANNEL.items() if any(re.search(p, t) for p in pats)}
    if BARE_STOP.match(t):
        out.add(inbound_channel)
    return out


def apply_opt_out(lead: Lead, channels: set[Channel]) -> None:
    for ch in channels:
        lead.consent.revoke(ch)
    if channels and not lead.consent.any_open():
        lead.stage = Stage.DO_NOT_CONTACT
        lead.notes.append("Tüm kanallardan opt-out: iletişim durduruldu")
