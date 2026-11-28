from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest

from gconnect.domain.models import Channel, Consent, Lead, Quote, QuoteLine, YesEvidence, utcnow
from gconnect.store.db import connect


@pytest.fixture
def quote() -> Quote:
    return Quote(
        quote_id="q1", lead_id="L1", currency="USD", total=Decimal(598),
        lines=[QuoteLine(ticket_type="standard", quantity=2, unit_price=Decimal(299))],
        expires_at=utcnow() + timedelta(hours=1),
    )


@pytest.fixture
def lead(quote: Quote) -> Lead:
    return Lead(lead_id="L1", consent=Consent(voice=True, whatsapp=True, email=False), quotes=[quote])


@pytest.fixture
def yes_lead(lead: Lead) -> Lead:
    lead.explicit_yes = YesEvidence(text="Yes, book 2 tickets", channel=Channel.WHATSAPP, quote_id="q1", quantity=2)
    return lead


@pytest.fixture
def conn():
    c = connect(":memory:")
    yield c
    c.close()
