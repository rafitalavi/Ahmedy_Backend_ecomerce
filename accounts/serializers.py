from rest_framework import serializers


from countries.models import CountryCurrency
from .models import MerchantProfile

class CustomerSignupSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=6)
    full_name = serializers.CharField(required=False, allow_blank=True, max_length=255)
    phone_number = serializers.CharField(required=False, allow_blank=True, max_length=20)

    country_id = serializers.IntegerField()   

    def validate_email(self, value):
        return value.lower().strip()

    def validate_phone_number(self, value):
        return value.strip() if value else value

    def validate_country_id(self, value):
        if not CountryCurrency.objects.filter(id=value).exists():
            raise serializers.ValidationError("Invalid country selected.")
        return value

class VerifyEmailSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.CharField(max_length=6, min_length=6)

    def validate_email(self, value):
        return value.lower().strip()


class ResendVerificationSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        return value.lower().strip()
    
# class MerchantSignupSerializer(serializers.Serializer):
    
#     # 🔹 Customer fields
#     email = serializers.EmailField()
#     password = serializers.CharField(write_only=True, min_length=6)
#     full_name = serializers.CharField(required=False, allow_blank=True)
#     phone_number = serializers.CharField(required=False, allow_blank=True)
#     country_id = serializers.IntegerField()

#     # 🔹 Merchant fields
#     merchant_type = serializers.ChoiceField(choices=MerchantProfile.MerchantType.choices)
#     shop_name = serializers.CharField()
#     road_street = serializers.CharField()
#     city = serializers.CharField()
#     postal_code = serializers.CharField()

#     # 🔹 Files
#     logo = serializers.ImageField(required=False)
#     banners = serializers.ListField(
#         child=serializers.FileField(),
#         required=False,
#         allow_empty=True
#     )

#     # 🔹 Documents
#     kbis_document = serializers.FileField(required=False)
#     id_document = serializers.FileField(required=False)
#     proof_of_address = serializers.FileField(required=False)
#     bank_details = serializers.FileField(required=False)

#     siret_number = serializers.CharField(required=False)
#     latitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False)
#     longitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False)
#     about = serializers.CharField(required=False)

#     # 🔹 Field validators
#     def validate_email(self, value):
#         return value.lower().strip()

#     def validate_phone_number(self, value):
#         return value.strip() if value else value

#     def validate_country_id(self, value):
#         if not CountryCurrency.objects.filter(id=value).exists():
#             raise serializers.ValidationError("Invalid country")
#         return value

#     # 🔥 Main validation
#     def validate(self, attrs):
#         merchant_type = attrs.get("merchant_type")

#         if merchant_type == MerchantProfile.MerchantType.ECOMMERCE:
#             required_docs = [
#                 "kbis_document",
#                 "id_document",
#                 "proof_of_address",
#                 "bank_details"
#             ]

#             missing = [
#                 field for field in required_docs
#                 if field not in self.initial_data or not self.initial_data.get(field)
#             ]

#             if missing:
#                 raise serializers.ValidationError({
#                     "documents": f"Missing: {', '.join(missing)}"
#                 })

#             # Optional stricter rule
#             if not attrs.get("siret_number"):
#                 raise serializers.ValidationError({
#                     "siret_number": "Required for ecommerce merchants"
#                 })

#         # Latitude/Longitude pair check
#         lat = attrs.get("latitude")
#         lng = attrs.get("longitude")

#         if lat and not lng:
#             raise serializers.ValidationError("Longitude required with latitude")

#         if lng and not lat:
#             raise serializers.ValidationError("Latitude required with longitude")

#         return attrs


