"""Testy dokumentów PDF i kontroli dostępu do nich."""

from apps.payments.models import Payment
from apps.reservations.models import Reservation
from apps.reservations.documents import FONT_NAME, FONT_BOLD, _ensure_fonts, pln
from reportlab.pdfbase import pdfmetrics

from .base import BaseAPITestCase
from .factories import make_client, make_reservation


class DocumentAccessTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.reservation = make_reservation(
            client=self.client_profile,
            status=Reservation.Status.POTWIERDZONA_OPLACONA,
            payment_status=Payment.Status.COMPLETED,
        )
        self.payment = self.reservation.payments.first()

    def test_owner_can_download_voucher(self):
        self.authenticate(self.client_user)
        response = self.client.get(
            f"/api/reservations/{self.reservation.code}/voucher/"
        )
        self.assertEqual(response.status_code, 200, response.content[:200])
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertGreater(len(response.content), 2000)

    def test_anonymous_can_download_with_payment_token(self):
        response = self.client.get(
            f"/api/reservations/{self.reservation.code}/voucher/",
            {"token": self.payment.session_token},
        )
        self.assertEqual(response.status_code, 200)

    def test_other_client_cannot_download_voucher(self):
        self.authenticate(make_client_user(self))
        response = self.client.get(
            f"/api/reservations/{self.reservation.code}/voucher/"
        )
        self.assertEqual(response.status_code, 403)

    def test_anonymous_without_token_forbidden(self):
        response = self.client.get(
            f"/api/reservations/{self.reservation.code}/voucher/"
        )
        self.assertEqual(response.status_code, 403)

    def test_voucher_for_unknown_code(self):
        response = self.client.get("/api/reservations/BK-0000-000000/voucher/")
        self.assertEqual(response.status_code, 404)

    def test_owner_can_download_invoice(self):
        self.authenticate(self.client_user)
        response = self.client.get(
            f"/api/payments/{self.payment.transaction_id}/invoice/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))

    def test_other_client_cannot_download_invoice(self):
        self.authenticate(make_client_user(self))
        response = self.client.get(
            f"/api/payments/{self.payment.transaction_id}/invoice/"
        )
        self.assertEqual(response.status_code, 403)

    def test_staff_can_download_any_voucher(self):
        self.authenticate(self.receptionist)
        response = self.client.get(
            f"/api/reservations/{self.reservation.code}/voucher/"
        )
        self.assertEqual(response.status_code, 200)

    def test_polish_glyphs_available_in_pdf_font(self):
        _ensure_fonts()
        width = pdfmetrics.stringWidth("ąćęłńóśźż ĄĆĘŁŃÓŚŹŻ", FONT_NAME, 12)
        self.assertGreater(width, 0)
        self.assertTrue(pdfmetrics.getFont(FONT_BOLD))

    def test_money_and_date_formatting(self):
        self.assertEqual(pln("1234.5"), "1\u00a0234,50 zł")
        self.assertEqual(pln(0), "0,00 zł")


def make_client_user(test_case):
    from tests.factories import make_user

    user = make_user("Klient", login="inny_klient_pdf", email="inny.pdf@test.pl")
    make_client(user)
    return user
