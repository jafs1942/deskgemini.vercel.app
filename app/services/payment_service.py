import os
from dotenv import load_dotenv
import stripe

load_dotenv()

STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY")

if not STRIPE_SECRET_KEY:
    raise RuntimeError("STRIPE_SECRET_KEY is missing from .env")

stripe.api_key = STRIPE_SECRET_KEY


def calculate_deposit(service_price, percentage=20):
    """Calculate the booking deposit."""
    return round(float(service_price) * percentage / 100, 2)


def create_deposit_payment_link(
    service,
    amount,
    customer_name,
    customer_email="",
    booking_id=None,
):
    """
    Create a Stripe Checkout session for a booking deposit.
    """

    try:
        amount = float(amount)

        if amount <= 0:
            return {
                "success": False,
                "message": "Deposit amount must be greater than zero.",
            }

        metadata = {
            "service": str(service),
            "customer_name": str(customer_name),
            "booking_id": str(booking_id or ""),
        }

        if customer_email:
            metadata["customer_email"] = str(customer_email)

        session = stripe.checkout.Session.create(
            mode="payment",

            line_items=[
                {
                    "price_data": {
                        "currency": "usd",
                        "product_data": {
                            "name": f"DeskGemini AI - {service} Deposit",
                            "description": (
                                f"Booking deposit for {service}"
                            ),
                        },
                        "unit_amount": int(round(amount * 100)),
                    },
                    "quantity": 1,
                }
            ],

            customer_email=(
                customer_email
                if customer_email
                else None
            ),

            metadata=metadata,

            success_url=(
                "https://example.com/payment-success"
                "?session_id={CHECKOUT_SESSION_ID}"
            ),

            cancel_url=(
                "https://example.com/payment-cancelled"
            ),
        )

        return {
            "success": True,
            "payment_status": "pending",
            "checkout_url": session.url,
            "session_id": session.id,
            "deposit_amount": amount,
            "currency": "USD",
            "service": service,
            "booking_id": booking_id,
        }

    except Exception as e:

        return {
            "success": False,
            "message": str(e),
        }