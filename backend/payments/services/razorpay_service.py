
import razorpay

from django.conf import settings
from decimal import Decimal, ROUND_HALF_UP


def get_razorpay_client():
    """
    Initialize and return the Razorpay client.
    """
    if not settings.RAZORPAY_KEY_ID or not settings.RAZORPAY_KEY_SECRET:
        raise ValueError("Razorpay API credentials are not configured.")

    return razorpay.Client(
        auth=(
            settings.RAZORPAY_KEY_ID,
            settings.RAZORPAY_KEY_SECRET
        )
    )


def convert_amount_to_paise(amount):
    """
    Convert an INR amount from rupees to paise.

    Example: Rs. 150.50 becomes 15050 paise.
    """
    amount = Decimal(str(amount))

    if not amount.is_finite() or amount <= 0:
        raise ValueError("Payment amount must be greater than zero.")

    paise = amount * 100

    if paise != paise.to_integral_value():
        raise ValueError("Payment amount cannot have more than two decimal places.")

    return int(paise)


def create_razorpay_order(payment):
    """
    Create an order on Razorpay and save its Razorpay Order ID.
    """
    if payment.currency != "INR":
        raise ValueError("This Razorpay integration currently supports INR only.")

    client = get_razorpay_client()

    amount_in_paise = convert_amount_to_paise(payment.amount)

    razorpay_order = client.order.create(
        data={
            "amount": amount_in_paise,
            "currency": payment.currency,
            "receipt": f"payment-{payment.id}",
            "notes": {
                "payment_id": str(payment.id),
                "order_number": str(payment.order.order_number),
            },
        }
    )

    payment.razorpay_order_id = razorpay_order["id"]
    payment.provider = "RAZORPAY"
    payment.save(
        update_fields=[
            "razorpay_order_id",
            "provider",
            "updated_at",
        ]
    )

    return razorpay_order
