# Stripe Payment Disputes & Chargebacks

This document covers what happens when a customer disputes a charge
and how to respond within Stripe's 7-day response window.

---

## When a dispute is opened

Stripe sends a `charge.dispute.created` webhook event. You will also
receive an email at the address configured in your Stripe account.

**Timeline:**
- Day 0: Dispute opened — Stripe notifies you by email
- Day 7: Stripe deadline to submit evidence (some card networks allow up to 20 days)
- Day 21–75: Card network makes final decision
- Outcome: Won (charge reinstated) or Lost (customer keeps refund)

**Dispute fee:** Stripe charges $15 per dispute regardless of outcome.

---

## Responding to a dispute

### Step 1 — Gather evidence immediately

For a SaaS subscription product, the strongest evidence is:

| Evidence type | Where to get it |
|---|---|
| Customer email address | Clerk Dashboard → Users → search by email |
| Account creation date | Clerk Dashboard → user → "Created at" |
| Login history | Clerk Dashboard → user → Sessions |
| Notes created (with timestamps) | MongoDB Atlas → `reelmind.notes` → filter by `owner_id` |
| API usage logs | Railway → API service → Logs → filter by Clerk user ID |
| Email correspondence | Your support inbox |
| Subscription start date | Stripe Dashboard → customer → subscriptions |
| Product description screenshots | Screenshots of the note generated from their account |

### Step 2 — Submit evidence in Stripe Dashboard

1. Stripe Dashboard → **Disputes** → click the dispute
2. Click **Submit evidence**
3. Fill in:
   - **Customer name and email** — from Clerk
   - **Product description** — "ReelMind is an AI-powered video note-taking app. The customer's account shows X notes created between [dates], confirming active use of the service."
   - **Service date** — subscription start date
   - **Refund policy** — attach your Terms of Service URL
   - **Customer IP at signup** — from Clerk session data
   - **Activity logs** — paste relevant Railway log lines showing API usage
4. Submit before the deadline

### Step 3 — Add `charge.dispute.created` webhook handler

Add this to `apps/api/app/routers/billing.py`:

```python
# In the stripe_webhook handler, add:
"charge.dispute.created": self._on_dispute_created,

async def _on_dispute_created(self, dispute: dict) -> None:
    charge_id = dispute.get("charge")
    amount = dispute.get("amount", 0) / 100
    reason = dispute.get("reason", "unknown")
    logger.warning(
        "stripe_dispute_opened",
        charge_id=charge_id,
        amount_usd=amount,
        reason=reason,
    )
    # Alert via Sentry
    import sentry_sdk
    sentry_sdk.capture_message(
        f"Stripe dispute opened: ${amount:.2f} — reason: {reason}",
        level="warning",
    )
```

---

## Refund policy (recommended)

For a subscription product, a clear refund policy reduces disputes:

**Suggested policy:**
> "If you are not satisfied with ReelMind Pro within 7 days of your
> first payment, contact support@reelmind.app for a full refund.
> After 7 days, subscriptions are non-refundable but you may cancel
> at any time to prevent future charges."

Add this policy to:
- Your `/terms` page
- Stripe's Checkout session `terms_of_service_acceptance`
- The Stripe Customer Portal

---

## Preventing disputes proactively

| Action | Impact |
|---|---|
| Send a receipt email immediately after charge | High |
| Use `REELMIND PRO` as the statement descriptor in Stripe | High |
| Send a cancellation confirmation when user cancels | Medium |
| Add a 7-day satisfaction guarantee | Medium |
| Make cancellation easy (Customer Portal link in Settings) | Medium |

### Set statement descriptor

In Stripe Dashboard → Settings → Business settings → Public details:
- Statement descriptor: `REELMIND PRO`
- Shortened descriptor: `REELMIND`

This prevents the #1 cause of disputes: "I don't recognise this charge."

---

## Dispute FAQ

**Q: Should I always fight disputes?**
A: Fight if you have strong evidence of active usage. Concede if the
customer genuinely couldn't use the service (e.g., processing failures).
Winning rate for SaaS with good evidence: ~40–60%.

**Q: Does losing a dispute hurt my Stripe account?**
A: Yes. A dispute rate above 0.75% risks Stripe account suspension.
Monitor your dispute rate in Stripe Dashboard → Radar → Dispute rate.

**Q: What if a user claims they cancelled but were still charged?**
A: Check Stripe → Customer → Subscriptions for the cancellation date.
If `cancel_at_period_end` is set, the charge for the current period
is valid. Explain this to the customer; many will accept the explanation.

**Q: How do I issue a pre-emptive refund to avoid a dispute?**
A: Stripe Dashboard → Payments → find the charge → Refund.
Or via API: `stripe.Refund.create(charge=charge_id)`.
A refund closes the dispute window; it's often better than a dispute.
