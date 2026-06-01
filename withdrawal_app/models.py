from django.db import models
from django.utils.timezone import now
from accounts.models import User


class WithdrawalRequest(models.Model):
    """
    Unified withdrawal request model for both merchants and delivery personnel.
    Admin approves/rejects requests from the Django admin panel.
    """

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'

    class RoleType(models.TextChoices):
        MERCHANT = 'MERCHANT', 'Merchant'
        DELIVERY = 'DELIVERY', 'Delivery Boy'

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='withdrawal_requests',
        help_text="The user requesting the withdrawal"
    )

    role = models.CharField(
        max_length=20,
        choices=RoleType.choices,
        help_text="Role of the user requesting withdrawal"
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        help_text="Amount to withdraw"
    )

    phone_number = models.CharField(
        max_length=15,
        help_text="Recipient phone number (e.g., M-Pesa)"
    )
    bank_name = models.CharField(
        max_length=50,
        help_text="Bank name for withdrawal",blank=True,null=True
    )
    account_holder_name = models.CharField(
        max_length=50,
        help_text="Account holder name for withdrawal",blank=True,null=True
    )
    account_number = models.CharField(
        max_length=15,
        help_text="Account number for withdrawal",blank=True,null=True
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        help_text="Current status of the withdrawal request"
    )

    admin_note = models.TextField(
        blank=True,
        help_text="Note from admin (reason for rejection, etc.)"
    )

    requested_at = models.DateTimeField(
        auto_now_add=True,
        help_text="When the withdrawal was requested"
    )

    reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When the admin reviewed the request"
    )

    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_withdrawals',
        help_text="Admin who reviewed this request"
    )

    def __str__(self):
        return f"Withdrawal #{self.pk}: {self.amount} by {self.user.email} ({self.role}) - {self.status}"

    class Meta:
        verbose_name = "Withdrawal Request"
        verbose_name_plural = "Withdrawal Requests"
        ordering = ['-requested_at']