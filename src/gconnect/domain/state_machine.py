"""Lead aşama geçişleri. Saf fonksiyon: izinli değilse InvalidTransition fırlatır."""

from __future__ import annotations

from gconnect.domain.models import Stage

_ANYTIME = {Stage.LOST, Stage.DO_NOT_CONTACT}

ALLOWED: dict[Stage, set[Stage]] = {
    Stage.NEW: {Stage.DISCOVERY, Stage.QUOTED, Stage.FOLLOW_UP},
    Stage.DISCOVERY: {Stage.QUOTED, Stage.FOLLOW_UP, Stage.OBJECTION},
    Stage.QUOTED: {Stage.OBJECTION, Stage.FOLLOW_UP, Stage.CLOSING, Stage.QUOTED, Stage.ORDERED},
    Stage.OBJECTION: {Stage.QUOTED, Stage.FOLLOW_UP, Stage.CLOSING},
    Stage.FOLLOW_UP: {Stage.QUOTED, Stage.OBJECTION, Stage.CLOSING, Stage.FOLLOW_UP, Stage.ORDERED},
    Stage.CLOSING: {Stage.ORDERED, Stage.QUOTED, Stage.OBJECTION, Stage.FOLLOW_UP},
    Stage.ORDERED: {Stage.CLOSED_WON},
    Stage.CLOSED_WON: set(),
    Stage.LOST: {Stage.FOLLOW_UP},  # izin varsa 1 değer odaklı takip
    Stage.DO_NOT_CONTACT: set(),    # terminal
}

TERMINAL = {Stage.CLOSED_WON, Stage.DO_NOT_CONTACT}


class InvalidTransition(ValueError):
    pass


def can_transition(src: Stage, dst: Stage) -> bool:
    if src in TERMINAL:
        return False
    if src == Stage.ORDERED:
        return dst in ALLOWED[src]  # sipariş sonrası kayıp/opt-out geri dönüşü yok
    return dst in ALLOWED[src] or dst in _ANYTIME


def transition(src: Stage, dst: Stage) -> Stage:
    if not can_transition(src, dst):
        raise InvalidTransition(f"{src} -> {dst} izinli değil")
    return dst
