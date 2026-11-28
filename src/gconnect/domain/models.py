"""Domain modelleri. Hiçbir I/O yok; diğer katmanlar buna bağlıdır, bu hiçbir şeye bağlı değildir.

API alanları henüz kesin değil: `TODO(api)` işaretli yerler gerçek yanıt örnekleri
docs/api/ altına kaydedilince güncellenecek.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


def utcnow() -> datetime:
    return datetime.now(UTC)


class Channel(StrEnum):
    VOICE = "voice"
    WHATSAPP = "whatsapp"
    EMAIL = "email"


class Stage(StrEnum):
    NEW = "new"
    DISCOVERY = "discovery"
    QUOTED = "quoted"
    OBJECTION = "objection"
    FOLLOW_UP = "follow_up"
    CLOSING = "closing"
    ORDERED = "ordered"
    CLOSED_WON = "closed_won"
    LOST = "lost"
    DO_NOT_CONTACT = "do_not_contact"


class YesClass(StrEnum):
    EXPLICIT = "explicit"        # "Evet, ayırın" -> sipariş
    AMBIGUOUS = "ambiguous"      # "Olabilir" -> netleştir
    CONDITIONAL = "conditional"  # "Evet ama ..." -> şartı kontrol et
    MISMATCH = "mismatch"        # "Evet, 4 kişi" ama quote 1 kişilik -> yeni quote
    NO = "no"                    # "Hayır"
    NONE = "none"                # karar ifadesi yok


class _Base(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=False)


class Consent(_Base):
    """Kanal izinleri. Varsayılan: izin YOK (bilinmiyorsa yazma)."""

    voice: bool = False
    whatsapp: bool = False
    email: bool = False

    def allows(self, channel: Channel) -> bool:
        return bool(getattr(self, channel.value))

    def revoke(self, channel: Channel) -> None:
        setattr(self, channel.value, False)

    def any_open(self) -> bool:
        return self.voice or self.whatsapp or self.email


class QuoteLine(_Base):
    ticket_type: str
    quantity: int = Field(ge=1)
    unit_price: Decimal | None = None


class Quote(_Base):
    quote_id: str
    lead_id: str
    lines: list[QuoteLine]
    total: Decimal  # TODO(api): sunucu alan adını doğrula (total / amount / price)
    currency: str   # sunucudan gelir, asla kendimiz belirlemeyiz
    expires_at: datetime | None = None
    created_at: datetime = Field(default_factory=utcnow)

    @property
    def total_quantity(self) -> int:
        return sum(line.quantity for line in self.lines)

    def is_valid(self, now: datetime | None = None) -> bool:
        if self.expires_at is None:
            return True
        return (now or utcnow()) < self.expires_at


class YesEvidence(_Base):
    text: str
    channel: Channel
    at: datetime = Field(default_factory=utcnow)
    quote_id: str
    quantity: int | None = None      # müşterinin söylediği adet (varsa)
    ticket_type: str | None = None   # müşterinin söylediği bilet (varsa)
    source_event_id: str | None = None


class Lead(_Base):
    lead_id: str
    name: str | None = None
    region: str | None = None
    timezone: str | None = None
    language: str | None = None
    preferred_channel: Channel | None = None
    consent: Consent = Field(default_factory=Consent)
    stage: Stage = Stage.NEW
    team_size: int | None = None
    needs: list[str] = Field(default_factory=list)
    quotes: list[Quote] = Field(default_factory=list)
    explicit_yes: YesEvidence | None = None
    order_placed: bool = False
    order_id: str | None = None
    notes: list[str] = Field(default_factory=list)

    @property
    def current_quote(self) -> Quote | None:
        return self.quotes[-1] if self.quotes else None


class Event(_Base):
    event_id: str
    type: str          # TODO(api): event tiplerini /events örneklerinden çıkar
    lead_id: str | None = None
    payload: dict = Field(default_factory=dict)
    occurred_at: datetime | None = None
