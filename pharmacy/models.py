from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Medicine(models.Model):
    name = models.CharField(
        max_length=200,
        help_text="Commercial or brand name of medicine"
    )
    category = models.CharField(
        max_length=100,
        help_text="Medicine category (e.g. Antibiotic, Analgesic, Antipyretic, Antihistamine)"
    )
    manufacturer = models.CharField(
        max_length=200,
        help_text="Pharmaceutical manufacturer or brand"
    )
    description = models.TextField(
        blank=True,
        help_text="Medicine details, active components, or usage directions"
    )
    batch_number = models.CharField(
        max_length=100,
        unique=True,
        help_text="Unique production batch identifier"
    )
    quantity = models.PositiveIntegerField(
        default=0,
        help_text="Units currently available in hospital pharmacy stock"
    )
    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
        help_text="Retail selling price per individual unit"
    )
    expiry_date = models.DateField(
        help_text="Expiration date of this batch"
    )
    minimum_stock_level = models.PositiveIntegerField(
        default=10,
        help_text="Threshold stock level that triggers a reorder / low-stock warning"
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
        ordering = ['name']
        indexes = [
            models.Index(fields=['name']),
            models.Index(fields=['batch_number']),
            models.Index(fields=['expiry_date']),
        ]

    def __str__(self):
        return f"{self.name} (Batch: {self.batch_number}) - Stock: {self.quantity}"

    @property
    def is_in_stock(self):
        """Check if any units are currently available."""
        return self.quantity > 0

    @property
    def is_low_stock(self):
        """Check if current stock is positive but at or below the warning threshold, and not expired."""
        return 0 < self.quantity <= self.minimum_stock_level and not self.is_expired

    @property
    def is_expired(self):
        """Check whether the batch has reached or passed its expiry date."""
        return self.expiry_date < timezone.now().date()

    @property
    def stock_status(self):
        """Standardized lifecycle status: EXPIRED, OUT_OF_STOCK, LOW_STOCK, or NORMAL."""
        if self.is_expired:
            return "EXPIRED"
        if self.quantity <= 0:
            return "OUT_OF_STOCK"
        if self.quantity <= self.minimum_stock_level:
            return "LOW_STOCK"
        return "NORMAL"
