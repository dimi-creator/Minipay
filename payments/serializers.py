from rest_framework import serializers

from .models import Account, Payment


class AccountCreateSerializer(serializers.Serializer):
    owner = serializers.CharField(max_length=100)
    balance = serializers.IntegerField(min_value=0, default=0)


class AccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = Account
        fields = ["id", "owner", "balance"]


class PaymentRequestSerializer(serializers.Serializer):
    amount = serializers.IntegerField(min_value=1)


class PaymentSerializer(serializers.ModelSerializer):
    account_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = Payment
        fields = ["reference", "account_id", "amount", "status", "failure_reason", "created_at"]