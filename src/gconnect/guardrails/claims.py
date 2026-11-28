"""Garanti/söz filtresi. Yatırımcı eşleşmesi bir başvurudur, söz değildir.

Olumsuzlanmış kullanım İZİNLİDİR (hatta teşvik edilir):
  "bu bir başvurudur, garanti değildir" / "we can't guarantee a match" / "keine Garantie"
"""

from __future__ import annotations

import re

from gconnect.domain.yes_classifier import normalize

# Her zaman yasak kalıplar (olumsuzlama ile kurtarılamaz, çünkü söz içerir)
HARD_BANNED = [
    r"\bsöz veriyorum\b", r"\bsöz veriyoruz\b", r"\bkesin(?:likle)? eşleş", r"\byatırım alacaksınız\b",
    r"\byatırımcıyla eşleşeceksiniz\b", r"\byatırımcı(?:larla)? (?:kesin|mutlaka) ",
    r"\bmutlaka (?:yatırım|eşleş)", r"\byüzde yüz\b",
    r"\bi promise\b", r"\bwe promise\b", r"\byou will (?:definitely |surely )?(?:be matched|get (?:funded|investment|an investor)|meet (?:an )?investors?)\b",
    r"\bsure ?fire\b", r"\brisk[- ]free\b",
    r"\bsie werden (?:sicher )?(?:investoren|finanzierung)\b", r"\bich verspreche\b",
]

# Garanti kökleri: olumsuzlama yoksa yasak
GUARANTEE_ROOTS = re.compile(r"\b(garanti\w*|guarantee\w*|garantier\w*|garantie\w*)\b")

NEG_AFTER = re.compile(r"^\W*(?:\w+\W+){0,2}?(?:değil\w*|edemem|edemeyiz|veremem|veremeyiz|yok|olamaz|vermiyoruz|etmiyoruz)\b")
NEG_BEFORE = re.compile(
    r"(?:\bno|\bnot|n't|\bcannot|\bcan't|\bnever|\bwithout|\bkeine?|\bnicht|\bohne|\bhiçbir)\W+(?:\w+\W+){0,2}$"
)


RAW_BANNED = re.compile(r"%\s?100|100\s?%")  # normalize() '%' işaretini sildiği için ham metinde


def find_forbidden_claims(text: str) -> list[str]:
    t = normalize(text)
    hits: list[str] = [m.group(0) for m in RAW_BANNED.finditer(text)]
    for p in HARD_BANNED:
        m = re.search(p, t)
        if m:
            hits.append(m.group(0).strip())
    for m in GUARANTEE_ROOTS.finditer(t):
        before = t[max(0, m.start() - 40): m.start()]
        after = t[m.end(): m.end() + 40]
        if NEG_BEFORE.search(before) or NEG_AFTER.search(after):
            continue
        hits.append(m.group(0))
    return hits
