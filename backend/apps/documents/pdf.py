"""Generowanie dokumentów PDF (voucher, potwierdzenie płatności, karta meldunkowa).

Wykorzystywany jest ReportLab oraz dołączone fonty DejaVu, które obsługują
polskie znaki diakrytyczne (ą, ć, ę, ł, ń, ó, ś, ź, ż).
"""

from __future__ import annotations

import io
import threading
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

FONT_DIR = Path(__file__).resolve().parent / "fonts"
FONT_NAME = "DejaVuSans"
FONT_BOLD = "DejaVuSans-Bold"

_font_lock = threading.Lock()
_fonts_ready = False


def _ensure_fonts() -> None:
    """Rejestruje fonty DejaVu (jednorazowo, bezpiecznie dla wątków)."""
    global _fonts_ready
    if _fonts_ready:
        return
    with _font_lock:
        if _fonts_ready:
            return
        regular = FONT_DIR / "DejaVuSans.ttf"
        bold = FONT_DIR / "DejaVuSans-Bold.ttf"
        if not regular.exists():  # pragma: no cover - zabezpieczenie wdrożenia
            raise RuntimeError(
                "Brak pliku DejaVuSans.ttf wymaganego do generowania PDF z polskimi znakami."
            )
        pdfmetrics.registerFont(TTFont(FONT_NAME, str(regular)))
        if bold.exists():
            pdfmetrics.registerFont(TTFont(FONT_BOLD, str(bold)))
        else:  # pragma: no cover
            pdfmetrics.registerFont(TTFont(FONT_BOLD, str(regular)))
        # Mapowanie rodziny fontów jest wymagane przez ReportLab przy tagach
        # <b> oraz stylach używających pogrubionej odmiany.
        pdfmetrics.registerFontFamily(
            FONT_NAME,
            normal=FONT_NAME,
            bold=FONT_BOLD,
            italic=FONT_NAME,
            boldItalic=FONT_BOLD,
        )
        pdfmetrics.registerFontFamily(
            FONT_BOLD,
            normal=FONT_BOLD,
            bold=FONT_BOLD,
            italic=FONT_BOLD,
            boldItalic=FONT_BOLD,
        )
        _fonts_ready = True


def escape(value) -> str:
    """Bezpiecznie escapuje tekst dla ReportLab Paragraph."""
    text = "" if value is None else str(value)
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def pln(value) -> str:
    """Formatuje kwotę w polskiej notacji (spacja tysięcy, przecinek dziesiętny)."""
    if value is None:
        return "0,00 zł"
    amount = Decimal(str(value)).quantize(Decimal("0.01"))
    formatted = f"{amount:,.2f}".replace(",", "\u00a0").replace(".", ",")
    return f"{formatted} zł"


def human_date(value) -> str:
    if not value:
        return "—"
    return value.strftime("%d.%m.%Y")


def human_datetime(value) -> str:
    if not value:
        return "—"
    local = timezone.localtime(value) if timezone.is_aware(value) else value
    return local.strftime("%d.%m.%Y %H:%M")


def _styles() -> dict:
    # Fonty muszą być zarejestrowane przed utworzeniem jakiegokolwiek Paragraph.
    _ensure_fonts()
    base = getSampleStyleSheet()
    return {
        "hotel": ParagraphStyle(
            "HotelName", parent=base["Title"], fontName=FONT_BOLD,
            fontSize=18, leading=22, textColor=colors.HexColor("#0b3d66"),
            alignment=TA_LEFT, spaceAfter=2,
        ),
        "meta": ParagraphStyle(
            "Meta", parent=base["Normal"], fontName=FONT_NAME,
            fontSize=8.5, leading=12, textColor=colors.HexColor("#475569"),
        ),
        "title": ParagraphStyle(
            "DocTitle", parent=base["Heading1"], fontName=FONT_BOLD,
            fontSize=14, leading=18, textColor=colors.HexColor("#0f172a"),
            alignment=TA_LEFT, spaceBefore=6, spaceAfter=6,
        ),
        "h2": ParagraphStyle(
            "SectionTitle", parent=base["Heading2"], fontName=FONT_BOLD,
            fontSize=10.5, leading=14, textColor=colors.HexColor("#0b3d66"),
            spaceBefore=10, spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "Body", parent=base["Normal"], fontName=FONT_NAME,
            fontSize=9, leading=13, textColor=colors.HexColor("#111827"),
        ),
        "small": ParagraphStyle(
            "Small", parent=base["Normal"], fontName=FONT_NAME,
            fontSize=7.5, leading=10.5, textColor=colors.HexColor("#475569"),
        ),
        "right": ParagraphStyle(
            "Right", parent=base["Normal"], fontName=FONT_NAME,
            fontSize=9, leading=13, alignment=TA_RIGHT,
        ),
        "badge": ParagraphStyle(
            "Badge", parent=base["Normal"], fontName=FONT_BOLD,
            fontSize=10, leading=13, alignment=TA_CENTER,
            textColor=colors.HexColor("#0b3d66"),
        ),
        "center": ParagraphStyle(
            "Center", parent=base["Normal"], fontName=FONT_NAME,
            fontSize=9, leading=13, alignment=TA_CENTER,
        ),
    }


