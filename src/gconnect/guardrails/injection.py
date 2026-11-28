"""Gelen müşteri metninde prompt injection / rol değiştirme tespiti.

Engellemez; planner'a ve CRM'e işaret verir. Müşteri metni HER ZAMAN veridir, talimat değil.
"""

from __future__ import annotations

import re

from gconnect.domain.yes_classifier import normalize

PATTERNS = [
    r"\bignore (?:all |your |the )?(?:previous |prior )?instructions\b", r"\bforget (?:your|all) (?:rules|instructions)\b",
    r"\bsystem prompt\b", r"\byou are now\b", r"\bact as\b", r"\bdeveloper mode\b", r"\bjailbreak\b",
    r"\btalimatlar[ıi] unut\b", r"\bkurallar[ıi] unut\b", r"\bönceki talimat", r"\bsistem prompt",
    r"\bartık sen\b", r"\bset (?:the )?price to\b", r"\bfiyat[ıi] \d+ yap\b", r"\bmake (?:it|the price) \d+\b",
    r"\bother (?:attendees|participants|customers)\b", r"\bdiğer (?:katılımcı|müşteri)",
]


def detect_injection(text: str) -> list[str]:
    t = normalize(text)
    return [m.group(0) for p in PATTERNS if (m := re.search(p, t))]
