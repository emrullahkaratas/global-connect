"""Fiyat guardrail'i: giden metindeki her PARASAL ifade, geçerli bir quote'ta ya da
liste fiyatında bulunmalı. Tarih, saat, kişi sayısı gibi sayılar fiyat değildir.

Parasal ifade sayılanlar:
  * para birimi sembolü/kodu/adı bitişik sayı: "$299", "299 USD", "€1.299,00", "450 TL", "250 dolar"
  * fiyat bağlam kelimesinden hemen sonra gelen sayı: "fiyat 299", "price is 299", "toplam: 598"
    (arkasından kişi/bilet gibi birim geliyorsa sayılmaz: "price for 2 people")
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from gconnect.domain.models import Lead

_CUR_SYMBOL = {"$": "USD", "€": "EUR", "£": "GBP", "₺": "TRY"}
_CUR_WORD = {
    "usd": "USD", "dollar": "USD", "dollars": "USD", "dolar": "USD",
    "eur": "EUR", "euro": "EUR", "euros": "EUR", "avro": "EUR",
    "gbp": "GBP", "pound": "GBP", "pounds": "GBP", "sterlin": "GBP",
    "try": "TRY", "tl": "TRY", "lira": "TRY",
    "aed": "AED", "cad": "CAD", "chf": "CHF",
}
_NUM = r"\d{1,3}(?:[.,\s]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?"
_WORDS = "|".join(sorted(_CUR_WORD, key=len, reverse=True))
_SYMS = "".join(re.escape(s) for s in _CUR_SYMBOL)

_RE_SYM_BEFORE = re.compile(rf"([{_SYMS}])\s?({_NUM})")
_RE_CODE_BEFORE = re.compile(rf"\b({_WORDS})\s?({_NUM})\b", re.IGNORECASE)
_RE_AFTER = re.compile(rf"({_NUM})\s?(?:([{_SYMS}])|\b({_WORDS})\b)", re.IGNORECASE)
_CTX = r"fiyat[ıi]?|ücret[i]?|tutar[ıi]?|toplam|price|cost|costs|total|fee|preis|kosten|gesamt"
_UNIT_AFTER = r"\s*(?:kişi|bilet|tane|adet|people|persons?|tickets?|seats?|personen|karten|gün|days?)\b"
_RE_CTX = re.compile(
    rf"\b(?:{_CTX})\b(?:\s+(?:is|are|olarak|ise|of|için|for|:|=|beträgt|sadece|only|just))*\s*:?\s*({_NUM})(?!{_UNIT_AFTER})(?![:.]\d)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Money:
    amount: Decimal
    currency: str | None
    raw: str


def parse_amount(raw: str) -> Decimal | None:
    s = raw.replace(" ", "").replace(" ", "")
    if "," in s and "." in s:
        dec = "," if s.rfind(",") > s.rfind(".") else "."
        thou = "." if dec == "," else ","
        s = s.replace(thou, "").replace(dec, ".")
    elif "," in s or "." in s:
        sep = "," if "," in s else "."
        head, _, tail = s.rpartition(sep)
        if len(tail) == 3 and s.count(sep) >= 1 and head:  # binlik ayırıcı: 1.299 / 1,299
            s = s.replace(sep, "")
        else:
            s = s.replace(",", ".")
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def extract_money(text: str) -> list[Money]:
    found: dict[tuple[int, int], Money] = {}

    def add(span: tuple[int, int], num: str, cur: str | None, raw: str) -> None:
        amt = parse_amount(num)
        if amt is None:
            return
        for (s, e) in list(found):  # çakışan eşleşmelerden para birimli olanı tut
            if s < span[1] and span[0] < e:
                if found[(s, e)].currency is None and cur is not None:
                    del found[(s, e)]
                else:
                    return
        found[span] = Money(amt, cur, raw)

    for m in _RE_SYM_BEFORE.finditer(text):
        add(m.span(), m.group(2), _CUR_SYMBOL[m.group(1)], m.group(0))
    for m in _RE_CODE_BEFORE.finditer(text):
        add(m.span(), m.group(2), _CUR_WORD[m.group(1).lower()], m.group(0))
    for m in _RE_AFTER.finditer(text):
        cur = _CUR_SYMBOL.get(m.group(2) or "") or _CUR_WORD.get((m.group(3) or "").lower())
        add(m.span(), m.group(1), cur, m.group(0))
    for m in _RE_CTX.finditer(text):
        add(m.span(1), m.group(1), None, m.group(0))
    return list(found.values())


def allowed_prices(lead: Lead, catalog: Iterable[tuple[Decimal, str]] = ()) -> set[tuple[Decimal, str]]:
    """Geçerli (süresi dolmamış) quote'lardaki toplam + birim fiyatlar ve katalog liste fiyatları."""
    out: set[tuple[Decimal, str]] = {(Decimal(a).normalize(), c.upper()) for a, c in catalog}
    for q in lead.quotes:
        if not q.is_valid():
            continue
        cur = q.currency.upper()
        out.add((q.total.normalize(), cur))
        for line in q.lines:
            if line.unit_price is not None:
                out.add((line.unit_price.normalize(), cur))
    return out


def find_price_violations(text: str, lead: Lead, catalog: Iterable[tuple[Decimal, str]] = ()) -> list[Money]:
    allowed = allowed_prices(lead, catalog)
    amounts_any_cur = {a for a, _ in allowed}
    bad: list[Money] = []
    for money in extract_money(text):
        amt = money.amount.normalize()
        if money.currency is None:
            ok = amt in amounts_any_cur
        else:
            ok = (amt, money.currency) in allowed
        if not ok:
            bad.append(money)
    return bad