def _footer(canvas, doc):
    """Stopka każdej strony dokumentu."""
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor("#cbd5e1"))
    canvas.setLineWidth(0.5)
    canvas.line(18 * mm, 16 * mm, A4[0] - 18 * mm, 16 * mm)
    canvas.setFont(FONT_NAME, 7)
    canvas.setFillColor(colors.HexColor("#64748b"))
    canvas.drawString(
        18 * mm,
        11 * mm,
        f"{settings.HOTEL_INFO['nazwa']} • {settings.HOTEL_INFO['adres']} • "
        f"tel. {settings.HOTEL_INFO['telefon']}",
    )
    canvas.drawRightString(
        A4[0] - 18 * mm,
        11 * mm,
        f"Strona {canvas.getPageNumber()} • wygenerowano {datetime.now():%d.%m.%Y %H:%M}",
    )
    canvas.restoreState()


def _build(story: list, *, title: str) -> bytes:
    """Składa dokument A4 i zwraca jego zawartość jako bajty PDF."""
    _ensure_fonts()
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=22 * mm,
        title=title,
        author=settings.HOTEL_INFO["nazwa"],
        subject=title,
    )
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buffer.getvalue()


def _hotel_header(styles: dict) -> list:
    info = settings.HOTEL_INFO
    return [
        Paragraph(escape(info["nazwa"]), styles["hotel"]),
        Paragraph(
            f"{escape(info['podtytul'])}<br/>{escape(info['adres'])}<br/>"
            f"Tel. {escape(info['telefon'])} • e-mail: {escape(info['email'])}"
            + (f" • NIP: {escape(info['nip'])}" if info.get("nip") else ""),
            styles["meta"],
        ),
        Spacer(1, 4 * mm),
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0b3d66")),
        Spacer(1, 4 * mm),
    ]


def _kv_table(rows: list[tuple[str, str]], styles: dict) -> Table:
    data = [
        [
            Paragraph(f"<b>{escape(label)}</b>", styles["small"]),
            Paragraph(escape(value), styles["body"]),
        ]
        for label, value in rows
    ]
    table = Table(data, colWidths=[52 * mm, 120 * mm], hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("LINEBELOW", (0, 0), (-1, -2), 0.3, colors.HexColor("#e2e8f0")),
            ]
        )
    )
    return table


def _payment_rows(reservation) -> list[tuple[str, str]]:
    payment = reservation.latest_payment()
    if payment is None:
        return [("Płatność", "Brak zarejestrowanej płatności")]
    return [
        ("Metoda płatności", payment.method),
        ("Status transakcji", payment.status),
        ("Identyfikator transakcji", payment.transaction_id),
        ("Data księgowania", human_datetime(payment.paid_at)),
        ("Kwota", pln(payment.amount)),
        ("Waluta", payment.currency),
    ]


