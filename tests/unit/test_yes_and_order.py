from datetime import timedelta

import pytest

from gconnect.domain.models import Channel, Stage, YesClass, YesEvidence, utcnow
from gconnect.domain.state_machine import InvalidTransition, transition
from gconnect.domain.yes_classifier import classify_rule, combine, extract_quantity
from gconnect.guardrails.errors import OrderNotAllowed
from gconnect.guardrails.order import assert_can_order


@pytest.mark.parametrize("text,exp", [
    ("Evet, ayırın", YesClass.EXPLICIT),
    ("Yes, book it", YesClass.EXPLICIT),
    ("Tamam alıyorum", YesClass.EXPLICIT),
    ("Ja, bitte buchen", YesClass.EXPLICIT),
    ("Yes, book 2 tickets", YesClass.EXPLICIT),
    ("Sounds good", YesClass.AMBIGUOUS),
    ("Olabilir, düşüneyim", YesClass.AMBIGUOUS),
    ("Probably yes, let me check with my partner", YesClass.AMBIGUOUS),
    ("Evet ama yol masrafı karşılanırsa", YesClass.CONDITIONAL),
    ("Yes if you can do a discount", YesClass.CONDITIONAL),
    ("Evet, 4 kişi", YesClass.MISMATCH),
    ("Hayır, teşekkürler", YesClass.NO),
    ("No thanks", YesClass.NO),
    ("Nein danke", YesClass.NO),
    ("Etkinlik nerede?", YesClass.NONE),
    ("", YesClass.NONE),
])
def test_classify(text, exp, quote):
    assert classify_rule(text, closing_asked=True, quote=quote).cls == exp


def test_yes_without_closing_question_is_not_explicit(quote):
    assert classify_rule("Evet", closing_asked=False, quote=quote).cls == YesClass.AMBIGUOUS


def test_yes_without_quote_is_mismatch():
    assert classify_rule("Yes, book it", closing_asked=True, quote=None).cls == YesClass.MISMATCH


@pytest.mark.parametrize("text,n", [("biz 3 kişiyiz", None), ("3 kişi", 3), ("two tickets", 2), ("iki bilet", 2),
                                    ("4 of us", 4), ("zwei Karten", 2), ("saat 3'te", None)])
def test_extract_quantity(text, n):
    assert extract_quantity(text) == n


def test_combine_is_conservative(quote):
    r = classify_rule("Yes, book it", closing_asked=True, quote=quote)
    assert combine(r, YesClass.EXPLICIT) == YesClass.EXPLICIT
    assert combine(r, None) == YesClass.EXPLICIT
    assert combine(r, YesClass.AMBIGUOUS) == YesClass.AMBIGUOUS
    amb = classify_rule("maybe", closing_asked=True, quote=quote)
    assert combine(amb, YesClass.EXPLICIT) == YesClass.AMBIGUOUS  # LLM yükseltemez


def test_order_ok(yes_lead):
    assert assert_can_order(yes_lead) == "q1"


def test_order_no_yes(lead):
    with pytest.raises(OrderNotAllowed, match="evet"):
        assert_can_order(lead)


def test_order_twice_blocked(yes_lead):
    yes_lead.order_placed = True
    with pytest.raises(OrderNotAllowed, match="tek sipariş"):
        assert_can_order(yes_lead)


def test_order_yes_on_old_quote(yes_lead, quote):
    new = quote.model_copy(update={"quote_id": "q2"})
    yes_lead.quotes.append(new)
    with pytest.raises(OrderNotAllowed, match="eski teklif"):
        assert_can_order(yes_lead)


def test_order_expired_quote(yes_lead):
    yes_lead.quotes[0].expires_at = utcnow() - timedelta(seconds=1)
    with pytest.raises(OrderNotAllowed, match="süresi"):
        assert_can_order(yes_lead)


def test_order_quantity_mismatch(lead):
    lead.explicit_yes = YesEvidence(text="yes 4 tickets", channel=Channel.EMAIL, quote_id="q1", quantity=4)
    with pytest.raises(OrderNotAllowed, match="adet"):
        assert_can_order(lead)


def test_state_machine():
    assert transition(Stage.NEW, Stage.DISCOVERY) == Stage.DISCOVERY
    assert transition(Stage.QUOTED, Stage.DO_NOT_CONTACT) == Stage.DO_NOT_CONTACT
    with pytest.raises(InvalidTransition):
        transition(Stage.NEW, Stage.ORDERED)       # teklifsiz sipariş yok
    with pytest.raises(InvalidTransition):
        transition(Stage.DO_NOT_CONTACT, Stage.FOLLOW_UP)
    with pytest.raises(InvalidTransition):
        transition(Stage.ORDERED, Stage.ORDERED)
