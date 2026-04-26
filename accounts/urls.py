from django.urls import path
from .views import (
    CustomerSignupAPIView,
    VerifyCustomerSignupAPIView,
    ResendVerificationCodeAPIView,
    LoginAPIView,
    MerchantSignupAPIView,
    VerifyMerchantSignupAPIView,
    LogoutAPIView,
    DeliverySignupAPIView,
    VerifyDeliverySignupAPIView,
    ChangePasswordAPIView,
    MyProfileAPIView,
    EditProfileAPIView,
    RequestPasswordResetAPIView,
    VerifyResetCodeAPIView,
   ResetPasswordAPIView
    
)

urlpatterns = [
    path("customer/signup/", CustomerSignupAPIView.as_view(), name="customer-signup"),
    path("customer/verify-email/", VerifyCustomerSignupAPIView.as_view(), name="customer-verify-email"),
    path("customer/resend-code/", ResendVerificationCodeAPIView.as_view(), name="customer-resend-code"),
    path("merchant/signup/", MerchantSignupAPIView.as_view(), name="merchant-signup"),
    path("delivery/signup/", DeliverySignupAPIView.as_view(), name="delivery_signup"),
    path("delivery/verify/", VerifyDeliverySignupAPIView.as_view(), name="delivery_verify"),
    path("merchant/verify-email/", VerifyMerchantSignupAPIView.as_view(), name="merchant-verify-email"),
    path("login/", LoginAPIView.as_view(), name="login"),
    path("logout/", LogoutAPIView.as_view(), name="logout"),
    path("change-password/", ChangePasswordAPIView.as_view(), name="change-password"),
    path("profile/me/", MyProfileAPIView.as_view(), name="my_profile"),
    path("profile/edit/", EditProfileAPIView.as_view(), name="edit_profile"),
    path("password-reset/request/", RequestPasswordResetAPIView.as_view(), name="request-password-reset"),
    path("password-reset/verify/", VerifyResetCodeAPIView.as_view(), name="verify-reset-code"),
    path("password-reset/confirm/", ResetPasswordAPIView.as_view(), name="reset-password"),
]