def build_voucher_pdf(reservation) -> bytes:
    """Elektroniczny voucher rezerwacyjny (potwierdzenie rezerwacji)."""
    styles = _styles()
    payment = reservation.latest_payment()
    status_label = {
        "OCZEKUJE_NA_PLATNOSC": "OCZEKUJE NA PŁATNOŚĆ",
        "POTWIERDZONA_OPLACONA": "POTWIERDZONA / OPŁACONA",
        "ZAMELDOWANA": "ZAMELDOWANA (GOŚĆ W HOTELU)",
        "ZREALIZOWANA": "ZREALIZOWANA",
        "ANULOWANA": "ANULOWANA",
        "ODRZUCONA": "ODRZUCONA",
        "NOWA": "NOWA",
    }.get(reservation.status, reservation.status)

    story = _hotel_header(styles)
    story.append(Paragraph("ELEKTRONICZNY VOUCHER REZERWACYJNY", styles["title"]))
    story.append(
        Paragraph(
            f"Kod rezerwacji: <b>{escape(reservation.confirmation_number)}</b> "
            f"&nbsp;&nbsp;•&nbsp;&nbsp; Status: <b>{escape(status_label)}</b> "
            f"&nbsp;&nbsp;•&nbsp;&nbsp; Data wystawienia: {human_datetime(reservation.created_at)}",
            styles["body"],
        )
    )
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Dane gościa", styles["h2"]))
    client = reservation.client
    story.append(
        _kv_table(
            [
                ("Imię i nazwisko", f"{client.first_name} {client.last_name}"),
                ("Adres zamieszkania", client.address),
                ("Telefon kontaktowy", client.phone),
                ("Adres e-mail", client.email),
                ("Dane do faktury", client.invoice_details or "—"),
            ],
            styles,
        )
    )

    story.append(Paragraph("Pobyt i pokój", styles["h2"]))
    story.append(
        _kv_table(
            [
                ("Pokój", f"{reservation.room.name} (nr {reservation.room.number})"),
                ("Standard / kategoria", reservation.room.category.name),
                ("Zameldowanie (check-in)", f"{human_date(reservation.check_in)} od godz. 14:00"),
                ("Wymeldowanie (check-out)", f"{human_date(reservation.check_out)} do godz. 11:00"),
                ("Liczba dób", str(reservation.nights)),
                ("Liczba gości", f"{reservation.guests} os."),
                ("Uwagi", reservation.notes or "Brak uwag"),
            ],
            styles,
        )
    )

    story.append(Paragraph("Płatność", styles["h2"]))
    story.append(_kv_table(_payment_rows(reservation), styles))

    story.append(Spacer(1, 5 * mm))
    total = Table(
        [[Paragraph("KWOTA CAŁKOWITA POBYTU", styles["badge"]),
          Paragraph(f"<b>{escape(pln(reservation.total_price))}</b>", styles["right"])]],
        colWidths=[110 * mm, 62 * mm],
    )
    total.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#eff6ff")),
                ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#bfdbfe")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(total)

    story.append(Spacer(1, 6 * mm))
    story.append(
        Paragraph(
            "Niniejszy voucher stanowi potwierdzenie rezerwacji i należy okazać go "
            "w recepcji podczas zameldowania. Doba hotelowa trwa od godz. 14:00 do 11:00. "
            "Dokument wygenerowany automatycznie przez system rezerwacji.",
            styles["small"],
        )
    )
    if payment and payment.status == "PENDING":
        story.append(
            Paragraph(
                f"Rezerwacja oczekuje na opłacenie do: "
                f"{human_datetime(reservation.expires_at)}. Po tym terminie rezerwacja "
                f"może zostać anulowana automatycznie.",
                styles["small"],
            )
        )
    return _build(story, title=f"Voucher {reservation.code}")


