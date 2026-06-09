import uuid
from django.db import models
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.utils.translation import gettext_lazy as _
from .managers import CustomUserManager
from countries.models import CountryCurrency


class User(AbstractBaseUser, PermissionsMixin):

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class RoleChoices(models.TextChoices):
        CUSTOMER = 'CUSTOMER', _('Customer')
        MERCHANT = 'MERCHANT', _('Merchant')
        DELIVERY = 'DELIVERY', _('Delivery Boy')
        ADMIN = 'ADMIN', _('Admin')

    class ApprovalStatus(models.TextChoices):
        PENDING = 'PENDING', _('Pending')
        APPROVED = 'APPROVED', _('Approved')
        REJECTED = 'REJECTED', _('Rejected')

    email = models.EmailField(unique=True, db_index=True)
    phone_number = models.CharField(max_length=20, unique=True, null=True, blank=True)
    full_name = models.CharField(max_length=255, null=True, blank=True)
    profile_picture = models.ImageField(upload_to='profiles/', null=True, blank=True)
    role = models.CharField(max_length=20, choices=RoleChoices.choices, db_index=True)

    approval_status = models.CharField(
        max_length=20,
        choices=ApprovalStatus.choices,
        default=ApprovalStatus.PENDING,
        db_index=True
    )
    country = models.ForeignKey(CountryCurrency, on_delete=models.SET_NULL, null=True, blank=True)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = CustomUserManager()
    

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['role']
    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.email} - {self.role}"
class MerchantProfile(models.Model):
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class MerchantType(models.TextChoices):
        ECOMMERCE = 'ECOMMERCE', _('E-Commerce')
        RESTAURANT = 'RESTAURANT', _('Restaurant')
        HOTEL = 'HOTEL', _('Hotel')
        BUS = 'BUS', _('Bus Provider')

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='merchant_profile'
    )

    merchant_type = models.CharField(max_length=20, choices=MerchantType.choices)

    shop_name = models.CharField(max_length=255, null=True, blank=True)
    about = models.TextField(null=True, blank=True)
    logo = models.ImageField(upload_to='merchants/logos/', null=True, blank=True)

    opening_time = models.TimeField(null=True, blank=True)
    closing_time = models.TimeField(null=True, blank=True)


    country = models.ForeignKey(
        CountryCurrency,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    road_street = models.CharField(max_length=255)
    house_no = models.CharField(max_length=50, null=True, blank=True)
    floor_no = models.CharField(max_length=50, null=True, blank=True)
    area_locality = models.CharField(max_length=255, null=True, blank=True)
    city = models.CharField(max_length=100)
    district = models.CharField(max_length=100, null=True, blank=True)
    postal_code = models.CharField(max_length=20)

    latitude = models.DecimalField(max_digits=18, decimal_places=15, null=True, blank=True)
    longitude = models.DecimalField(max_digits=18, decimal_places=15, null=True, blank=True)

    # documents
    kbis_document = models.FileField(upload_to='merchants/documents/kbis/', null=True, blank=True)
    id_document = models.FileField(upload_to='merchants/documents/id/', null=True, blank=True)
    proof_of_address = models.FileField(upload_to='merchants/documents/address/', null=True, blank=True)
    bank_details = models.FileField(upload_to='merchants/documents/bank/', null=True, blank=True)

    siret_number = models.CharField(max_length=100, null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.shop_name} ({self.merchant_type})"

class MerchantBanner(models.Model):  # 👈 FIX NAME

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    merchant = models.ForeignKey(
        MerchantProfile,
        on_delete=models.CASCADE,
        related_name='banners'
    )

    banner_file = models.FileField(upload_to='merchants/banners/', null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Banner for {self.merchant.shop_name}"
    
    
    
    
class DeliveryProfile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class GenderChoices(models.TextChoices):
        MALE = 'MALE', _('Male')
        FEMALE = 'FEMALE', _('Female')
        OTHER = 'OTHER', _('Other')

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='delivery_profile'
    )

    # --- Profile Set up (Screen 4) ---
    # Note: Name and Phone number are assumed to be handled by the base User model.
    about = models.TextField(null=True, blank=True)
    age = models.PositiveIntegerField(null=True, blank=True)
    gender = models.CharField(max_length=10, choices=GenderChoices.choices, null=True, blank=True)
    last_achieved_degree = models.CharField(max_length=255, null=True, blank=True)

    # --- Address Set up (Screens 5 & 6) ---
    road_street = models.CharField(max_length=255)
    house_no = models.CharField(max_length=50, null=True, blank=True)
    floor_no = models.CharField(max_length=50, null=True, blank=True)
    area_locality = models.CharField(max_length=255, null=True, blank=True)
    city = models.CharField(max_length=100)
    district = models.CharField(max_length=100, null=True, blank=True)
    postal_code = models.CharField(max_length=20)

    # --- Personal info / Required Documents (Screens 7 & 8) ---
    selfie_photo = models.ImageField(
        upload_to='delivery/documents/selfies/', 
        null=True, 
        blank=True,
        help_text=_("Selfie or photo of yourself")
    )
    bike_registration = models.FileField(
        upload_to='delivery/documents/bike_registration/', 
        null=True, 
        blank=True
    )
    driving_license = models.FileField(
        upload_to='delivery/documents/license/', 
        null=True, 
        blank=True
    )
    id_document = models.FileField(
        upload_to='delivery/documents/id/', 
        null=True, 
        blank=True,
        help_text=_("Identity document (CNI or passport)")
    )
    proof_of_residence = models.FileField(
        upload_to='delivery/documents/residence/', 
        null=True, 
        blank=True
    )
    bank_details = models.FileField(
        upload_to='delivery/documents/bank/', 
        null=True, 
        blank=True,
        help_text=_("Professional bank account (RIB) for receiving payments")
    )
    siret_number = models.CharField(
        max_length=100, 
        null=True, 
        blank=True,
        help_text=_("Mandatory for any declared activity")
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        # Fallback to email if full_name is not yet provided
        name = self.user.full_name if self.user.full_name else self.user.email
        return f"Delivery Profile: {name}"
    