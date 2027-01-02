"""Thin wrapper over the official Razorpay SDK. Amounts cross this boundary in paise."""
import hashlib
import hmac
import logging
from decimal import Decimal
from typing import Any

import razorpay

from ..config import config
from ..errors import ApiError
from ..security.core import same

log = logging.getLogger("shop.payments")


class GatewayError(Exception):
    """definite=True means Razorpay said no. False means we do not know what happened (timeout, 5xx)."""

    def __init__(self, message: str, definite: bool):
        super().__init__(message)
        self.definite = definite


def enabled() -> bool:
    return config.razorpay_mode not in ("disabled", "wrong")


def _client() -> razorpay.Client:
    if not enabled():
        raise ApiError(503, "payments_unavailable", "Online payment is not set up yet. Please choose another method.")
    options = {"base_url": config.razorpay_base_url} if config.razorpay_base_url else {}
    return razorpay.Client(auth=(config.razorpay_key_id, config.razorpay_key_secret), **options)


def _call(fn, *args, **kwargs) -> dict[str, Any]:
    try:
        return fn(*args, timeout=15, **kwargs)
    except razorpay.errors.BadRequestError as e:
        log.error("Razorpay refused %s: %s", fn.__name__, e)
        raise GatewayError(str(e), True) from e
    except Exception as e:  # network failures, timeouts and 5xx all leave the outcome unknown
        log.error("Razorpay did not answer %s: %s: %s", fn.__name__, type(e).__name__, str(e)[:200])
        raise GatewayError(f"{type(e).__name__}: {e}"[:280], False) from e


def paise(amount: Decimal) -> int:
    return int((amount * 100).to_integral_exact())


def create_order(amount: Decimal, receipt: str) -> dict:
    return _call(_client().order.create, {"amount": paise(amount), "currency": "INR", "receipt": receipt,
                                          "notes": {"order_number": receipt}})


def fetch_payment(payment_id: str) -> dict:
    return _call(_client().payment.fetch, payment_id)


def order_payments(order_id: str) -> list[dict]:
    return _call(_client().order.payments, order_id).get("items", [])


def capture(payment_id: str, amount_paise: int) -> dict:
    return _call(_client().payment.capture, payment_id, amount_paise, {"currency": "INR"})


def refund(payment_id: str, amount: Decimal, reference: str) -> dict:
    return _call(_client().payment.refund, payment_id,
                 {"amount": paise(amount), "speed": "normal", "receipt": reference, "notes": {"reference": reference}})


def payment_refunds(payment_id: str) -> list[dict]:
    return _call(_client().payment.fetch_multiple_refund, payment_id).get("items", [])


def checkout_signature_ok(order_id: str, payment_id: str, signature: str) -> bool:
    """HMAC-SHA256(order_id|payment_id, key secret). Uses our stored order id, never the browser's."""
    secret = (config.razorpay_key_secret or "").encode()
    expected = hmac.new(secret, f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()
    return bool(secret) and same(expected, signature)


def webhook_signature_ok(raw: bytes, signature: str) -> bool:
    """HMAC-SHA256 of the raw body with the webhook secret. The body must not be parsed first."""
    secret = (config.razorpay_webhook_secret or "").encode()
    return bool(secret) and same(hmac.new(secret, raw, hashlib.sha256).hexdigest(), signature)
