"""
Stripe billing service.
Handles: checkout session creation, webhook event processing,
         subscription sync to UserDocument, customer portal.

Webhook events handled:
  checkout.session.completed   → upgrade user to Pro
  customer.subscription.deleted → downgrade to Free
  customer.subscription.updated → sync subscription state
  invoice.payment_failed        → notify user
"""
from __future__ import annotations

import structlog
import stripe
from stripe import SignatureVerificationError

from app.config import settings
from app.models.user import UserDocument

logger = structlog.get_logger(__name__)

stripe.api_key = settings.stripe_secret_key


class StripeBillingService:

    # ── Checkout session ──────────────────────────────────────────────────────

    async def create_checkout_session(
        self,
        user: UserDocument,
        success_url: str,
        cancel_url: str,
    ) -> str:
        """
        Create a Stripe Checkout session for the Pro subscription.
        Returns the session URL to redirect the user to.
        """
        customer_id = user.stripe_customer_id

        # Create Stripe customer if needed
        if not customer_id:
            customer = stripe.Customer.create(
                email=user.email,
                metadata={"clerk_id": user.clerk_id, "user_id": str(user.id)},
            )
            customer_id = customer.id
            user.stripe_customer_id = customer_id
            await user.save()

        session = stripe.checkout.Session.create(
            customer=customer_id,
            mode="subscription",
            payment_method_types=["card"],
            line_items=[{"price": settings.stripe_pro_price_id, "quantity": 1}],
            success_url=success_url + "?session_id={CHECKOUT_SESSION_ID}",
            cancel_url=cancel_url,
            metadata={"clerk_id": user.clerk_id},
            subscription_data={
                "metadata": {"clerk_id": user.clerk_id},
                "trial_period_days": 0,
            },
            allow_promotion_codes=True,
        )

        logger.info("checkout_session_created", user=user.clerk_id, session=session.id)
        return session.url or ""

    # ── Customer portal ───────────────────────────────────────────────────────

    async def create_portal_session(self, user: UserDocument) -> str:
        """
        Create a Stripe Customer Portal session so users can manage
        their own subscription (cancel, update payment method, etc.).
        Returns the portal URL.
        """
        if not user.stripe_customer_id:
            raise ValueError("User has no Stripe customer ID")

        session = stripe.billing_portal.Session.create(
            customer=user.stripe_customer_id,
            return_url=settings.stripe_portal_return_url,
        )
        return session.url

    # ── Webhook processing ────────────────────────────────────────────────────

    async def handle_webhook(self, payload: bytes, signature: str) -> dict:
        """
        Verify Stripe webhook signature and dispatch to the appropriate handler.
        Raises ValueError on invalid signature (caller returns 400).
        """
        try:
            event = stripe.Webhook.construct_event(
                payload, signature, settings.stripe_webhook_secret
            )
        except SignatureVerificationError as e:
            logger.warning("stripe_webhook_invalid_signature", error=str(e))
            raise ValueError("Invalid Stripe webhook signature") from e

        event_type = event["type"]
        event_data = event["data"]["object"]

        logger.info("stripe_webhook_received", event_type=event_type, event_id=event["id"])

        handlers = {
            "checkout.session.completed":   self._on_checkout_completed,
            "customer.subscription.deleted": self._on_subscription_deleted,
            "customer.subscription.updated": self._on_subscription_updated,
            "invoice.payment_failed":        self._on_payment_failed,
        }

        handler = handlers.get(event_type)
        if handler:
            await handler(event_data)
        else:
            logger.debug("stripe_webhook_unhandled", event_type=event_type)

        return {"received": True}

    async def _on_checkout_completed(self, session: dict) -> None:
        """User completed checkout — upgrade to Pro."""
        clerk_id = session.get("metadata", {}).get("clerk_id")
        customer_id = session.get("customer")
        subscription_id = session.get("subscription")

        if not clerk_id:
            logger.error("checkout_completed_no_clerk_id", session_id=session.get("id"))
            return

        user = await UserDocument.find_one(UserDocument.clerk_id == clerk_id)
        if not user:
            logger.error("checkout_completed_user_not_found", clerk_id=clerk_id)
            return

        # Fetch subscription to get end date
        sub = stripe.Subscription.retrieve(subscription_id) if subscription_id else None
        ends_at = None
        if sub:
            from datetime import datetime, timezone
            ends_at = datetime.fromtimestamp(sub["current_period_end"], tz=timezone.utc)

        await user.upgrade_to_pro(
            stripe_customer_id=customer_id,
            stripe_subscription_id=subscription_id,
            ends_at=ends_at,
        )
        logger.info("user_upgraded_to_pro", clerk_id=clerk_id)

    async def _on_subscription_deleted(self, subscription: dict) -> None:
        """Subscription cancelled — downgrade to Free."""
        sub_id = subscription.get("id")
        user = await UserDocument.find_one(UserDocument.stripe_subscription_id == sub_id)
        if not user:
            logger.warning("subscription_deleted_user_not_found", subscription_id=sub_id)
            return
        await user.downgrade_to_free()
        logger.info("user_downgraded_to_free", clerk_id=user.clerk_id)

    async def _on_subscription_updated(self, subscription: dict) -> None:
        """Subscription updated — sync end date."""
        sub_id = subscription.get("id")
        status = subscription.get("status")
        user = await UserDocument.find_one(UserDocument.stripe_subscription_id == sub_id)
        if not user:
            return

        if status in ("active", "trialing"):
            from datetime import datetime, timezone
            ends_at = datetime.fromtimestamp(
                subscription.get("current_period_end", 0), tz=timezone.utc
            )
            user.subscription_ends_at = ends_at
            await user.save()
            logger.info("subscription_updated", clerk_id=user.clerk_id, status=status)
        elif status in ("canceled", "unpaid", "past_due"):
            await user.downgrade_to_free()

    async def _on_payment_failed(self, invoice: dict) -> None:
        """Payment failed — log and eventually notify user (Phase 6 push notification)."""
        customer_id = invoice.get("customer")
        logger.warning("stripe_payment_failed", customer_id=customer_id)
        # TODO Phase 6: send push notification to mobile


# Module-level singleton
_service: StripeBillingService | None = None


def get_billing_service() -> StripeBillingService:
    global _service
    if _service is None:
        _service = StripeBillingService()
    return _service
