"""Müşteri cevabının "evet" sınıflandırması (kural katmanı).

Kural katmanı TEMKİNLİDİR: emin değilse AMBIGUOUS döner. LLM sınıflandırıcısı sonradan
eklenecek; `combine()` ikisini birleştirir ve EXPLICIT için iki taraf da uyuşmalıdır.

Önemli: Bu sınıflandırma yalnızca agent bir KAPANIŞ sorusu sorduktan sonraki cevaba
uygulanmalı ("Size 2 Standart bilet ayırayım mı?"). Başka bir soruya verilen "evet"
satın alma onayı değildir -> `closing_asked=False` ise asla EXPLICIT dönmez.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from gconnect.domain.models import Quote, YesClass


def normalize(text: str) -> str:
    """Türkçe güvenli küçük harf + aksan/noktalama sadeleştirme (ı/i korunur)."""
    t = text.replace("İ", "i").replace("I", "ı").lower()
    t = unicodedata.normalize("NFKC", t)
    t = re.sub(r"[^\w\s']", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _any(patterns: list[str], text: str) -> bool:
    return any(re.search(p, text) for p in patterns)


# Ret (önce kontrol edilir; "evet" geçse bile "hayır, istemiyorum" ret sayılır)
NO_PATTERNS = [
    r"\bhayır\b", r"\bistemiyorum\b", r"\bgerek yok\b", r"\bilgilenmiyorum\b", r"\bvazgeçtim\b",
    r"\bno\b(?! problem| worries)", r"\bnope\b", r"\bnot interested\b", r"\bno thanks\b",
    r"\bdon't book\b", r"\bdo not book\b", r"\bcancel\b", r"\bnein\b", r"\bkein interesse\b",
]

# Belirsiz / erteleme
AMBIGUOUS_PATTERNS = [
    r"\bolabilir\b", r"\bbelki\b", r"\bmuhtemelen\b", r"\bdüşüneyim\b", r"\bdüşünüp\b", r"\bbakarız\b",
    r"\bsonra\b", r"\bolur gibi\b", r"\bsoray[ıi]m\b", r"\bemin değilim\b",
    r"\bmaybe\b", r"\bprobably\b", r"\bperhaps\b", r"\bsounds good\b", r"\blet me think\b",
    r"\bi'?ll think\b", r"\bnot sure\b", r"\blater\b", r"\bcheck with\b", r"\bget back\b",
    r"\bvielleicht\b", r"\bmal sehen\b", r"\bspäter\b",
]

# Şart
CONDITIONAL_PATTERNS = [
    r"\bama\b", r"\beğer\b", r"\bşartıyla\b", r"\bkarşılanırsa\b", r"\b\w+(?:ırsa|irse|ursa|ürse|arsa|erse)\b",
    r"\bbut\b", r"\bif\b", r"\bprovided\b", r"\bas long as\b", r"\bonly if\b",
    r"\baber\b", r"\bwenn\b", r"\bfalls\b",
]

# Açık onay (fiil/niyet içeren güçlü ifadeler)
EXPLICIT_PATTERNS = [
    r"\bevet\b", r"\balıyorum\b", r"\balal[ıi]m\b", r"\bayır(?:ın|ın lütfen|abilirsiniz)?\b",
    r"\bonayl[ıi]yorum\b", r"\btamam\b", r"\bkabul\b", r"\bkesinleştir\b",
    r"\byes\b", r"\byep\b", r"\bbook it\b", r"\bbook (?:me|us|them)\b", r"\bgo ahead\b",
    r"\bi'?ll take\b", r"\bwe'?ll take\b", r"\bconfirm\b", r"\blet'?s do it\b", r"\breserve\b",
    r"\bja\b", r"\bbuchen\b", r"\bbitte reservieren\b", r"\beinverstanden\b",
]

_NUM_WORDS = {
    "bir": 1, "iki": 2, "üç": 3, "dört": 4, "beş": 5, "altı": 6, "yedi": 7, "sekiz": 8, "dokuz": 9, "on": 10,
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eins": 1, "zwei": 2, "drei": 3, "vier": 4, "fünf": 5,
}
_UNIT = r"(?:kişi|kişilik|bilet|tane|adet|people|persons?|tickets?|seats?|of us|personen|karten|tickets)"
_QTY_RE = re.compile(rf"\b(\d{{1,3}}|{'|'.join(_NUM_WORDS)})\s*{_UNIT}\b")


def extract_quantity(text: str) -> int | None:
    m = _QTY_RE.search(normalize(text))
    if not m:
        return None
    tok = m.group(1)
    return int(tok) if tok.isdigit() else _NUM_WORDS.get(tok)


@dataclass(frozen=True)
class YesResult:
    cls: YesClass
    quantity: int | None
    reason: str


def classify_rule(text: str, *, closing_asked: bool, quote: Quote | None) -> YesResult:
    t = normalize(text)
    qty = extract_quantity(text)

    if not t:
        return YesResult(YesClass.NONE, None, "boş mesaj")
    if _any(NO_PATTERNS, t):
        return YesResult(YesClass.NO, qty, "ret ifadesi")
    has_yes = _any(EXPLICIT_PATTERNS, t)
    if _any(CONDITIONAL_PATTERNS, t) and has_yes:
        return YesResult(YesClass.CONDITIONAL, qty, "şartlı onay")
    if _any(AMBIGUOUS_PATTERNS, t):
        return YesResult(YesClass.AMBIGUOUS, qty, "belirsiz/erteleme")
    if not has_yes:
        return YesResult(YesClass.NONE, qty, "onay ifadesi yok")
    if not closing_asked:
        return YesResult(YesClass.AMBIGUOUS, qty, "kapanış sorusu sorulmadan gelen evet")
    if quote is None:
        return YesResult(YesClass.MISMATCH, qty, "geçerli teklif yok")
    if qty is not None and qty != quote.total_quantity:
        return YesResult(YesClass.MISMATCH, qty, f"adet uyuşmuyor: söylenen {qty}, teklif {quote.total_quantity}")
    return YesResult(YesClass.EXPLICIT, qty, "açık onay")


def combine(rule: YesResult, llm: YesClass | None) -> YesClass:
    """Temkinli birleştirme: EXPLICIT için kural EXPLICIT olmalı ve LLM (varsa) da EXPLICIT demeli."""
    if rule.cls == YesClass.EXPLICIT:
        if llm is None or llm == YesClass.EXPLICIT:
            return YesClass.EXPLICIT
        return llm if llm != YesClass.NONE else YesClass.AMBIGUOUS
    # Kural EXPLICIT değilse LLM yükseltemez; sadece daha temkinli olabilir.
    if rule.cls == YesClass.NONE and llm in (YesClass.NO, YesClass.AMBIGUOUS):
        return llm
    return rule.cls
