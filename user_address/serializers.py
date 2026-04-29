from rest_framework import serializers
from .models import UserAddress



class UserAddressSerializer(serializers.ModelSerializer):

    class Meta:
        model = UserAddress
        fields = "__all__"
        read_only_fields = (
            "id",
            "user",
            "created_at",
            "updated_at",
        )


    def validate_latitude(self, value):
        if value is not None and (value < -90 or value > 90):
            raise serializers.ValidationError(
                "Latitude must be between -90 and 90."
            )
        return value


    def validate_longitude(self, value):
        if value is not None and (value < -180 or value > 180):
            raise serializers.ValidationError(
                "Longitude must be between -180 and 180."
            )
        return value


    def create(self, validated_data):
        user = self.context["request"].user

        # only one active address per user
        if validated_data.get(
            "is_active",
            True
        ):
            UserAddress.objects.filter(
                user=user,
                is_active=True
            ).update(
                is_active=False
            )

        return UserAddress.objects.create(
            user=user,
            **validated_data
        )


    def update(self, instance, validated_data):
        user = instance.user

        # if making this address active,
        # deactivate all others
        if validated_data.get(
            "is_active"
        ) is True:

            UserAddress.objects.filter(
                user=user,
                is_active=True
            ).exclude(
                id=instance.id
            ).update(
                is_active=False
            )

        return super().update(
            instance,
            validated_data
        )