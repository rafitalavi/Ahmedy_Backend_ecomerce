from django.contrib import admin, messages
from django.utils.html import format_html
from django.urls import path
from django.shortcuts import redirect, get_object_or_404

from .models import User, MerchantProfile, MerchantBanner, DeliveryProfile


# ==============================
#  INLINE MODELS
# ==============================

class MerchantBannerInline(admin.TabularInline):
    model = MerchantBanner
    extra = 0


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
            "fields": ("email", "role", "approval_status", "is_active")
        }),
        ("Actions", {
            "fields": ("approval_actions",)
        }),
    )

    # Show the correct profile inline based on the user's role
    def get_inline_instances(self, request, obj=None):
        inline_instances = []
        if obj:
            if obj.role == User.RoleChoices.MERCHANT:
                inline_instances.append(MerchantProfileInline(self.model, self.admin_site))
            elif obj.role == User.RoleChoices.DELIVERY:
                inline_instances.append(DeliveryProfileInline(self.model, self.admin_site))
        return inline_instances

    # ==============================
    # 🔹 STATUS DISPLAY (CLEAN STYLE)
    # ==============================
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

    # ==============================
    #  APPROVE / REJECT BUTTONS
    # ==============================
    def approval_actions(self, obj):
        # Only show action buttons for accounts that require approval
        if obj.role not in [User.RoleChoices.MERCHANT, User.RoleChoices.DELIVERY]:
            return "-"

        if obj.approval_status == User.ApprovalStatus.APPROVED:
            return format_html('<span style="color:green;">✔ Approved</span>')

        return format_html(
            '''
            <a class="button" style="background:#28a745;color:white;padding:6px 12px;border-radius:4px;" href="approve/{}/">Approve</a>
            <a class="button" style="background:#dc3545;color:white;padding:6px 12px;border-radius:4px;margin-left:5px;" href="reject/{}/">Reject</a>
            ''',
            obj.id,
            obj.id,
        )

    approval_actions.short_description = "Actions"

    # ==============================
    #  CUSTOM URLS
    # ==============================
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path("approve/<uuid:user_id>/", self.admin_site.admin_view(self.approve_user)),
            path("reject/<uuid:user_id>/", self.admin_site.admin_view(self.reject_user)),
        ]
        return custom_urls + urls

    # ==============================
    # 🔹 ACTION METHODS
    # ==============================
    def approve_user(self, request, user_id):
        user = get_object_or_404(User, id=user_id)

        if user.role not in [User.RoleChoices.MERCHANT, User.RoleChoices.DELIVERY]:
            self.message_user(request, "Only Merchant and Delivery accounts can be approved", messages.ERROR)
            return redirect(request.META.get("HTTP_REFERER"))

        user.approval_status = User.ApprovalStatus.APPROVED
        user.save()

        self.message_user(request, f"{user.role.capitalize()} account approved successfully", messages.SUCCESS)
        return redirect(request.META.get("HTTP_REFERER"))

    def reject_user(self, request, user_id):
        user = get_object_or_404(User, id=user_id)

        if user.role not in [User.RoleChoices.MERCHANT, User.RoleChoices.DELIVERY]:
            self.message_user(request, "Only Merchant and Delivery accounts can be rejected", messages.ERROR)
            return redirect(request.META.get("HTTP_REFERER"))

        user.approval_status = User.ApprovalStatus.REJECTED
        user.save()

        self.message_user(request, f"{user.role.capitalize()} account rejected", messages.ERROR)
        return redirect(request.META.get("HTTP_REFERER"))


# ==============================
#  MERCHANT ADMIN
# ==============================

@admin.register(MerchantProfile)
class MerchantProfileAdmin(admin.ModelAdmin):

    list_display = (
        "shop_name",
        "merchant_type",
        "get_email",
        "get_status",
        "created_at",
    )

    list_filter = (
        "merchant_type",
        "user__approval_status",
    )

    search_fields = (
        "shop_name",
        "user__email",
    )

    inlines = [MerchantBannerInline]

    readonly_fields = ("get_email", "get_status")

    fieldsets = (
        ("Basic Info", {
            "fields": ("user", "get_email", "get_status", "merchant_type", "shop_name", "logo")
        }),
        ("Location", {
            "fields": ("country", "city", "postal_code", "road_street", "house_no", "floor_no", "area_locality", "district", "latitude", "longitude")
        }),
        ("Documents", {
            "fields": ("kbis_document", "id_document", "proof_of_address", "bank_details", "siret_number")
        }),
    )

    def get_email(self, obj):
        return obj.user.email

    def get_status(self, obj):
        return obj.user.approval_status

    get_email.short_description = "Email"
    get_status.short_description = "Status"


# ==============================
#  DELIVERY ADMIN
# ==============================

@admin.register(DeliveryProfile)
class DeliveryProfileAdmin(admin.ModelAdmin):

    list_display = (
        "get_name",
        "get_email",
        "city",
        "get_status",
        "created_at",
    )

    list_filter = (
        "user__approval_status",
        "gender",
        "city",
    )

    search_fields = (
        "user__email",
        "user__full_name",
        "city",
        "road_street",
    )

    readonly_fields = ("get_email", "get_status")

    fieldsets = (
        ("Basic Info", {
            "fields": ("user", "get_email", "get_status", "age", "gender", "about", "last_achieved_degree")
        }),
        ("Address", {
            "fields": ("road_street", "house_no", "floor_no", "area_locality", "city", "district", "postal_code")
        }),
        ("Documents", {
            "fields": (
                "selfie_photo", 
                "bike_registration", 
                "driving_license", 
                "id_document", 
                "proof_of_residence", 
                "bank_details", 
                "siret_number"
            )
        }),
    )

    def get_name(self, obj):
        return obj.user.full_name or "N/A"

    def get_email(self, obj):
        return obj.user.email

    def get_status(self, obj):
        return obj.user.approval_status

    get_name.short_description = "Name"
    get_email.short_description = "Email"
    get_status.short_description = "Status"