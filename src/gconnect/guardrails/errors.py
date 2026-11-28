from __future__ import annotations


class GuardrailError(Exception):
    """Tüm kural ihlallerinin tabanı. Yakalanır, loglanır, aksiyon YAPILMAZ."""


class ConsentDenied(GuardrailError):
    pass


class OrderNotAllowed(GuardrailError):
    pass


class PriceMismatch(GuardrailError):
    pass


class ForbiddenClaim(GuardrailError):
    pass


class ForbiddenHost(GuardrailError):
    pass
