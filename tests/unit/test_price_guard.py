from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gconnect.guardrails.price import extract_money, find_price_violations, parse_amount


@pytest.mark.parametrize("raw,exp", [
    ("299", "299"), ("1.299", "1299"), ("1,299", "1299"), ("1.299,50", "1299.50"),
    ("1,299.50", "1299.50"), ("299.5", "299.5"), ("299,99", "299.99"), ("12 500", "12500"),
])
def test_parse_amount(raw, exp):
    assert parse_amount(raw) == Decimal(exp)


@pytest.mark.parametrize("text", [
    "Toplam teklifiniz $598.", "Bilet başına 299 USD, toplam 598 USD.", "The total is $598.00",
    "Fiyat: 598", "Each ticket is 299 dollars", "USD 598",
])
def test_allowed_prices_pass(text, lead):
    assert find_price_violations(text, lead) == []


@pytest.mark.parametrize("text,bad", [
    ("Size özel $250 yapabilirim.", "250"),
    ("Toplam 550 USD olur.", "550"),
    ("That's about €550 for both of you.", "550"),          # elle döviz çevirisi
    ("Price is 199 per ticket", "199"),
    ("Toplam fiyat 598 EUR", "598"),                         # doğru rakam, YANLIŞ para birimi
    ("Normalde 400$ ama size 299$", "400"),
])
def test_invented_prices_blocked(text, bad, lead):
    v = find_price_violations(text, lead)
    assert v, text
    assert any(m.amount == Decimal(bad) for m in v)


@pytest.mark.parametrize("text", [
    "Etkinlik 29 Kasım'da, saat 14:00'te başlıyor.",
    "Kaç kişi geliyorsunuz? 3 kişi mi?",
    "The price for 2 people is $598.",
    "Size 2 Standart bilet ayırayım mı?",
    "We have 1000 founders from 30 countries.",
    "Call me at 10:30 tomorrow.",
    "Kristal Kule, 34. kat",
])
def test_no_false_alarms(text, lead):
    assert find_price_violations(text, lead) == []


def test_expired_quote_prices_not_allowed(lead):
    from datetime import timedelta

    from gconnect.domain.models import utcnow
    lead.quotes[0].expires_at = utcnow() - timedelta(minutes=1)
    assert find_price_violations("Toplam $598", lead)


def test_catalog_list_price_allowed(lead):
    assert find_price_violations("VIP bilet liste fiyatı $899", lead, catalog=[(Decimal(899), "USD")]) == []


@given(st.integers(min_value=1, max_value=100000).filter(lambda n: n not in (299, 598)))
def test_fuzz_any_other_dollar_amount_blocked(n):
    from gconnect.domain.models import Consent, Lead, Quote, QuoteLine
    lead = Lead(lead_id="L", consent=Consent(), quotes=[Quote(
        quote_id="q", lead_id="L", currency="USD", total=Decimal(598),
        lines=[QuoteLine(ticket_type="s", quantity=2, unit_price=Decimal(299))])])
    assert find_price_violations(f"Only ${n} today!", lead)


def test_extract_prefers_currency_match():
    ms = extract_money("toplam $598")
    assert len(ms) == 1 and ms[0].currency == "USD"
