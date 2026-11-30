"""Trasy REST API systemu rezerwacji (prefiks /api/)."""

from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from apps.accounts.views import (
    LoginView,
    MeView,
    RegisterView,
    StaffDetailView,
    StaffListCreateView,
)
from apps.core.views import HealthView
from apps.documents.views import (
    PaymentInvoicePDFView,
    RegistrationCardPDFView,
    ReservationVoucherPDFView,
)
from apps.hotel.views import (
    RoomCategoryDetailView,
    RoomCategoryListCreateView,
    RoomDetailView,
    RoomListCreateView,
)
from apps.payments.views import (
    CreatePaymentSessionView,
    OnSitePaymentView,
    PaymentListView,
    PaymentWebhookView,
    SimulatePaymentView,
)
from apps.reception.views import (
    CheckInView,
    CheckOutView,
    DailyTrafficView,
    WalkInView,
)
from apps.reports.views import (
    CancellationsReportView,
    DailyTrafficReportView,
    MonthlyRevenueReportView,
    OccupancyRateReportView,
    RoomRankingReportView,
)
from apps.reservations.views import (
    MyReservationsView,
    ReservationCancelView,
    ReservationDetailView,
    ReservationListCreateView,
    ReservationStatusView,
)

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    # --- Uwierzytelnianie ----------------------------------------------------
    path("auth/token/", LoginView.as_view(), name="auth-token"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="auth-token-refresh"),
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    # --- Pokoje i kategorie --------------------------------------------------
    path("rooms/", RoomListCreateView.as_view(), name="rooms"),
    path("rooms/<int:pk>/", RoomDetailView.as_view(), name="room-detail"),
    path(
        "room-categories/",
        RoomCategoryListCreateView.as_view(),
        name="room-categories",
    ),
    path(
        "room-categories/<int:pk>/",
        RoomCategoryDetailView.as_view(),
        name="room-category-detail",
    ),
    # --- Rezerwacje ----------------------------------------------------------
    path("reservations/", ReservationListCreateView.as_view(), name="reservations"),
    path("reservations/my/", MyReservationsView.as_view(), name="reservations-my"),
    path(
        "reservations/<int:pk>/",
        ReservationDetailView.as_view(),
        name="reservation-detail",
    ),
    path(
        "reservations/<int:pk>/status/",
        ReservationStatusView.as_view(),
        name="reservation-status",
    ),
    path(
        "reservations/<int:pk>/cancel/",
        ReservationCancelView.as_view(),
        name="reservation-cancel",
    ),
    path(
        "reservations/<str:code>/voucher/",
        ReservationVoucherPDFView.as_view(),
        name="reservation-voucher",
    ),
    # --- Płatności -----------------------------------------------------------
    path("payments/webhook/", PaymentWebhookView.as_view(), name="payments-webhook"),
    path("payments/simulate/", SimulatePaymentView.as_view(), name="payments-simulate"),
    path(
        "payments/create-session/",
        CreatePaymentSessionView.as_view(),
        name="payments-create-session",
    ),
    path("payments/", PaymentListView.as_view(), name="payments"),
    path(
        "payments/<str:transaction_id>/invoice/",
        PaymentInvoicePDFView.as_view(),
        name="payment-invoice",
    ),
    # --- Recepcja ------------------------------------------------------------
    path(
        "reception/daily-traffic/",
        DailyTrafficView.as_view(),
        name="reception-daily-traffic",
    ),
    path("reception/walk-in/", WalkInView.as_view(), name="reception-walk-in"),
    path(
        "reception/reservations/<int:reservation_id>/check-in/",
        CheckInView.as_view(),
        name="reception-check-in",
    ),
    path(
        "reception/reservations/<int:reservation_id>/check-out/",
        CheckOutView.as_view(),
        name="reception-check-out",
    ),
    path(
        "reception/reservations/<int:reservation_id>/onsite-payment/",
        OnSitePaymentView.as_view(),
        name="reception-onsite-payment",
    ),
    path(
        "reception/reservations/<int:reservation_id>/meldunek/",
        RegistrationCardPDFView.as_view(),
        name="reception-registration-card",
    ),
    # --- Personel ------------------------------------------------------------
    path("staff/", StaffListCreateView.as_view(), name="staff"),
    path("staff/<int:pk>/", StaffDetailView.as_view(), name="staff-detail"),
    # --- Raporty -------------------------------------------------------------
    path(
        "reports/daily-traffic/",
        DailyTrafficReportView.as_view(),
        name="report-daily-traffic",
    ),
    path(
        "reports/monthly-revenue/",
        MonthlyRevenueReportView.as_view(),
        name="report-monthly-revenue",
    ),
    path(
        "reports/occupancy-rate/",
        OccupancyRateReportView.as_view(),
        name="report-occupancy-rate",
    ),
    path(
        "reports/room-ranking/",
        RoomRankingReportView.as_view(),
        name="report-room-ranking",
    ),
    path(
        "reports/cancellations/",
        CancellationsReportView.as_view(),
        name="report-cancellations",
    ),
]
