import random
from django.conf import settings
from django.core.cache import cache
from django.core.mail import send_mail
from django.contrib.auth.hashers import make_password


SIGNUP_CACHE_PREFIX = "customer_signup:"
SIGNUP_EXPIRE_SECONDS = 10 * 60  # 10 minutes


def generate_verification_code():
    return f"{random.randint(100000, 999999)}"


def get_signup_cache_key(email):
    return f"{SIGNUP_CACHE_PREFIX}{email.lower().strip()}"


def save_pending_signup(email, data, timeout=SIGNUP_EXPIRE_SECONDS):
    key = get_signup_cache_key(email)
    cache.set(key, data, timeout=timeout)


def get_pending_signup(email):
    key = get_signup_cache_key(email)
    return cache.get(key)


def delete_pending_signup(email):
    key = get_signup_cache_key(email)
    cache.delete(key)


def prepare_signup_data(validated_data, role="CUSTOMER"):
    password = validated_data.pop("password")
    return {
        **validated_data,
        "email": validated_data["email"].lower().strip(),
        "password": make_password(password),
        "role": role,
    }


def send_verification_email(email, code):
    subject = "Verify your email"
    message = f"Your verification code is: {code}\nThis code will expire in 10 minutes."
    from_email = settings.DEFAULT_FROM_EMAIL
    recipient_list = [email]

    send_mail(
        subject=subject,
        message=message,
        from_email=from_email,
        recipient_list=recipient_list,
        fail_silently=False,
    )
    
# ==============================
# 🔥 PASSWORD RESET UTILITIES
# ==============================

RESET_CACHE_PREFIX = "password_reset:"
RESET_EXPIRE_SECONDS = 10 * 60  # 10 minutes


def get_reset_cache_key(email):
    return f"{RESET_CACHE_PREFIX}{email.lower().strip()}"


def save_reset_data(email, data, timeout=RESET_EXPIRE_SECONDS):
    key = get_reset_cache_key(email)
    cache.set(key, data, timeout=timeout)


def get_reset_data(email):
    key = get_reset_cache_key(email)
    return cache.get(key)


def delete_reset_data(email):
    key = get_reset_cache_key(email)
    cache.delete(key)


def send_reset_email(email, code):
    subject = "Password Reset Code"
    message = f"Your password reset code is: {code}\nThis code will expire in 10 minutes."
    from_email = settings.DEFAULT_FROM_EMAIL

    send_mail(
        subject=subject,
        message=message,
        from_email=from_email,
        recipient_list=[email],
        fail_silently=False,
    )