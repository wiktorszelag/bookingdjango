import React, { useState } from 'react';
import { useBooking } from '../context/BookingContext';
import { API_ENDPOINTS } from '../services/api';
import {
  ShieldCheck,
  CreditCard,
  Lock,
  CheckCircle2,
  XCircle,
  ArrowLeft,
  FileCheck2,
  Receipt,
  Terminal,
  RefreshCw,
  Building2,
  Smartphone
} from 'lucide-react';
import './PaymentGatewayView.scss';

// Widok symulatora bramki płatności online (/payment-gateway/:txId) oraz ekranu potwierdzenia (/booking-confirmation/:code)
export const PaymentGatewayView = () => {
  const {
    activePaymentReservation,
    processPaymentWebhook,
    navigateTo,
    setActiveVoucher,
    setActiveInvoice,
    currentEndpoint
  } = useBooking();

  const isConfirmationMode = currentEndpoint.startsWith('/booking-confirmation');

  const [paymentMethod, setPaymentMethod] = useState(
    activePaymentReservation?.platnosc?.metodaPlatnosci || 'BLIK'
  );
  const [blikCode, setBlikCode] = useState('482910');
  const [cardNumber, setCardNumber] = useState('4532 •••• •••• 8891');
  const [cardExpiry, setCardExpiry] = useState('08/29');
  const [cardCvv, setCardCvv] = useState('842');
  const [selectedBank, setSelectedBank] = useState('PKO Bank Polski');
  const [errorMsg, setErrorMsg] = useState('');
  const [webhookStep, setWebhookStep] = useState(null); // null | 'authorizing' | 'sending_webhook'

  if (!activePaymentReservation) {
    return (
      <div className="payment-gateway-page container">
        <div className="gateway-card gateway-card--empty">
          <h3>Brak aktywnej sesji płatniczej</h3>
          <p>Sesja wygasła lub nie wybrano rezerwacji do opłacenia.</p>
          <button type="button" className="btn btn--primary" onClick={() => navigateTo('guest', '/')}>
            &larr; Wróć do katalogu pokoi
          </button>
        </div>
      </div>
    );
  }

  const res = activePaymentReservation;

  // Waliduje dane płatności (np. kod BLIK) i symuluje wysłanie Webhooka COMPLETED/FAILED do API
  const handleTriggerPayment = (webhookStatus) => {
    setErrorMsg('');

    if (webhookStatus === 'COMPLETED' && paymentMethod === 'BLIK') {
      if (!blikCode || blikCode.length !== 6) {
        setErrorMsg('Wprowadź poprawny 6-cyfrowy kod BLIK, aby autoryzować transakcję.');
        return;
      }
    }

    setWebhookStep('authorizing');

    setTimeout(() => {
      setWebhookStep('sending_webhook');
      setTimeout(() => {
        processPaymentWebhook(res.id, webhookStatus, paymentMethod);
        setWebhookStep(null);
      }, 750);
    }, 650);
  };

  // WIDOK KROKU 6: EKRAN POTWIERDZENIA PO POWROCIE Z BRAMKI (/booking-confirmation/:code)
  if (isConfirmationMode) {
    const isPaid = res.status === 'POTWIERDZONA_OPLACONA';
    const isRejected = res.status === 'ODRZUCONA';

    return (
      <div className="payment-gateway-page container">
        <div className="endpoint-breadcrumb">
          <Terminal size={15} />
          <span>Endpoint SPA: <code>{currentEndpoint}</code></span>
          <span className="sep">&bull;</span>
          <span>API Django: <code>GET {API_ENDPOINTS.RESERVATION_VOUCHER(res.numerPotwierdzenia)}</code></span>
        </div>

        <div className="confirmation-screen-card">
          <div className="conf-icon-wrap">
            {isPaid ? (
              <CheckCircle2 size={64} color="#16a34a" />
            ) : (
              <XCircle size={64} color="#dc2626" />
            )}
          </div>

          <span className={`conf-status-pill ${isPaid ? 'conf-status-pill--ok' : 'conf-status-pill--fail'}`}>
            {isPaid
              ? 'WEBHOOK STATUS: COMPLETED (HTTP 200 OK)'
              : 'WEBHOOK STATUS: FAILED (TRANSAKCJA ODRZUCONA)'}
          </span>

          <h1>
            {isPaid
              ? 'Rezerwacja potwierdzona i opłacona!'
              : 'Płatność nie powiodła się — rezerwacja odrzucona'}
          </h1>

          <p className="conf-subtitle">
            {isPaid
              ? 'Serwer Django zweryfikował podpis kryptograficzny Webhooka z bramki płatniczej, zaktualizował status w bazie PostgreSQL na POTWIERDZONA_OPLACONA i wygenerował elektroniczny voucher.'
              : 'Zgodnie z diagramem czynności i stanów, po nieudanej autoryzacji płatności status rezerwacji został zmieniony na ODRZUCONA, a blokada pokoju została zwolniona.'}
          </p>

          <div className="conf-summary-box">
            <div className="conf-row">
              <span>Unikalny kod potwierdzenia rezerwacji:</span>
              <strong className="code-highlight">{res.numerPotwierdzenia}</strong>
            </div>
            <div className="conf-row">
              <span>Identyfikator sesji transakcji (transaction_id):</span>
              <code>{res.platnosc?.idTransakcji}</code>
            </div>
            <div className="conf-row">
              <span>Obiekt i pokój:</span>
              <strong>{res.roomNazwa} ({res.miejscowosc})</strong>
            </div>
            <div className="conf-row">
              <span>Termin pobytu (Check-in &rarr; Check-out):</span>
              <strong>{res.dataZameldowania} &rarr; {res.dataWymeldowania} ({res.liczbaGosci} os.)</strong>
            </div>
            <div className="conf-row">
              <span>Dane gościa:</span>
              <span>{res.klient.imie} {res.klient.nazwisko} ({res.klient.email})</span>
            </div>
            <div className="conf-row">
              <span>Kwota i metoda płatności:</span>
              <strong>{res.kwotaCalkowita} PLN ({res.platnosc?.metodaPlatnosci})</strong>
            </div>
            <div className="conf-row">
              <span>Aktualny status w bazie PostgreSQL:</span>
              <span className={`badge ${isPaid ? 'badge--free' : 'badge--canceled'}`}>
                {res.status} (Płatność: {res.platnosc?.status})
              </span>
            </div>
          </div>

          {isPaid ? (
            <div className="conf-actions-grid">
              <button
                type="button"
                className="btn btn--primary btn--lg"
                onClick={() => setActiveVoucher(res)}
              >
                <FileCheck2 size={18} />
                <span>Pobierz Elektroniczny Voucher Rezerwacyjny PDF</span>
              </button>

              <button
                type="button"
                className="btn btn--secondary btn--lg"
                onClick={() => setActiveInvoice(res)}
              >
                <Receipt size={18} />
                <span>Pobierz Potwierdzenie Płatności (Faktura PDF)</span>
              </button>
            </div>
          ) : (
            <div className="conf-actions-grid">
              <button
                type="button"
                className="btn btn--primary btn--lg"
                onClick={() => navigateTo('payment-gateway', `/payment-gateway/${res.platnosc?.idTransakcji}`, res)}
              >
                <RefreshCw size={18} />
                <span>Ponów próbę płatności w bramce</span>
              </button>
            </div>
          )}

          <div className="conf-bottom-links">
            <button
              type="button"
              className="btn btn--secondary"
              onClick={() => navigateTo('client-panel', '/client/reservations')}
            >
              Przejdź do Panelu Klienta (/client/reservations)
            </button>
            <button
              type="button"
              className="btn btn--secondary"
              onClick={() => navigateTo('guest', '/')}
            >
              Wróć do wyszukiwarki pokoi (/)
            </button>
          </div>
        </div>
      </div>
    );
  }

  // WIDOK KROKU 4 i 5: DEDYKOWANA STRONA SYMULACJI BRAMKI PŁATNICZEJ (/payment-gateway/:transactionId)
  return (
    <div className="payment-gateway-page container">
      {/* Pasek informacji technicznej o endpoincie */}
      <div className="endpoint-breadcrumb">
        <Terminal size={15} />
        <span>Adres sesji bramki: <code>{currentEndpoint}</code></span>
        <span className="sep">&bull;</span>
        <span>Utworzono z: <code>POST {API_ENDPOINTS.RESERVATIONS_CREATE} (201 Created)</code></span>
        <span className="sep">&bull;</span>
        <span>Docelowy Webhook: <code>POST {API_ENDPOINTS.PAYMENT_WEBHOOK}</code></span>
      </div>

      <div className="gateway-layout">
        {/* Lewa kolumna: Wybór kanału płatności i autoryzacja */}
        <div className="gateway-card">
          <div className="gateway-header">
            <div className="gateway-brand">
              <div className="gateway-shield">
                <Lock size={20} />
              </div>
              <div>
                <h2>Bramka Płatności Online — Symulator Transakcji</h2>
                <span>Certyfikowany Operator Płatności (Stripe / PayU / Przelewy24 &bull; Standard PCI-DSS)</span>
              </div>
            </div>
            <span className="session-pill">Sesja: {res.platnosc?.idTransakcji}</span>
          </div>

          {errorMsg && (
            <div className="gateway-error">
              <XCircle size={18} />
              <span>{errorMsg}</span>
            </div>
          )}

          <div className="gateway-section">
            <h3>1. Wybierz metodę płatności bezgotówkowej</h3>
            <div className="gateway-methods-grid">
              <button
                type="button"
                className={`gateway-method-tile ${paymentMethod === 'BLIK' ? 'active' : ''}`}
                onClick={() => setPaymentMethod('BLIK')}
              >
                <Smartphone size={22} />
                <strong>BLIK</strong>
                <span>Kod 6-cyfrowy z aplikacji banku</span>
              </button>

              <button
                type="button"
                className={`gateway-method-tile ${paymentMethod === 'Karta płatnicza' ? 'active' : ''}`}
                onClick={() => setPaymentMethod('Karta płatnicza')}
              >
                <CreditCard size={22} />
                <strong>Karta płatnicza</strong>
                <span>Visa / Mastercard (3D-Secure)</span>
              </button>

              <button
                type="button"
                className={`gateway-method-tile ${paymentMethod === 'Szybki przelew' ? 'active' : ''}`}
                onClick={() => setPaymentMethod('Szybki przelew')}
              >
                <Building2 size={22} />
                <strong>Szybki przelew</strong>
                <span>PayU / Przelewy24 Online</span>
              </button>
            </div>
          </div>

          {/* Formularz właściwy dla wybranego kanału płatności */}
          <div className="gateway-section">
            <h3>2. Dane autoryzacyjne płatności ({paymentMethod})</h3>

            {paymentMethod === 'BLIK' && (
              <div className="gateway-channel-box">
                <label>Wpisz 6-cyfrowy kod BLIK wygenerowany w aplikacji bankowej:</label>
                <input
                  type="text"
                  maxLength={6}
                  value={blikCode}
                  onChange={e => setBlikCode(e.target.value.replace(/\D/g, ''))}
                  placeholder="123456"
                  className="gateway-blik-input"
                />
                <span className="channel-hint">
                  Po kliknięciu „Autoryzuj płatność” bramka wyśle podpisany kryptograficznie Webhook HTTP POST do serwera Django.
                </span>
              </div>
            )}

            {paymentMethod === 'Karta płatnicza' && (
              <div className="gateway-channel-box">
                <div className="card-inputs-grid">
                  <div className="g-field g-field--full">
                    <label>Numer karty Visa / Mastercard</label>
                    <input
                      type="text"
                      value={cardNumber}
                      onChange={e => setCardNumber(e.target.value)}
                    />
                  </div>
                  <div className="g-field">
                    <label>Data ważności (MM/RR)</label>
                    <input
                      type="text"
                      value={cardExpiry}
                      onChange={e => setCardExpiry(e.target.value)}
                    />
                  </div>
                  <div className="g-field">
                    <label>Kod zabezpieczający CVV/CVC</label>
                    <input
                      type="password"
                      maxLength={3}
                      value={cardCvv}
                      onChange={e => setCardCvv(e.target.value)}
                    />
                  </div>
                </div>
              </div>
            )}

            {paymentMethod === 'Szybki przelew' && (
              <div className="gateway-channel-box">
                <label>Wybierz swój bank do szybkiego przelewu PayU / Przelewy24:</label>
                <div className="gateway-banks-grid">
                  {['PKO Bank Polski', 'mBank', 'ING Bank Śląski', 'Santander Bank', 'Bank Pekao SA', 'Bank Millennium'].map(bank => (
                    <button
                      key={bank}
                      type="button"
                      className={`gateway-bank-btn ${selectedBank === bank ? 'active' : ''}`}
                      onClick={() => setSelectedBank(bank)}
                    >
                      {bank}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Sekcja symulacji Webhooka do Django REST API */}
          <div className="gateway-webhook-simulator">
            <div className="sim-header">
              <Terminal size={16} />
              <span>Symulacja odpowiedzi operatora płatności (Webhook &rarr; Django API)</span>
            </div>
            <pre className="webhook-json-preview">
{`POST ${API_ENDPOINTS.PAYMENT_WEBHOOK} HTTP/1.1
X-Payment-Signature: sha256=8f9d2a7b4c1e...
Content-Type: application/json

{
  "transaction_id": "${res.platnosc?.idTransakcji}",
  "reservation_code": "${res.numerPotwierdzenia}",
  "amount": ${res.kwotaCalkowita}.00,
  "currency": "PLN",
  "payment_method": "${paymentMethod}",
  "status": "COMPLETED"
}`}
            </pre>

            {webhookStep ? (
              <div className="webhook-processing-banner">
                <RefreshCw size={20} className="spin-icon" />
                <span>
                  {webhookStep === 'authorizing'
                    ? 'Autoryzacja transakcji po stronie operatora płatności...'
                    : `Wysyłanie żądania POST ${API_ENDPOINTS.PAYMENT_WEBHOOK} i weryfikacja podpisu kryptograficznego...`}
                </span>
              </div>
            ) : (
              <div className="gateway-action-buttons">
                <button
                  type="button"
                  className="btn btn--primary btn--lg gateway-pay-btn"
                  onClick={() => handleTriggerPayment('COMPLETED')}
                >
                  <ShieldCheck size={19} />
                  <span>Autoryzuj i opłać ({res.kwotaCalkowita} PLN) — Wyślij Webhook COMPLETED</span>
                </button>

                <div className="gateway-secondary-actions">
                  <button
                    type="button"
                    className="btn btn--danger btn--sm"
                    onClick={() => handleTriggerPayment('FAILED')}
                    title="Zgodnie z diagramem czynności: oznacza płatność jako FAILED, a rezerwację jako ODRZUCONA"
                  >
                    <XCircle size={15} /> Symuluj błąd płatności (Webhook: FAILED)
                  </button>

                  <button
                    type="button"
                    className="btn btn--secondary btn--sm"
                    onClick={() => navigateTo('client-panel', '/client/reservations')}
                  >
                    <ArrowLeft size={15} /> Wróć bez opłacania (Pozostaw OCZEKUJE_NA_PLATNOSC)
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Prawa kolumna: Podsumowanie opłacanej rezerwacji */}
        <aside className="gateway-summary-sidebar">
          <div className="sidebar-box">
            <h3>Szczegóły opłacanej rezerwacji</h3>
            <div className="sidebar-code">{res.numerPotwierdzenia}</div>
            <span className="badge badge--pending" style={{ marginBottom: '1rem' }}>
              Status: {res.status}
            </span>

            <div className="sidebar-details-list">
              <div className="s-item">
                <span>Obiekt / Pokój:</span>
                <strong>{res.roomNazwa}</strong>
              </div>
              <div className="s-item">
                <span>Miejscowość:</span>
                <strong>{res.miejscowosc}</strong>
              </div>
              <div className="s-item">
                <span>Standard:</span>
                <span>{res.kategoria}</span>
              </div>
              <div className="s-item">
                <span>Data zameldowania:</span>
                <strong>{res.dataZameldowania}</strong>
              </div>
              <div className="s-item">
                <span>Data wymeldowania:</span>
                <strong>{res.dataWymeldowania}</strong>
              </div>
              <div className="s-item">
                <span>Liczba gości:</span>
                <span>{res.liczbaGosci} os.</span>
              </div>
              <div className="s-item">
                <span>Płatnik (Gość):</span>
                <strong>{res.klient.imie} {res.klient.nazwisko}</strong>
              </div>
              <div className="s-item">
                <span>E-mail:</span>
                <span>{res.klient.email}</span>
              </div>
            </div>

            <div className="sidebar-total">
              <span>Do zapłaty łącznie:</span>
              <strong className="total-pln">{res.kwotaCalkowita} PLN</strong>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
};
