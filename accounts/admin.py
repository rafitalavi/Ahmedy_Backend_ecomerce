from django.contrib import admin, messages
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.urls import path
from django.shortcuts import redirect, get_object_or_404
from django.core.mail import EmailMultiAlternatives
from django.utils.html import strip_tags
from django.conf import settings

from .models import User, MerchantProfile, MerchantBanner, DeliveryProfile


# ==============================
#  INLINE MODELS
# ==============================

class MerchantBannerInline(admin.TabularInline):
    model = MerchantBanner
    extra = 0
    ordering = ("-id",)


class MerchantProfileInline(admin.StackedInline):
    model = MerchantProfile
    can_delete = False
    extra = 0
    show_change_link = True


class DeliveryProfileInline(admin.StackedInline):
    model = DeliveryProfile
    can_delete = False
    extra = 0
    show_change_link = True


# ==============================
#  USER ADMIN
# ==============================

@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    ordering = ("-created_at",)

    list_display = (
        "email",
        "role",
        "colored_status",
        "is_active",
        "created_at",
    )

    list_filter = (
        "role",
        "approval_status",   
        "is_active",
    )

    search_fields = ("email", "phone_number")
    readonly_fields = ("approval_actions",)

    fieldsets = (
        ("User Info", {
            "fields": ("email", "role", "approval_status", "is_active","phone_number", "full_name", "profile_picture", "country")
        }),
        ("Actions", {
            "fields": ("approval_actions",)
        }),
    )

    def get_inline_instances(self, request, obj=None):
        inline_instances = []
        if obj:
            if obj.role == User.RoleChoices.MERCHANT:
                inline_instances.append(MerchantProfileInline(self.model, self.admin_site))
            elif obj.role == User.RoleChoices.DELIVERY:
                inline_instances.append(DeliveryProfileInline(self.model, self.admin_site))
        return inline_instances

    def colored_status(self, obj):
        colors = {
            "PENDING": "#f0ad4e",
            "APPROVED": "#5cb85c",
            "REJECTED": "#d9534f",
        }
        return format_html(
            '<span style="font-weight:600; color:{};">{}</span>',
            colors.get(obj.approval_status, "#000"),
            obj.approval_status,
        )
    colored_status.short_description = "Status"

    def approval_actions(self, obj):
        if obj.role not in [User.RoleChoices.MERCHANT, User.RoleChoices.DELIVERY]:
            return "-"

        if obj.approval_status == User.ApprovalStatus.APPROVED:
            return mark_safe('<span style="color:green; font-weight:bold;">✔ Approved</span>')

        return format_html(
            '''
            <a class="button" style="background:#28a745;color:white;padding:6px 12px;border-radius:4px;text-decoration:none;" href="approve/{}/">Approve</a>
            <a class="button" style="background:#dc3545;color:white;padding:6px 12px;border-radius:4px;margin-left:5px;text-decoration:none;" href="reject/{}/">Reject</a>
            ''',
            obj.id,
            obj.id,
        )
    approval_actions.short_description = "Actions"

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path("approve/<uuid:user_id>/", self.admin_site.admin_view(self.approve_user)),
            path("reject/<uuid:user_id>/", self.admin_site.admin_view(self.reject_user)),
        ]
        return custom_urls + urls

    def approve_user(self, request, user_id):
        user = get_object_or_404(User, id=user_id)
        if user.approval_status != User.ApprovalStatus.APPROVED:
            user.approval_status = User.ApprovalStatus.APPROVED
            user.save()
            self.send_status_email(user, True)
            self.message_user(request, f"Account {user.email} approved & email sent.", messages.SUCCESS)
        return redirect(request.META.get("HTTP_REFERER", "/admin/"))

    def reject_user(self, request, user_id):
        user = get_object_or_404(User, id=user_id)
        if user.approval_status != User.ApprovalStatus.REJECTED:
            user.approval_status = User.ApprovalStatus.REJECTED
            user.save()
            self.send_status_email(user, False)
            self.message_user(request, f"Account {user.email} rejected & email sent.", messages.WARNING)
        return redirect(request.META.get("HTTP_REFERER", "/admin/"))

    def send_status_email(self, user, is_approved):
        role_name = "Merchant" if user.role == User.RoleChoices.MERCHANT else "Delivery Partner"
        recipient = user.full_name or "Partner"
        
        if is_approved:
            subject = f"Welcome! Your {role_name} account is approved"
            html_content = f"<h2>Hello {recipient},</h2><p>Your application as a <b>{role_name}</b> has been approved. You can now log in to your dashboard.</p>"
        else:
            subject = f"Update regarding your {role_name} application"
            html_content = f"<h2>Hello {recipient},</h2><p>We regret to inform you that your <b>{role_name}</b> application was not approved at this time.</p>"

        email = EmailMultiAlternatives(
            subject=subject,
            body=strip_tags(html_content),
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[user.email],
        )
        email.attach_alternative(html_content, "text/html")
        try:
            email.send(fail_silently=False)
        except:
            pass


# ==============================
#  MERCHANT ADMIN
# ==============================

@admin.register(MerchantProfile)
class MerchantProfileAdmin(admin.ModelAdmin):
    ordering = ("-created_at",)
    list_display = ("shop_name", "merchant_type", "get_email", "get_status", "created_at")
    list_filter = ("merchant_type", "user__approval_status")
    search_fields = ("shop_name", "user__email")
    inlines = [MerchantBannerInline]
    readonly_fields = ("get_email", "get_status")

    fieldsets = (
        ("Basic Info", {"fields": ("user", "get_email", "get_status", "merchant_type", "shop_name", "logo")}),
        ("Location", {"fields": ("country", "city", "postal_code", "road_street", "house_no", "floor_no", "area_locality", "district", "latitude", "longitude")}),
        ("Documents", {"fields": ("kbis_document", "id_document", "proof_of_address", "bank_details", "siret_number")}),
    )

    def get_email(self, obj): return obj.user.email
    def get_status(self, obj): return obj.user.approval_status
    get_email.short_description = "Email"
    get_status.short_description = "Status"


# ==============================
#  DELIVERY ADMIN
# ==============================

@admin.register(DeliveryProfile)
class DeliveryProfileAdmin(admin.ModelAdmin):
    ordering = ("-created_at",)
    list_display = ("get_name", "get_email", "city", "get_status", "created_at")
    list_filter = ("user__approval_status", "gender", "city")
    search_fields = ("user__email", "user__full_name", "city")
    readonly_fields = ("get_email", "get_status")

    fieldsets = (
        ("Basic Info", {"fields": ("user", "get_email", "get_status", "age", "gender", "about", "last_achieved_degree")}),
        ("Address", {"fields": ("road_street", "house_no", "floor_no", "area_locality", "city", "district", "postal_code")}),
        ("Documents", {"fields": ("selfie_photo", "bike_registration", "driving_license", "id_document", "proof_of_residence", "bank_details", "siret_number")}),
    )

    def get_name(self, obj): return obj.user.full_name or "N/A"
    def get_email(self, obj): return obj.user.email 
    def get_status(self, obj): return obj.user.approval_status