def build_payment_confirmation_pdf(payment) -> bytes:
    """Potwierdzenie płatności.

    Dokument jest potwierdzeniem zaksięgowania wpłaty wygenerowanym przez system
    demonstracyjny. Nie jest fakturą VAT w rozumieniu przepisów podatkowych -
    projekt nie zawiera kompletnych danych prawnych sprzedawcy.
    """
    styles = _styles()
    reservation = payment.reservation
    client = reservation.client
    story = _hotel_header(styles)
    story.append(Paragraph("POTWIERDZENIE PŁATNOŚCI", styles["title"]))
    story.append(
        Paragraph(
            "DOKUMENT DEMONSTRACYJNY — NIE STANOWI FAKTURY VAT. "
            "System nie dysponuje kompletnymi danymi podatkowymi sprzedawcy.",
            styles["small"],
        )
    )
    story.append(Spacer(1, 3 * mm))

    story.append(Paragraph("Strony transakcji", styles["h2"]))
    story.append(
        _kv_table(
            [
                ("Sprzedawca", f"{settings.HOTEL_INFO['nazwa']}, {settings.HOTEL_INFO['adres']}"),
                ("Nabywca / płatnik", client.invoice_details or f"{client.first_name} {client.last_name}"),
                ("Adres nabywcy", client.address),
                ("E-mail nabywcy", client.email),
                ("Numer rezerwacji", reservation.confirmation_number),
            ],
            styles,
        )
    )

    story.append(Paragraph("Szczegóły płatności", styles["h2"]))
    story.append(
        _kv_table(
            [
                ("Identyfikator transakcji", payment.transaction_id),
                ("Kwota", pln(payment.amount)),
                ("Waluta", payment.currency),
                ("Metoda płatności", payment.method),
                ("Status", payment.status),
                ("Data księgowania", human_datetime(payment.paid_at)),
                ("Operator", payment.provider),
            ],
            styles,
        )
    )

    story.append(Paragraph("Zakres usługi", styles["h2"]))
    service_data = [
        [
            Paragraph("<b>Lp.</b>", styles["small"]),
            Paragraph("<b>Nazwa usługi</b>", styles["small"]),
            Paragraph("<b>Termin</b>", styles["small"]),
            Paragraph("<b>Kwota brutto</b>", styles["small"]),
        ],
        [
            Paragraph("1", styles["body"]),
            Paragraph(
                f"Usługa hotelowa — {escape(reservation.room.name)} "
                f"({escape(reservation.room.category.name)}), {reservation.guests} os.",
                styles["body"],
            ),
            Paragraph(
                f"{human_date(reservation.check_in)} – {human_date(reservation.check_out)} "
                f"({reservation.nights} dób)",
                styles["body"],
            ),
            Paragraph(escape(pln(payment.amount)), styles["body"]),
        ],
    ]
    table = Table(service_data, colWidths=[10 * mm, 82 * mm, 45 * mm, 35 * mm], hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0b3d66")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 4 * mm))
    story.append(
        _kv_table(
            [("RAZEM ZAPŁACONO", pln(payment.amount))],
            styles,
        )
    )
    story.append(Spacer(1, 5 * mm))
    story.append(
        Paragraph(
            "Potwierdzenie wygenerowane automatycznie po otrzymaniu podpisanego "
            "kryptograficznie webhooka od operatora płatności. Dokument nie wymaga "
            "podpisu ani pieczęci. Faktura VAT, o ile zostanie wystawiona, jest "
            "przygotowywana odrębnie przez obsługę hotelu.",
            styles["small"],
        )
    )
    return _build(story, title=f"Potwierdzenie płatności {payment.transaction_id}")


def build_registration_card_pdf(reservation) -> bytes:
    """Karta meldunkowa gościa (dokument recepcyjny do wydruku)."""
    styles = _styles()
    client = reservation.client
    payment = reservation.latest_payment()
    payment_label = (
        f"OPŁACONO ({payment.method})" if payment and payment.status == "COMPLETED" else "DO OPŁACENIA"
    )
    story = _hotel_header(styles)
    story.append(Paragraph("KARTA MELDUNKOWA GOŚCIA", styles["title"]))
    story.append(
        Paragraph(
            f"Rezerwacja: <b>{escape(reservation.confirmation_number)}</b> • "
            f"Pokój: <b>{escape(reservation.room.number)}</b> • "
            f"Standard: {escape(reservation.room.category.name)}",
            styles["body"],
        )
    )
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("Dane gościa", styles["h2"]))
    story.append(
        _kv_table(
            [
                ("Imię i nazwisko", f"{client.first_name} {client.last_name}"),
                ("Telefon", client.phone),
                ("Adres zamieszkania", client.address),
                ("Adres e-mail", client.email or "—"),
                ("Dokument tożsamości", "………………………………………………"),
            ],
            styles,
        )
    )

    story.append(Paragraph("Pobyt", styles["h2"]))
    story.append(
        _kv_table(
            [
                ("Zameldowanie", human_date(reservation.check_in)),
                ("Wymeldowanie", human_date(reservation.check_out)),
                ("Liczba gości", f"{reservation.guests} os."),
                ("Liczba dób", str(reservation.nights)),
                ("Status opłacenia", payment_label),
                ("Kwota pobytu", pln(reservation.total_price)),
                ("Uwagi recepcyjne", reservation.notes or "Brak uwag specjalnych"),
            ],
            styles,
        )
    )

    story.append(Spacer(1, 5 * mm))
    story.append(
        Paragraph(
            "<b>Oświadczenie:</b> Potwierdzam poprawność powyższych danych osobowych oraz "
            "oświadczam, że zapoznałem/am się z Regulaminem Obiektu Noclegowego (doba "
            "hotelowa trwa od godz. 14:00 do godz. 11:00) i zobowiązuję się do jego "
            "przestrzegania. Wyrażam zgodę na przetwarzanie danych osobowych w celu "
            "realizacji usługi noclegowej zgodnie z RODO.",
            styles["small"],
        )
    )
    story.append(Spacer(1, 12 * mm))
    signatures = Table(
        [
            [
                Paragraph("………………………………………<br/>Data i podpis recepcjonisty", styles["center"]),
                Paragraph("………………………………………<br/>Czytelny podpis gościa", styles["center"]),
            ]
        ],
        colWidths=[86 * mm, 86 * mm],
    )
    signatures.setStyle(
        TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 6)])
    )
    story.append(signatures)
    return _build(story, title=f"Karta meldunkowa {reservation.code}")
