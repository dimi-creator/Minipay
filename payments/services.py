from django.db import transaction

from .models import Account, Payment


def _post_debit_hook(payment):
    """Point d'extension : permet de simuler une panne après le débit (scénario E)."""


def make_payment(account_id, amount, idempotency_key):
    """Retourne (payment, created). created=False signifie un rejeu idempotent."""
    with transaction.atomic():
        # Verrou de ligne : toutes les demandes d'un même compte passent l'une après l'autre
        account = Account.objects.select_for_update().get(pk=account_id)

        # Idempotence vérifiée SOUS verrou : un rejeu renvoie le résultat initial
        existing = Payment.objects.filter(account=account, idempotency_key=idempotency_key).first()
        if existing:
            return existing, False

        if amount > account.balance:
            payment = Payment.objects.create(
                account=account, idempotency_key=idempotency_key, amount=amount,
                status=Payment.Status.FAILED, failure_reason="INSUFFICIENT_FUNDS",
            )
            return payment, True

        payment = Payment.objects.create(
            account=account, idempotency_key=idempotency_key, amount=amount,
            status=Payment.Status.PENDING,
        )
        account.balance -= amount
        account.save(update_fields=["balance"])

        _post_debit_hook(payment)  # une exception ici annule TOUT (rollback)

        payment.status = Payment.Status.SUCCESS
        payment.save(update_fields=["status"])
        return payment, True