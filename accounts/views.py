from django.db import transaction
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth import authenticate
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.permissions import IsAuthenticated

from rest_framework.views import APIView
from rest_framework import status
from django.core.files.storage import default_storage
from rest_framework.parsers import MultiPartParser, FormParser
from .models import User , MerchantProfile, MerchantBanner ,DeliveryProfile
from .serializers import (
    CustomerSignupSerializer,
    VerifyEmailSerializer,
    ResendVerificationSerializer,
    LoginSerializer,
    MerchantSignupSerializer,
    RequestPasswordResetSerializer,
    VerifyResetCodeSerializer,
    ResetPasswordSerializer,
    DeliverySignupSerializer,
    DeliveryProfileEditSerializer,
    MerchantProfileEditSerializer,
    UserEditSerializer,
    ChangePasswordSerializer, 
    UserReadSerializer,
    MerchantProfileReadSerializer,
    DeliveryProfileReadSerializer,
    
    
)
from .utils import (
    generate_verification_code,
    save_pending_signup,
    get_pending_signup,
    delete_pending_signup,
    prepare_signup_data,
    send_verification_email,
    generate_verification_code,
    save_reset_data,
    get_reset_data,
    delete_reset_data,
    send_reset_email,
)


class CustomerSignupAPIView(APIView):
    """
    Customer signup:
    - validates input
    - sends verification code
    - DOES NOT create user yet
    """

    def post(self, request):
        serializer = CustomerSignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        validated_data = serializer.validated_data
        email = validated_data["email"]
        phone_number = validated_data.get("phone_number")

        if User.objects.filter(email=email).exists():
            return Response(
                {"detail": "An account with this email already exists."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if phone_number and User.objects.filter(phone_number=phone_number).exists():
            return Response(
                {"detail": "An account with this phone number already exists."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        code = generate_verification_code()
        pending_data = prepare_signup_data(validated_data, role=User.RoleChoices.CUSTOMER)
        pending_data["code"] = code

        save_pending_signup(email, pending_data)
        send_verification_email(email, code)

        return Response(
            {
                "detail": "Verification code sent to your email.",
                "email": email,
            },
            status=status.HTTP_200_OK,
        )


class VerifyCustomerSignupAPIView(APIView):
    """
    Verify code:
    - if code matches -> create user
    - if code invalid/expired -> no user is created
    """

    @transaction.atomic
    def post(self, request):
        serializer = VerifyEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        code = serializer.validated_data["code"]

        pending_signup = get_pending_signup(email)

        if not pending_signup:
            return Response(
                {"detail": "Verification code expired or signup session not found."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if pending_signup.get("code") != code:
            return Response(
                {"detail": "Invalid verification code."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if User.objects.filter(email=email).exists():
            delete_pending_signup(email)
            return Response(
                {"detail": "User already verified and created."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        phone_number = pending_signup.get("phone_number")
        if phone_number and User.objects.filter(phone_number=phone_number).exists():
            delete_pending_signup(email)
            return Response(
                {"detail": "Phone number already used by another account."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = User.objects.create(
        email=pending_signup["email"],
        password=pending_signup["password"],
        role=pending_signup["role"],
        full_name=pending_signup.get("full_name", ""),
        phone_number=pending_signup.get("phone_number"),
        country_id=pending_signup.get("country_id"),
        is_active=True,
        is_staff=False,
        approval_status=User.ApprovalStatus.APPROVED,  
)

        delete_pending_signup(email)

        return Response(
            {
                "detail": "Email verified successfully. Account created.",
                "user_id": str(user.id),
                "email": user.email,
                "role": user.role,
            },
            status=status.HTTP_201_CREATED,
        )


class ResendVerificationCodeAPIView(APIView):
    """
    Resend code:
    - only works if pending signup exists in cache
    - still does not create user
    """

    def post(self, request):
        serializer = ResendVerificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        pending_signup = get_pending_signup(email)

        if not pending_signup:
            return Response(
                {"detail": "Signup session expired or not found. Please sign up again."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if User.objects.filter(email=email).exists():
            delete_pending_signup(email)
            return Response(
                {"detail": "User already exists. Please login."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        new_code = generate_verification_code()
        pending_signup["code"] = new_code

        save_pending_signup(email, pending_signup)
        send_verification_email(email, new_code)

        return Response(
            {"detail": "Verification code resent successfully."},
            status=status.HTTP_200_OK,
        )


class MerchantSignupAPIView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        serializer = MerchantSignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data
        email = data["email"]

        if User.objects.filter(email=email).exists():
            return Response({"detail": "Email exists"}, status=400)

        code = generate_verification_code()

        pending_data = prepare_signup_data(data, role=User.RoleChoices.MERCHANT)
        pending_data["code"] = code

 
        file_fields = ["logo", "kbis_document", "id_document", "proof_of_address", "bank_details"]
        for field in file_fields:
            if field in request.FILES:
                file = request.FILES[field]
                path = default_storage.save(f"temp/{file.name}", file)
                pending_data[field] = path

        # banners
        banner_paths = []
        for file in request.FILES.getlist("banners"):
            path = default_storage.save(f"temp/{file.name}", file)
            banner_paths.append(path)

        pending_data["banners"] = banner_paths

        save_pending_signup(email, pending_data)
        send_verification_email(email, code)

        return Response({"detail": "OTP sent"})

from django.core.files import File
import os

class VerifyMerchantSignupAPIView(APIView):

    @transaction.atomic
    def post(self, request):
        email = request.data.get("email")
        code = request.data.get("code")

        pending = get_pending_signup(email)

        if not pending or pending["code"] != code:
            return Response({"detail": "Invalid code"}, status=400)

        # 🔹 Create User
        user = User.objects.create(
            email=pending["email"],
            password=pending["password"],
            role=User.RoleChoices.MERCHANT,
            full_name=pending.get("full_name"),
            phone_number=pending.get("phone_number"),
            country_id=pending.get("country_id"),
            is_active=True,
            approval_status=User.ApprovalStatus.PENDING
        )

        # 🔹 Create MerchantProfile
        merchant = MerchantProfile.objects.create(
            user=user,
            merchant_type=pending["merchant_type"],
            shop_name=pending["shop_name"],
            country_id=pending.get("country_id"),
            road_street=pending["road_street"],
            city=pending["city"],
            postal_code=pending["postal_code"],
            latitude=pending.get("latitude"),
            longitude=pending.get("longitude"),
            about=pending.get("about"),
        )

        # Attach FILES
        file_fields = ["logo", "kbis_document", "id_document", "proof_of_address", "bank_details"]

        for field in file_fields:
            path = pending.get(field)
            if path:
                with default_storage.open(path, "rb") as f:
                    getattr(merchant, field).save(os.path.basename(path), File(f), save=False)
                if default_storage.exists(path):
                    default_storage.delete(path)

        merchant.save()

        # 🔥 Attach banners
        for path in pending.get("banners", []):
            with default_storage.open(path, "rb") as f:
                banner = MerchantBanner(merchant=merchant)
                banner.banner_file.save(os.path.basename(path), File(f), save=True)
            if default_storage.exists(path):
                default_storage.delete(path)

        delete_pending_signup(email)

        return Response({"detail": "Merchant created. Waiting approval"})


class DeliverySignupAPIView(APIView):
    """
    Step 1: Delivery driver signup.
    Uploads documents to temp storage and sends OTP.
    """
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        serializer = DeliverySignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data
        email = data.get("email")
        phone_number = data.get("phone_number")

        # Check existing user
        if User.objects.filter(email=email).exists():
            return Response({"detail": "An account with this email already exists."}, status=status.HTTP_400_BAD_REQUEST)

        if phone_number and User.objects.filter(phone_number=phone_number).exists():
            return Response({"detail": "An account with this phone number already exists."}, status=status.HTTP_400_BAD_REQUEST)

        code = generate_verification_code()

        # Prepare base user data and merge with delivery profile data
        pending_data = prepare_signup_data(data, role=User.RoleChoices.DELIVERY)
        pending_data["code"] = code

        # List of file fields to handle
        file_fields = [
            "selfie_photo", "bike_registration", "driving_license",
            "id_document", "proof_of_residence", "bank_details"
        ]
        
        # Save files to temp storage
        for field in file_fields:
            if field in request.FILES:
                file = request.FILES[field]
                path = default_storage.save(f"temp/delivery/{file.name}", file)
                pending_data[field] = path

        save_pending_signup(email, pending_data)
        send_verification_email(email, code)

        return Response(
            {"detail": "Verification code sent to your email.", "email": email}, 
            status=status.HTTP_200_OK
        )


class VerifyDeliverySignupAPIView(APIView):
    """
    Step 2: Verify OTP and create Delivery user & profile.
    Moves files from temp to permanent storage.
    """
    @transaction.atomic
    def post(self, request):
        email = request.data.get("email")
        code = request.data.get("code")

        pending = get_pending_signup(email)

        if not pending or pending.get("code") != code:
            return Response({"detail": "Invalid or expired verification code"}, status=status.HTTP_400_BAD_REQUEST)

        # 🔹 Create User (Status set to PENDING because they need document verification)
        user = User.objects.create(
            email=pending["email"],
            password=pending["password"], # Assuming prepare_signup_data hashes this
            role=User.RoleChoices.DELIVERY,
            full_name=pending.get("full_name"),
            phone_number=pending.get("phone_number"),
            country_id=pending.get("country_id"),
            is_active=True,
            approval_status=User.ApprovalStatus.PENDING 
        )

        # 🔹 Create DeliveryProfile
        delivery_profile = DeliveryProfile.objects.create(
            user=user,
            about=pending.get("about"),
            age=pending.get("age"),
            gender=pending.get("gender"),
            last_achieved_degree=pending.get("last_achieved_degree"),
            road_street=pending.get("road_street"),
            house_no=pending.get("house_no"),
            floor_no=pending.get("floor_no"),
            area_locality=pending.get("area_locality"),
            city=pending.get("city"),
            district=pending.get("district"),
            postal_code=pending.get("postal_code"),
            siret_number=pending.get("siret_number"),
        )

        # 🔥 Attach FILES
        file_fields = [
            "selfie_photo", "bike_registration", "driving_license",
            "id_document", "proof_of_residence", "bank_details"
        ]

        for field in file_fields:
            path = pending.get(field)
            if path:
                with default_storage.open(path, "rb") as f:
                    getattr(delivery_profile, field).save(os.path.basename(path), File(f), save=False)
                
                # Cleanup temp file
                if default_storage.exists(path):
                    default_storage.delete(path)

        delivery_profile.save()
        delete_pending_signup(email)

        return Response({
            "detail": "Delivery account created successfully. Waiting for admin approval.",
            "user_id": str(user.id)
        }, status=status.HTTP_201_CREATED)


class LoginAPIView(APIView):

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        password = serializer.validated_data["password"]

        user = authenticate(request, email=email, password=password)

        if not user:
            return Response({"detail": "Invalid credentials"}, status=400)

        if not user.is_active:
            return Response({"detail": "Account inactive"}, status=403)

        if user.approval_status != User.ApprovalStatus.APPROVED:
            return Response({"detail": "Account not approved"}, status=403)


        refresh = RefreshToken.for_user(user)

        data = {
            "id": str(user.id),
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "profile_picture": request.build_absolute_uri(user.profile_picture.url) if user.profile_picture else None,
            "country": user.country.country if user.country else None,
        }

        if user.role == User.RoleChoices.MERCHANT and hasattr(user, "merchant_profile"):
            data["merchant_type"] = user.merchant_profile.merchant_type

        return Response({
            "refresh": str(refresh),
            "access": str(refresh.access_token),
            "user": data
        })

class RequestPasswordResetAPIView(APIView):
    
    def post(self, request):
        serializer = RequestPasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]

        user = User.objects.filter(email=email).first()
        if not user:
            return Response(
                {"detail": "User not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        code = generate_verification_code()

        save_reset_data(email, {"code": code})
        send_reset_email(email, code)

        return Response({
            "detail": "Password reset code sent"
        })


class RequestPasswordResetAPIView(APIView):
    """
    Step 1: User enters email. 
    If email exists, send a 6-digit OTP via email.
    """
    def post(self, request):
        serializer = RequestPasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        user = User.objects.filter(email=email).first()

        # Security Tip: Even if user doesn't exist, you might want to return 200 
        # to prevent email enumeration. But for internal apps, 404 is fine.
        if not user:
            return Response({"detail": "User with this email not found."}, status=status.HTTP_404_NOT_FOUND)

        code = generate_verification_code()
        
        # Save to cache/DB (using your utility)
        save_reset_data(email, {"code": code})
        send_reset_email(email, code)

        return Response({"detail": "Password reset code sent to your email."}, status=status.HTTP_200_OK)
  
class VerifyResetCodeAPIView(APIView):
    """
    Step 2: Verify the OTP sent to the user's email.
    """
    def post(self, request):
        serializer = VerifyResetCodeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        code = serializer.validated_data["code"]

        reset_data = get_reset_data(email)

        if not reset_data or reset_data.get("code") != code:
            return Response({"detail": "Invalid or expired reset code."}, status=status.HTTP_400_BAD_REQUEST)

        return Response({"detail": "Code verified. You may now reset your password."}, status=status.HTTP_200_OK)
class ResetPasswordAPIView(APIView):
    """
    Step 3: Provide the code again and the new password to finalize reset.
    """
    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        code = serializer.validated_data["code"]
        new_password = serializer.validated_data["new_password"]

        reset_data = get_reset_data(email)

        if not reset_data or reset_data.get("code") != code:
            return Response({"detail": "Invalid or expired code."}, status=status.HTTP_400_BAD_REQUEST)

        user = User.objects.filter(email=email).first()
        if not user:
            return Response({"detail": "User not found."}, status=status.HTTP_404_NOT_FOUND)

        # 🔹 Better approach: set_password handles hashing automatically
        user.set_password(new_password)
        user.save()

        # Clean up the OTP session
        delete_reset_data(email)

        return Response({"detail": "Password has been reset successfully."}, status=status.HTTP_200_OK)
from .serializers import ChangePasswordSerializer

class ChangePasswordAPIView(APIView):
    """
    An endpoint for changing password for authenticated users.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = request.user
        old_password = serializer.validated_data['old_password']
        new_password = serializer.validated_data['new_password']

        # Verify the old password
        if not user.check_password(old_password):
            return Response(
                {"old_password": ["Wrong password."]},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Set the new password and save
        user.set_password(new_password)
        user.save()

        return Response(
            {"detail": "Password updated successfully."},
            status=status.HTTP_200_OK
        )
        
   
class LogoutAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        token = RefreshToken(request.data["refresh"])
        token.blacklist()
        return Response({"detail": "Logged out"})

class MyProfileAPIView(APIView):
    """
    Retrieves the authenticated user's base information along with 
    their role-specific profile (if applicable).
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        # 1. Get base user data
        user_data = UserReadSerializer(user, context={'request': request}).data

        # 2. Get role-specific profile data
        profile_data = None

        if user.role == User.RoleChoices.MERCHANT and hasattr(user, 'merchant_profile'):
            profile_data = MerchantProfileReadSerializer(
                user.merchant_profile, 
                context={'request': request}
            ).data

        elif user.role == User.RoleChoices.DELIVERY and hasattr(user, 'delivery_profile'):
            profile_data = DeliveryProfileReadSerializer(
                user.delivery_profile, 
                context={'request': request}
            ).data

        # 3. Combine and return
        return Response({
            "user": user_data,
            "profile": profile_data
        })


class EditProfileAPIView(APIView):
    """
    Allows authenticated users to update their base info and role-specific profile.
    Accepts multipart/form-data for file uploads.
    """
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def patch(self, request):
        user = request.user

        # 1. Update Base User Info
        user_serializer = UserEditSerializer(user, data=request.data, partial=True)
        user_serializer.is_valid(raise_exception=True)
        user_serializer.save()

        # 2. Update Role-Specific Profile Info
        if user.role == User.RoleChoices.MERCHANT and hasattr(user, 'merchant_profile'):
            merchant_serializer = MerchantProfileEditSerializer(
                user.merchant_profile, 
                data=request.data, 
                partial=True
            )
            merchant_serializer.is_valid(raise_exception=True)
            merchant_serializer.save()

        elif user.role == User.RoleChoices.DELIVERY and hasattr(user, 'delivery_profile'):
            delivery_serializer = DeliveryProfileEditSerializer(
                user.delivery_profile, 
                data=request.data, 
                partial=True
            )
            delivery_serializer.is_valid(raise_exception=True)
            delivery_serializer.save()

        # If it's a CUSTOMER, only the base User update is needed.

        # 3. Retrieve updated data to return in response
        user_data = UserReadSerializer(user, context={'request': request}).data
        profile_data = None

        if user.role == User.RoleChoices.MERCHANT and hasattr(user, 'merchant_profile'):
            profile_data = MerchantProfileReadSerializer(
                user.merchant_profile, 
                context={'request': request}
            ).data

        elif user.role == User.RoleChoices.DELIVERY and hasattr(user, 'delivery_profile'):
            profile_data = DeliveryProfileReadSerializer(
                user.delivery_profile, 
                context={'request': request}
            ).data

        return Response(
            {
                "detail": "Profile updated successfully.",
                "user": user_data,
                "profile": profile_data
            },
            status=status.HTTP_200_OK
        )