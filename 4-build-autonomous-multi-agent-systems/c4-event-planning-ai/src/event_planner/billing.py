"""Credit packs and Stripe Checkout.

A credit pays for one blueprint (create or adjust). Credits are granted only
by the signed Stripe webhook, never by the browser redirect.
"""

from __future__ import annotations

from dataclasses import dataclass

import stripe

from .config import Settings


@dataclass(frozen=True)
class CreditPack:
    key: str
    name: str
    credits: int
    price_cents: int


# Prices are placeholders in rupees. Change them here or move them to Stripe Price IDs.
PACKS: dict[str, CreditPack] = {
    "starter": CreditPack(key="starter", name="Starter", credits=5, price_cents=99900),
    "pro": CreditPack(key="pro", name="Pro", credits=25, price_cents=299900),
}


class BillingNotConfigured(RuntimeError):
    pass


def create_checkout_url(settings: Settings, *, user_id: int, email: str, pack: CreditPack) -> str:
    if not settings.stripe_secret_key:
        raise BillingNotConfigured("STRIPE_SECRET_KEY is not set")
    session = stripe.checkout.Session.create(
        api_key=settings.stripe_secret_key,
        mode="payment",
        customer_email=email,
        client_reference_id=str(user_id),
        line_items=[
            {
                "quantity": 1,
                "price_data": {
                    "currency": "inr",
                    "unit_amount": pack.price_cents,
                    "product_data": {"name": f"Event planner: {pack.name} ({pack.credits} credits)"},
                },
            }
        ],
        metadata={"user_id": str(user_id), "credits": str(pack.credits), "pack": pack.key},
        success_url=f"{settings.frontend_url}/billing/success?session_id={{CHECKOUT_SESSION_ID}}",
        cancel_url=f"{settings.frontend_url}/pricing",
    )
    return session.url


def verify_webhook(settings: Settings, payload: bytes, signature: str | None):
    """Returns the verified Stripe event, or raises if the signature is missing or wrong."""
    if not settings.stripe_webhook_secret:
        raise BillingNotConfigured("STRIPE_WEBHOOK_SECRET is not set")
    return stripe.Webhook.construct_event(payload, signature or "", settings.stripe_webhook_secret)
