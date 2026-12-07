"""Platform-independent transcendental functions for the values a typed record DERIVES (schema 0.10, cross-platform
typed records).

Typed records store a few values computed in Python from the R numbers of the result: log10 of p-values, the log /
Fisher-z (atanh) scale of an effect interval. Up to schema 0.9 they came from the C library (`math.log10`,
`math.atanh`, `math.log`), whose last bit differs between platforms (Windows UCRT vs glibc): a genuine record written on
Windows was refused as "edited or stale" on Linux because the fresh derivation it is compared with exactly differed in
the 16th-17th digit. The comparison stays exact; what changes is that from schema 0.10 these values are computed with
Python's `decimal` module (libmpdec: integer arithmetic, identical on every platform) at 40 significant digits, then
rounded once to the nearest double. The result is a deterministic function of the stored input on every platform.

Records of schema 0.9 and older were written with the C library: they are re-derived with it (`libm()` context),
because that is how they were made. They verify exactly on the platform family that wrote them (Windows x64, the
supported runtime) and are refused elsewhere when the last bit differs (documented limitation; never tolerance-matched).
"""
from __future__ import annotations

import contextvars
import math
from contextlib import contextmanager
from decimal import Decimal, localcontext
from typing import Iterator

_LIBM: contextvars.ContextVar[bool] = contextvars.ContextVar("sx_typed_libm", default=False)
_PREC = 40


@contextmanager
def libm() -> Iterator[None]:
    """Derive with the C library (how records of schema 0.9 and older were made)."""
    token = _LIBM.set(True)
    try:
        yield
    finally:
        _LIBM.reset(token)


def using_libm() -> bool:
    return _LIBM.get()


def _dec(x: float) -> Decimal:
    if not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x):
        raise ValueError(f"math domain error ({x!r})")
    return Decimal(float(x))           # exact binary value of the double


def log10(x: float) -> float:
    if _LIBM.get():
        return math.log10(x)
    d = _dec(x)
    if d <= 0:
        raise ValueError("math domain error")
    with localcontext() as c:
        c.prec = _PREC
        return float(d.log10())


def log(x: float) -> float:
    if _LIBM.get():
        return math.log(x)
    d = _dec(x)
    if d <= 0:
        raise ValueError("math domain error")
    with localcontext() as c:
        c.prec = _PREC
        return float(d.ln())


def atanh(x: float) -> float:
    if _LIBM.get():
        return math.atanh(x)
    d = _dec(x)
    if not -1 < d < 1:
        raise ValueError("math domain error")
    if d == 0:
        return float(x)                # keeps the sign of zero, as math.atanh does
    with localcontext() as c:
        c.prec = _PREC + max(0, -d.adjusted())     # 1 + d keeps every digit of a tiny d
        return float(((1 + d) / (1 - d)).ln() / 2)


def square(x: float) -> float:
    """x squared: an exact IEEE product from 0.10 (`x ** 2` called the C library's pow() before)."""
    return x ** 2 if _LIBM.get() else x * x
