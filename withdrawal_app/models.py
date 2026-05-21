from django.db import models
from accounts.models import User


class MerchantWithdrawal(models.Model):
    PAYOUT_STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('paid', 'Paid'),
        ('failed', 'Failed'),
    )

    # Relationships
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='merchant_withdrawals',
        help_text="The user requesting the withdrawal"
    )

    # Withdrawal details
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Amount to withdraw (KES)"
    )

    phone_number = models.CharField(
        max_length=15,
        help_text="Recipient phone number (e.g., M-Pesa)"
    )

    # Status
    status = models.CharField(
        max_length=20,
        choices=PAYOUT_STATUS_CHOICES,
        default='pending',
        help_text="Current status of the withdrawal"
    )

    # Timestamps
    requested_at = models.DateTimeField(
        auto_now_add=True,
        help_text="When the withdrawal was requested"
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When the withdrawal was completed"
    )

    # Admin fields
    notes = models.TextField(
        blank=True,
        help_text="Admin notes or comments"
    )

    def __str__(self):
        return f"Withdrawal: {self.amount} KES by {self.user.username} - {self.status}"

    class Meta:
        verbose_name = "Withdrawal"
        verbose_name_plural = "Withdrawals"
        ordering = ['-requested_at']



class TotalPaidAmount(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='total_paid_amounts')
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Total Paid Amount: {self.amount} KES by {self.user.username}"  