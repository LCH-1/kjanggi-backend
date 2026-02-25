from django.db import transaction

from core.handlers import serializers

# from user.utils import email_verify
from user.models import User, EmailVerification


class UserSerializer(serializers.ModelSerializer):
    # code = serializers.IntegerField(write_only=True)

    class Meta:
        model = User
        exclude = ("id", "is_active", "is_staff", "last_login")

        extra_kwargs = {
            "password": {
                "write_only": True,
            },
        }

    # def validate(self, attrs):
    #     if self.context["request"].method == "POST":
    #         email = attrs.get("email")
    #         code = attrs.pop("code", "")

    #         if not code:
    #             raise serializers.ValidationError({"error": "인증코드가 입력되지 않았습니다."})

    #         is_email_verify, message = email_verify(email, code)

    #         if not is_email_verify:
    #             raise serializers.ValidationError({"error": message})

    #     return super().validate(attrs)

    @transaction.atomic
    def create(self, validated_data):
        password = validated_data.pop("password")

        user = User(**validated_data)
        user.set_password(password)
        user.save()

        return user


class EmailVerificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmailVerification
        fields = ("email", "code")
        read_only_fields = ("expired_time", )

        extra_kwargs = {
            "code": {
                "required": False
            },
        }