class MerchantSignupSerializer(serializers.Serializer):
    
    # 🔹 Customer fields
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=6)
    full_name = serializers.CharField(required=False, allow_blank=True)
    phone_number = serializers.CharField(required=False, allow_blank=True)
    country_id = serializers.IntegerField()

    # 🔹 Merchant fields
    merchant_type = serializers.ChoiceField(choices=MerchantProfile.MerchantType.choices)
    shop_name = serializers.CharField()
    road_street = serializers.CharField()
    city = serializers.CharField()
    postal_code = serializers.CharField()

    # 🔹 Files
    logo = serializers.ImageField(required=False, allow_null=True)
    banners = serializers.ListField(
        child=serializers.FileField(),
        required=False,
        allow_empty=True
    )

    # 🔹 Documents (Now fully optional via required=False and allow_null=True)
    kbis_document = serializers.FileField(required=False, allow_null=True)
    id_document = serializers.FileField(required=False, allow_null=True)
    proof_of_address = serializers.FileField(required=False, allow_null=True)
    bank_details = serializers.FileField(required=False, allow_null=True)

    siret_number = serializers.CharField(required=False, allow_blank=True)
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)
    about = serializers.CharField(required=False, allow_blank=True)

    # 🔹 Field validators (Keep as is)
    def validate_email(self, value):
        return value.lower().strip()

    def validate_phone_number(self, value):
        return value.strip() if value else value

    def validate_country_id(self, value):
        if not CountryCurrency.objects.filter(id=value).exists():
            raise serializers.ValidationError("Invalid country")
        return value

    # 🔥 Main validation
    def validate(self, attrs):
        # ❌ REMOVED: The MerchantType.ECOMMERCE document check logic.
        # This makes documents optional across the board.

        # 🔹 Latitude/Longitude pair check
        lat = attrs.get("latitude")
        lng = attrs.get("longitude")

        if lat and not lng:
            raise serializers.ValidationError({"longitude": "Longitude required with latitude"})

        if lng and not lat:
            raise serializers.ValidationError({"latitude": "Latitude required with longitude"})

        return attrs

from .models import User, DeliveryProfile

from rest_framework import serializers
from .models import User, DeliveryProfile

class DeliverySignupSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)
    
    # File fields
    selfie_photo = serializers.ImageField(required=False)
    bike_registration = serializers.FileField(required=False)
    driving_license = serializers.FileField(required=False)
    id_document = serializers.FileField(required=False)
    proof_of_residence = serializers.FileField(required=False)
    bank_details = serializers.FileField(required=False)

    # Additional user fields not in DeliveryProfile
    email = serializers.EmailField()
    full_name = serializers.CharField(max_length=255, required=False)
    phone_number = serializers.CharField(max_length=20, required=False)
    country_id = serializers.IntegerField(required=False)

    def validate_email(self, value):
        return value.lower().strip()

    def validate_phone_number(self, value):
        return value.strip() if value else value

    def validate_country_id(self, value):
        if value is not None and not CountryCurrency.objects.filter(id=value).exists():
            raise serializers.ValidationError("Invalid country selected.")
        return value

    class Meta:
        model = DeliveryProfile
        fields = [
            # DeliveryProfile fields
            'about', 'age', 'gender', 'last_achieved_degree',
            'road_street', 'house_no', 'floor_no', 'area_locality',
            'city', 'district', 'postal_code', 'siret_number',
            
            # File fields
            'selfie_photo', 'bike_registration', 'driving_license',
            'id_document', 'proof_of_residence', 'bank_details',
            
            # Additional fields (MUST be included here)
            'password', 'email', 'full_name', 'phone_number', 'country_id'
        ]

class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    
class RequestPasswordResetSerializer(serializers.Serializer):
    email = serializers.EmailField()


class VerifyResetCodeSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.CharField(max_length=6)


class ResetPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.CharField(max_length=6)
    new_password = serializers.CharField(min_length=6)
    
    
class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True, write_only=True)
    new_password = serializers.CharField(required=True, write_only=True)
    confirm_new_password = serializers.CharField(required=True, write_only=True)

    def validate(self, data):
        if data['new_password'] != data['confirm_new_password']:
            raise serializers.ValidationError({
                "confirm_new_password": "New passwords do not match."
            })
        return data
    
    
    


class UserEditSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        # Exclude email, role, and status as they shouldn't be edited freely
        fields = ['full_name', 'phone_number', 'profile_picture', 'country']

class MerchantProfileEditSerializer(serializers.ModelSerializer):
    class Meta:
        model = MerchantProfile
        fields = [
            'shop_name', 'about', 'logo', 'opening_time', 'closing_time',
            'road_street', 'house_no', 'floor_no', 'area_locality',
            'city', 'district', 'postal_code'
        ]

class DeliveryProfileEditSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeliveryProfile
        fields = [
            'about', 'age', 'gender', 'last_achieved_degree',
            'road_street', 'house_no', 'floor_no', 'area_locality',
            'city', 'district', 'postal_code', 'selfie_photo'
        ]
        
# ==========================     ====

class UserReadSerializer(serializers.ModelSerializer):
    # Optional: If you want the country name alongside the ID
    country_name = serializers.CharField(source='country.country', read_only=True, default=None)

    class Meta:
        model = User
        fields = [
            'id', 'email', 'full_name', 'phone_number', 'profile_picture', 
            'role', 'approval_status', 'country', 'country_name', 'created_at'
        ]

class MerchantProfileReadSerializer(serializers.ModelSerializer):
    class Meta:
        model = MerchantProfile
        exclude = ['user']

class DeliveryProfileReadSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeliveryProfile
        exclude = ['user']