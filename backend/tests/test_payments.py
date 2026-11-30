"""Testy płatności: symulator, webhook HMAC, idempotencja i płatność na miejscu."""

import hashlib
import hmac
import json
from datetime import timedelta

from django.conf import settings
from django.test import override_settings
from django.utils import timezone

from apps.payments.models import Payment
from apps.reservations.models import Reservation

from .base import BaseAPITestCase
from .factories import make_reservation


def signed_webhook(payload: dict):
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    signature = "sha256=" + hmac.new(
        settings.PAYMENT_WEBHOOK_SECRET.encode("utf-8"), body, hashlib.sha256
    ).hexdigest()
    return body, signature


def webhook_payload(payment: Payment, status: str = "COMPLETED", **overrides):
    payload = {
        "transaction_id": payment.transaction_id,
        "reservation_code": payment.reservation.confirmation_number,
        "amount": str(payment.amount),
        "currency": payment.currency,
        "payment_method": payment.method,
        "status": status,
        "event_id": f"EVT-{payment.transaction_id}-{status}",
    }
    payload.update(overrides)
    return payload


class PaymentSimulatorTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.reservation = make_reservation(
            status=Reservation.Status.OCZEKUJE_NA_PLATNOSC,
            payment_status=Payment.Status.PENDING,
            check_in=timezone.localdate() + timedelta(days=5),
            check_out=timezone.localdate() + timedelta(days=7),
        )
        self.payment = self.reservation.payments.first()

    def test_anonymous_guest_can_simulate_with_session_token(self):
        response = self.client.post(
            "/api/payments/simulate/",
            {
                "transaction_id": self.payment.transaction_id,
                "status": "COMPLETED",
                "payment_method": "BLIK",
                "session_token": self.payment.session_token,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data["reservation_status"], "POTWIERDZONA_OPLACONA")
        self.assertEqual(data["payment_status"], "COMPLETED")
        self.assertEqual(data["reservation"]["status"], "POTWIERDZONA_OPLACONA")
        payment = Payment.objects.get(pk=self.payment.pk)
        self.assertEqual(payment.status, Payment.Status.COMPLETED)
        self.assertIsNotNone(payment.paid_at)

    def test_simulate_without_valid_token_forbidden(self):
        response = self.client.post(
            "/api/payments/simulate/",
            {
                "transaction_id": self.payment.transaction_id,
                "status": "COMPLETED",
                "session_token": "nieprawidlowy-token",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_owner_can_simulate_without_token(self):
        self.authenticate(self.client_user)
        self.reservation.client = self.client_profile
        self.reservation.save(update_fields=["client"])
        response = self.client.post(
            "/api/payments/simulate/",
            {"transaction_id": self.payment.transaction_id, "status": "COMPLETED"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)

    @override_settings(PAYMENT_SIMULATOR_ENABLED=False)
    def test_simulator_disabled(self):
        response = self.client.post(
            "/api/payments/simulate/",
            {
                "transaction_id": self.payment.transaction_id,
                "status": "COMPLETED",
                "session_token": self.payment.session_token,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_failed_simulation_rejects_reservation(self):
        response = self.client.post(
            "/api/payments/simulate/",
            {
                "transaction_id": self.payment.transaction_id,
                "status": "FAILED",
                "session_token": self.payment.session_token,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["reservation_status"], "ODRZUCONA")
        self.reservation.refresh_from_db()
        self.assertEqual(self.reservation.status, Reservation.Status.ODRZUCONA)


class WebhookTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.reservation = make_reservation(
            status=Reservation.Status.OCZEKUJE_NA_PLATNOSC,
            payment_status=Payment.Status.PENDING,
            check_in=timezone.localdate() + timedelta(days=12),
            check_out=timezone.localdate() + timedelta(days=14),
        )
        self.payment = self.reservation.payments.first()

    def post_webhook(self, payload, signature=None):
        body, expected_signature = signed_webhook(payload)
        return self.client.post(
            "/api/payments/webhook/",
            data=body,
            content_type="application/json",
            HTTP_X_PAYMENT_SIGNATURE=signature if signature is not None else expected_signature,
        )

    def test_valid_webhook_confirms_reservation(self):
        response = self.post_webhook(webhook_payload(self.payment))
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertTrue(data["processed"])
        self.assertEqual(data["reservation_status"], "POTWIERDZONA_OPLACONA")
        self.assertEqual(data["payment_status"], "COMPLETED")

    def test_invalid_signature_rejected(self):
        response = self.post_webhook(
            webhook_payload(self.payment), signature="sha256=00000000000000000000000000000000"
        )
        self.assertEqual(response.status_code, 401)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PENDING)

    def test_missing_signature_rejected(self):
        body, _ = signed_webhook(webhook_payload(self.payment))
        response = self.client.post(
            "/api/payments/webhook/", data=body, content_type="application/json"
        )
        self.assertEqual(response.status_code, 401)

    def test_wrong_amount_rejected(self):
        response = self.post_webhook(
            webhook_payload(self.payment, amount="1.00")
        )
        self.assertEqual(response.status_code, 400)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PENDING)

    def test_wrong_currency_rejected(self):
        response = self.post_webhook(
            webhook_payload(self.payment, currency="EUR")
        )
        self.assertEqual(response.status_code, 400)

    def test_unknown_transaction_rejected(self):
        response = self.post_webhook(
            webhook_payload(self.payment, transaction_id="PAY-NIE-ISTNIEJE")
        )
        self.assertEqual(response.status_code, 404)

    def test_duplicate_delivery_is_idempotent(self):
        first = self.post_webhook(webhook_payload(self.payment))
        self.assertEqual(first.status_code, 200)
        self.assertFalse(first.json()["already_processed"])
        second = self.post_webhook(webhook_payload(self.payment))
        self.assertEqual(second.status_code, 200)
        self.assertTrue(second.json()["already_processed"])
        self.assertEqual(
            Payment.objects.filter(
                reservation=self.reservation, status=Payment.Status.COMPLETED
            ).count(),
            1,
        )

    def test_failed_webhook_rejects_reservation(self):
        response = self.post_webhook(webhook_payload(self.payment, status="FAILED"))
        self.assertEqual(response.status_code, 200, response.content)
        self.reservation.refresh_from_db()
        self.assertEqual(self.reservation.status, Reservation.Status.ODRZUCONA)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.FAILED)

    def test_late_payment_does_not_reactivate_cancelled_reservation(self):
        self.reservation.status = Reservation.Status.ANULOWANA
        self.reservation.save(update_fields=["status"])
        response = self.post_webhook(webhook_payload(self.payment))
        self.assertEqual(response.status_code, 200, response.content)
        self.reservation.refresh_from_db()
        self.payment.refresh_from_db()
        self.assertEqual(self.reservation.status, Reservation.Status.ANULOWANA)
        self.assertEqual(self.payment.status, Payment.Status.REFUNDED)

    def test_late_payment_is_refunded_when_room_taken(self):
        self.reservation.status = Reservation.Status.ANULOWANA
        self.reservation.save(update_fields=["status"])
        make_reservation(
            room=self.reservation.room,
            check_in=self.reservation.check_in,
            check_out=self.reservation.check_out,
        )
        response = self.post_webhook(webhook_payload(self.payment))
        self.assertEqual(response.status_code, 200, response.content)
        self.reservation.refresh_from_db()
        self.payment.refresh_from_db()
        self.assertEqual(self.reservation.status, Reservation.Status.ANULOWANA)
        self.assertEqual(self.payment.status, Payment.Status.REFUNDED)

    def test_refund_event_marks_payment_refunded(self):
        self.payment.status = Payment.Status.COMPLETED
        self.payment.paid_at = timezone.now()
        self.payment.save()
        response = self.post_webhook(webhook_payload(self.payment, status="REFUNDED"))
        self.assertEqual(response.status_code, 200, response.content)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.REFUNDED)
        self.assertIsNotNone(self.payment.refunded_at)


class PaymentSessionTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.reservation = make_reservation(
            client=self.client_profile,
            status=Reservation.Status.OCZEKUJE_NA_PLATNOSC,
            payment_status=Payment.Status.PENDING,
        )

    def test_create_session_for_own_reservation(self):
        self.authenticate(self.client_user)
        response = self.client.post(
            "/api/payments/create-session/",
            {"reservation_id": self.reservation.id, "payment_method": "Karta płatnicza"},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertIn("payment_session", data)
        self.assertEqual(data["payment"]["status"], "PENDING")
        self.assertEqual(data["payment"]["metodaPlatnosci"], "Karta płatnicza")
        self.assertIn("/payment-gateway/", data["payment_session"]["redirect_url"])

    def test_create_session_for_paid_reservation_rejected(self):
        self.reservation.status = Reservation.Status.POTWIERDZONA_OPLACONA
        self.reservation.save(update_fields=["status"])
        payment = self.reservation.payments.first()
        payment.status = Payment.Status.COMPLETED
        payment.paid_at = timezone.now()
        payment.save(update_fields=["status", "paid_at"])
        self.authenticate(self.client_user)
        response = self.client.post(
            "/api/payments/create-session/",
            {"reservation_id": self.reservation.id},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_cannot_create_session_for_other_client(self):
        other = make_reservation(status=Reservation.Status.OCZEKUJE_NA_PLATNOSC)
        self.authenticate(self.client_user)
        response = self.client.post(
            "/api/payments/create-session/",
            {"reservation_id": other.id},
            format="json",
        )
        self.assertEqual(response.status_code, 403)


class OnSitePaymentTests(BaseAPITestCase):
    def test_reception_registers_on_site_payment(self):
        reservation = make_reservation(
            status=Reservation.Status.OCZEKUJE_NA_PLATNOSC,
            payment_status=Payment.Status.PENDING,
        )
        self.authenticate(self.receptionist)
        response = self.client.post(
            f"/api/reception/reservations/{reservation.id}/onsite-payment/",
            {"method": "Gotówka"},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual(data["status"], "POTWIERDZONA_OPLACONA")
        self.assertEqual(data["platnosc"]["status"], "COMPLETED")
        self.assertEqual(data["platnosc"]["metodaPlatnosci"], "Gotówka")

    def test_client_cannot_register_on_site_payment(self):
        reservation = make_reservation(
            client=self.client_profile,
            status=Reservation.Status.OCZEKUJE_NA_PLATNOSC,
            payment_status=Payment.Status.PENDING,
        )
        self.authenticate(self.client_user)
        response = self.client.post(
            f"/api/reception/reservations/{reservation.id}/onsite-payment/",
            {"method": "Gotówka"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_double_on_site_payment_rejected(self):
        reservation = make_reservation(
            status=Reservation.Status.POTWIERDZONA_OPLACONA,
            payment_status=Payment.Status.COMPLETED,
        )
        self.authenticate(self.receptionist)
        response = self.client.post(
            f"/api/reception/reservations/{reservation.id}/onsite-payment/",
            {"method": "Gotówka"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
