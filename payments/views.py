from django.shortcuts import render

# Create your views here.
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Account, Payment
from .serializers import (AccountCreateSerializer, AccountSerializer,
                          PaymentRequestSerializer, PaymentSerializer)
from .services import make_payment


class AccountCreateView(APIView):
    def post(self, request):
        s = AccountCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        account = Account.objects.create(**s.validated_data)
        return Response(AccountSerializer(account).data, status=status.HTTP_201_CREATED)


class BalanceView(APIView):
    def get(self, request, account_id):
        account = get_object_or_404(Account, pk=account_id)
        return Response({"account_id": account.id, "balance": account.balance})


class PaymentCreateListView(APIView):
    def post(self, request, account_id):
        get_object_or_404(Account, pk=account_id)

        key = request.headers.get("Idempotency-Key", "").strip()
        if not key:
            return Response({"error": "Header Idempotency-Key requis"}, status=400)

        s = PaymentRequestSerializer(data=request.data)
        s.is_valid(raise_exception=True)

        try:
            payment, created = make_payment(account_id, s.validated_data["amount"], key)
        except Exception:
            # La transaction a été annulée : aucune donnée incohérente
            return Response({"error": "Erreur interne, aucun débit effectué"}, status=500)

        data = PaymentSerializer(payment).data
        if payment.status == Payment.Status.FAILED:
            return Response(data, status=422)
        return Response(data, status=201 if created else 200)

    def get(self, request, account_id):
        get_object_or_404(Account, pk=account_id)
        payments = Payment.objects.filter(account_id=account_id)
        return Response(PaymentSerializer(payments, many=True).data)


class PaymentDetailView(APIView):
    def get(self, request, reference):
        payment = get_object_or_404(Payment, reference=reference)
        return Response(PaymentSerializer(payment).data)