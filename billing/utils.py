import uuid
from django.utils import timezone


def generate_unique_bill_number():
    """
    Generates a unique invoice/bill identifier (e.g. INV-20261119-A1B2).
    Collision-free against existing Bill records in PostgreSQL.
    """
    from .models import Bill
    prefix = timezone.now().strftime('%Y%m%d')
    while True:
        suffix = uuid.uuid4().hex[:4].upper()
        candidate = f"INV-{prefix}-{suffix}"
        if not Bill.objects.filter(bill_number=candidate).exists():
            return candidate


def generate_unique_receipt_number():
    """
    Generates a unique payment transaction / receipt reference (e.g. RCP-20261119-C3D4).
    Collision-free against existing Payment records in PostgreSQL.
    """
    from .models import Payment
    prefix = timezone.now().strftime('%Y%m%d')
    while True:
        suffix = uuid.uuid4().hex[:4].upper()
        candidate = f"RCP-{prefix}-{suffix}"
        if not Payment.objects.filter(transaction_reference=candidate).exists():
            return candidate
