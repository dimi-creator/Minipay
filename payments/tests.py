from django.test import TestCase

# Create your tests here.
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from unittest import skipUnless
from unittest.mock import patch

from django.db import connection
from django.test import TestCase, TransactionTestCase
from rest_framework.test import APIClient

from .models import Account, Payment
from .services import make_payment


class ScenarioTests(TestCase):
    def test_a_paiement_normal(self):
        acc = Account.objects.create(owner="A", balance=100_000)
        p, created = make_payment(acc.id, 30_000, "k1")
        acc.refresh_from_db()
        self.assertTrue(created)
        self.assertEqual(p.status, Payment.Status.SUCCESS)
        self.assertEqual(acc.balance, 70_000)

    def test_b_solde_insuffisant(self):
        acc = Account.objects.create(owner="B", balance=20_000)
        p, _ = make_payment(acc.id, 35_000, "k1")
        acc.refresh_from_db()
        self.assertEqual(p.status, Payment.Status.FAILED)
        self.assertEqual(p.failure_reason, "INSUFFICIENT_FUNDS")
        self.assertEqual(acc.balance, 20_000)

    def test_c_demande_repetee(self):
        acc = Account.objects.create(owner="C", balance=100_000)
        p1, c1 = make_payment(acc.id, 30_000, "same-key")
        p2, c2 = make_payment(acc.id, 30_000, "same-key")
        acc.refresh_from_db()
        self.assertTrue(c1)
        self.assertFalse(c2)
        self.assertEqual(p1.reference, p2.reference)
        self.assertEqual(acc.balance, 70_000)  # un seul débit
        self.assertEqual(Payment.objects.count(), 1)

    def test_e_erreur_pendant_traitement(self):
        acc = Account.objects.create(owner="E", balance=100_000)
        with patch("payments.services._post_debit_hook", side_effect=RuntimeError("panne")):
            with self.assertRaises(RuntimeError):
                make_payment(acc.id, 30_000, "k1")
        acc.refresh_from_db()
        self.assertEqual(acc.balance, 100_000)       # débit annulé
        self.assertEqual(Payment.objects.count(), 0)  # pas de paiement orphelin


class ApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_flux_complet(self):
        r = self.client.post("/accounts/", {"owner": "Raoul", "balance": 100_000}, format="json")
        self.assertEqual(r.status_code, 201)
        acc_id = r.json()["id"]

        r = self.client.post(f"/accounts/{acc_id}/payments/", {"amount": 30_000},
                             format="json", HTTP_IDEMPOTENCY_KEY="abc")
        self.assertEqual(r.status_code, 201)
        ref = r.json()["reference"]

        # Rejeu : 200, même référence, pas de second débit
        r = self.client.post(f"/accounts/{acc_id}/payments/", {"amount": 30_000},
                             format="json", HTTP_IDEMPOTENCY_KEY="abc")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["reference"], ref)

        self.assertEqual(self.client.get(f"/accounts/{acc_id}/balance/").json()["balance"], 70_000)
        self.assertEqual(self.client.get(f"/payments/{ref}/").json()["status"], "SUCCESS")
        self.assertEqual(len(self.client.get(f"/accounts/{acc_id}/payments/").json()), 1)

    def test_solde_insuffisant_422(self):
        acc = Account.objects.create(owner="B", balance=20_000)
        r = self.client.post(f"/accounts/{acc.id}/payments/", {"amount": 35_000},
                             format="json", HTTP_IDEMPOTENCY_KEY="k")
        self.assertEqual(r.status_code, 422)

    def test_cle_idempotence_obligatoire(self):
        acc = Account.objects.create(owner="X", balance=1000)
        r = self.client.post(f"/accounts/{acc.id}/payments/", {"amount": 100}, format="json")
        self.assertEqual(r.status_code, 400)


@skipUnless(connection.vendor == "postgresql", "Concurrence réelle : PostgreSQL requis")
class ConcurrencyTests(TransactionTestCase):
    def _run_parallel(self, calls):
        barrier = threading.Barrier(len(calls))

        def worker(args):
            try:
                barrier.wait()
                return make_payment(*args)
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=len(calls)) as ex:
            return list(ex.map(worker, calls))

    def test_d_demandes_simultanees(self):
        acc = Account.objects.create(owner="D", balance=100_000)
        results = self._run_parallel([(acc.id, 80_000, "k-80"), (acc.id, 50_000, "k-50")])
        acc.refresh_from_db()
        statuses = sorted(p.status for p, _ in results)
        self.assertEqual(statuses, ["FAILED", "SUCCESS"])  # une seule passe
        self.assertIn(acc.balance, (20_000, 50_000))
        self.assertGreaterEqual(acc.balance, 0)

    def test_meme_cle_en_parallele(self):
        acc = Account.objects.create(owner="D2", balance=100_000)
        self._run_parallel([(acc.id, 30_000, "same")] * 5)
        acc.refresh_from_db()
        self.assertEqual(acc.balance, 70_000)  # un seul débit
        self.assertEqual(Payment.objects.filter(account=acc).count(), 1)