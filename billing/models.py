from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Bill(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('PARTIAL', 'Partially Paid'),
        ('PAID', 'Fully Paid'),
        ('CANCELLED', 'Cancelled'),
    ]

    bill_number = models.CharField(
        max_length=30,
        unique=True,
        help_text="Unique invoice or bill identifier (e.g. INV-0001)"
    )
    patient = models.ForeignKey(
        'patients.Patient',
        on_delete=models.PROTECT,
        related_name='bills',
        help_text="Patient billed"
    )
    appointment = models.OneToOneField(
        'appointments.Appointment',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='bill',
        help_text="Associated appointment session, if applicable"
    )
    consultation_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
        help_text="Doctor consultation charge"
    )
    medicine_charges = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
        help_text="Pharmacy dispensed medicines charge"
    )
    other_charges = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
        help_text="Lab tests, procedures, or room charges"
    )
    total_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
        help_text="Grand total sum of all charges"
    )
    payment_status = models.CharField(
        max_length=15,
        choices=STATUS_CHOICES,
        default='PENDING',
        help_text="Current settlement status of this bill"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Created Date"
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Last Updated Date"
    )

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['bill_number']),
            models.Index(fields=['payment_status']),
            models.Index(fields=['created_at']),
        ]

    def __str__(self):
        return f"Bill {self.bill_number} - {self.patient} - Total: ₹{self.total_amount} ({self.payment_status})"

    def calculate_total(self):
        """Calculate the sum of all itemized charges."""
        fee = self.consultation_fee or Decimal('0.00')
        meds = self.medicine_charges or Decimal('0.00')
        other = self.other_charges or Decimal('0.00')
        return fee + meds + other

    @property
    def total_paid(self):
        """Sum of all verified successful payments made towards this bill."""
        successful_payments = self.payments.filter(payment_status='SUCCESSFUL')
        paid_sum = sum((p.amount_paid for p in successful_payments), Decimal('0.00'))
        return paid_sum

    @property
    def balance_due(self):
        """Remaining balance unpaid on this bill."""
        balance = self.total_amount - self.total_paid
        return balance if balance > Decimal('0.00') else Decimal('0.00')

    def save(self, *args, **kwargs):
        # Auto-compute total_amount from the itemized charges
        self.total_amount = self.calculate_total()
        super().save(*args, **kwargs)

    def update_payment_status(self):
        """
        Recalculate and synchronize payment_status based on verified settled payments.
        """
        paid = self.total_paid
        total = self.total_amount
        if total > Decimal('0.00') and paid >= total:
            self.payment_status = 'PAID'
        elif paid > Decimal('0.00'):
            self.payment_status = 'PARTIAL'
        else:
            self.payment_status = 'PENDING'
        self.save(update_fields=['payment_status', 'updated_at'])


class Payment(models.Model):
    METHOD_CHOICES = [
        ('CASH', 'Cash'),
        ('CARD', 'Credit / Debit Card'),
        ('UPI', 'UPI / QR Code'),
        ('NET_BANKING', 'Net Banking'),
        ('INSURANCE', 'Health Insurance'),
        ('OTHER', 'Other'),
    ]

    STATUS_CHOICES = [
        ('SUCCESSFUL', 'Successful'),
        ('FAILED', 'Failed'),
        ('PENDING', 'Pending'),
    ]

    bill = models.ForeignKey(
        Bill,
        on_delete=models.CASCADE,
        related_name='payments',
        help_text="Bill to which this payment is applied"
    )
    amount_paid = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
        help_text="Amount paid in this transaction"
    )
    payment_method = models.CharField(
        max_length=20,
        choices=METHOD_CHOICES,
        default='CASH',
        help_text="Payment channel or instrument"
    )
    transaction_reference = models.CharField(
        max_length=100,
        blank=True,
        help_text="Receipt number, UPI ref, or gateway transaction ID"
    )
    payment_date = models.DateTimeField(
        default=timezone.now,
        help_text="Timestamp of transaction"
    )
    payment_status = models.CharField(
        max_length=15,
        choices=STATUS_CHOICES,
        default='SUCCESSFUL',
        help_text="Status of the payment transaction"
    )
    notes = models.TextField(
        blank=True,
        help_text="Optional remarks or receipt details"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Created Date"
    )

    class Meta:
        ordering = ['-payment_date']
        indexes = [
            models.Index(fields=['payment_status']),
            models.Index(fields=['payment_date']),
        ]

    def __str__(self):
        return f"Payment #{self.id} of ₹{self.amount_paid} for {self.bill.bill_number} via {self.payment_method} ({self.payment_status})"
