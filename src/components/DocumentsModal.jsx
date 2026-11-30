import React from 'react';
import { useBooking } from '../context/BookingContext';
import { Printer, X, ShieldCheck, FileCheck2, Receipt, ClipboardCheck } from 'lucide-react';
import './DocumentsModal.scss';

// Okno modalne renderujące do druku/PDF 3 dokumenty: Voucher Rezerwacyjny, Fakturę VAT oraz Kartę Meldunkową
export const DocumentsModal = () => {
  const {
    hotelInfo,
    activeVoucher,
    setActiveVoucher,
    activeInvoice,
    setActiveInvoice,
    activeMeldunkowa,
    setActiveMeldunkowa,
    downloadReservationPdf
  } = useBooking();

  // Uruchamia okno drukowania przeglądarki (eksport aktywnego dokumentu do PDF)
  const handlePrint = () => {
    window.print();
  };

  return (
    <>
      {/* 1. ELEKTRONICZNY VOUCHER REZERWACYJNY (Potwierdzenie Rezerwacji PDF) */}
      {activeVoucher && (
        <div className="modal-overlay" onClick={() => setActiveVoucher(null)}>
          <div className="modal-content doc-modal printable" onClick={e => e.stopPropagation()}>
            <div className="doc-modal__actions no-print">
              <div className="doc-type-indicator">
                <FileCheck2 size={18} />
                <span>Dokument 1/3: Elektroniczny Voucher Rezerwacyjny</span>
              </div>
              <div className="doc-action-btns">
                <button type="button" className="btn btn--primary btn--sm" onClick={handlePrint}>
                  <Printer size={15} /> Drukuj / Pobierz PDF
                </button>
                <button
                  type="button"
                  className="btn btn--secondary btn--sm"
                  onClick={() => downloadReservationPdf(activeVoucher, 'voucher')}
                >
                  <FileCheck2 size={15} /> Pobierz PDF (serwer)
                </button>
                <button type="button" className="modal-close-btn-inline" onClick={() => setActiveVoucher(null)}>
                  <X size={20} />
                </button>
              </div>
            </div>

            <div className="document-sheet">
              <div className="doc-header">
                <div>
                  <h1 className="doc-title">Elektroniczny Voucher Rezerwacyjny</h1>
                  <span className="doc-subtitle">
                    {hotelInfo.nazwa} &bull; {hotelInfo.adres} &bull; Potwierdzenie rezerwacji
                  </span>
                </div>
                <div className={`doc-stamp ${activeVoucher.status === 'ANULOWANA' ? 'doc-stamp--Void' : ''}`}>
                  <ShieldCheck size={24} />
                  <span>{activeVoucher.status === 'ANULOWANA' ? 'ANULOWANO' : 'POTWIERDZONY'}</span>
                </div>
              </div>

              <div className="doc-meta-grid">
                <div className="meta-box">
                  <span className="lbl">Kod potwierdzenia rezerwacji:</span>
                  <strong className="val val--code">{activeVoucher.numerPotwierdzenia}</strong>
                </div>
                <div className="meta-box">
                  <span className="lbl">Data wygenerowania:</span>
                  <span className="val">{new Date(activeVoucher.createdAt).toLocaleDateString('pl-PL')}</span>
                </div>
                <div className="meta-box">
                  <span className="lbl">Status rezerwacji:</span>
                  <span className="val"><strong>{activeVoucher.status}</strong></span>
                </div>
                <div className="meta-box">
                  <span className="lbl">ID transakcji płatniczej:</span>
                  <span className="val font-mono">{activeVoucher.platnosc?.idTransakcji || 'Brak'}</span>
                </div>
              </div>

              <div className="doc-section">
                <h3>Dane Gościa (Rezerwującego)</h3>
                <div className="doc-guest-details">
                  <p><strong>Imię i nazwisko:</strong> {activeVoucher.klient.imie} {activeVoucher.klient.nazwisko}</p>
                  <p><strong>Adres zamieszkania:</strong> {activeVoucher.klient.adres}</p>
                  <p><strong>Telefon kontaktowy:</strong> {activeVoucher.klient.telefon}</p>
                  <p><strong>Adres e-mail:</strong> {activeVoucher.klient.email}</p>
                  {activeVoucher.klient.daneFaktury && (
                    <p><strong>Dane do faktury VAT:</strong> {activeVoucher.klient.daneFaktury}</p>
                  )}
                </div>
              </div>

              <div className="doc-section">
                <h3>Specyfikacja Zarezerwowanego Pokoju i Terminu</h3>
                <table className="doc-table">
                  <thead>
                    <tr>
                      <th>Pokój / Standard</th>
                      <th>Zameldowanie (Check-in)</th>
                      <th>Wymeldowanie (Check-out)</th>
                      <th>Goście</th>
                      <th>Wartość</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td>
                        <strong>{activeVoucher.roomNazwa}</strong>
                        <div>Standard: {activeVoucher.kategoria}</div>
                      </td>
                      <td>{activeVoucher.dataZameldowania} (od 14:00)</td>
                      <td>{activeVoucher.dataWymeldowania} (do 11:00)</td>
                      <td>{activeVoucher.liczbaGosci} os.</td>
                      <td><strong>{activeVoucher.kwotaCalkowita} PLN</strong></td>
                    </tr>
                  </tbody>
                </table>
              </div>

              {activeVoucher.uwagi && (
                <div className="doc-section">
                  <h3>Uwagi dodatkowe gościa</h3>
                  <p style={{ fontSize: '0.85rem', color: '#374151' }}>{activeVoucher.uwagi}</p>
                </div>
              )}

              <div className="doc-total-box">
                <div className="total-row">
                  <span>Metoda płatności:</span>
                  <strong>{activeVoucher.platnosc?.metodaPlatnosci} (Status: {activeVoucher.platnosc?.status})</strong>
                </div>
                <div className="total-row main">
                  <span>Kwota całkowita brutto:</span>
                  <strong className="grand-total">{activeVoucher.kwotaCalkowita} PLN</strong>
                </div>
              </div>

              <div className="doc-footer">
                <p>Niniejszy voucher stanowi oficjalne potwierdzenie rezerwacji. Prosimy o okazanie dokumentu w recepcji podczas zameldowania.</p>
                <p>{hotelInfo.nazwa} ({hotelInfo.adres}) &bull; {hotelInfo.podtytul}</p>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* 2. POTWIERDZENIE TRANSAKCJI PŁATNICZEJ ONLINE (Faktura / Rachunek PDF) */}
      {activeInvoice && (
        <div className="modal-overlay" onClick={() => setActiveInvoice(null)}>
          <div className="modal-content doc-modal printable" onClick={e => e.stopPropagation()}>
            <div className="doc-modal__actions no-print">
              <div className="doc-type-indicator">
                <Receipt size={18} />
                <span>Dokument 2/3: Faktura VAT / Potwierdzenie Płatności Online</span>
              </div>
              <div className="doc-action-btns">
                <button type="button" className="btn btn--primary btn--sm" onClick={handlePrint}>
                  <Printer size={15} /> Drukuj Fakturę PDF
                </button>
                <button
                  type="button"
                  className="btn btn--secondary btn--sm"
                  onClick={() => downloadReservationPdf(activeInvoice, 'invoice')}
                >
                  <Receipt size={15} /> Pobierz PDF (serwer)
                </button>
                <button type="button" className="modal-close-btn-inline" onClick={() => setActiveInvoice(null)}>
                  <X size={20} />
                </button>
              </div>
            </div>

            <div className="document-sheet">
              <div className="doc-header">
                <div>
                  <h1 className="doc-title">Faktura VAT / Potwierdzenie Płatności</h1>
                  <span className="doc-subtitle">
                    Elektroniczny dowód zaksięgowania transakcji bezgotówkowej (Bramka API)
                  </span>
                </div>
                <div className="doc-badge-tag">
                  FV/{activeInvoice.id.toString().slice(-4)}/2026
                </div>
              </div>

              <div className="doc-meta-grid">
                <div className="meta-box">
                  <span className="lbl">Sprzedawca (Hotel):</span>
                  <strong>{hotelInfo.nazwa} Sp. z o.o.</strong>
                  <span>{hotelInfo.adres}, NIP: {hotelInfo.nip}</span>
                </div>
                <div className="meta-box">
                  <span className="lbl">Nabywca / Płatnik:</span>
                  <strong>{activeInvoice.klient.daneFaktury || `${activeInvoice.klient.imie} ${activeInvoice.klient.nazwisko}`}</strong>
                  <span>{activeInvoice.klient.adres} ({activeInvoice.klient.email})</span>
                </div>
                <div className="meta-box">
                  <span className="lbl">Identyfikator transakcji (Bramka API):</span>
                  <strong className="val val--code">{activeInvoice.platnosc?.idTransakcji}</strong>
                </div>
                <div className="meta-box">
                  <span className="lbl">Data księgowania wpłaty (Webhook):</span>
                  <span className="val">
                    {activeInvoice.platnosc?.dataKsiegowania
                      ? new Date(activeInvoice.platnosc.dataKsiegowania).toLocaleString('pl-PL')
                      : 'Oczekuje na zaksięgowanie'}
                  </span>
                </div>
              </div>

              <div className="doc-section">
                <h3>Specyfikacja Opłaconej Usługi Noclegowej</h3>
                <table className="doc-table">
                  <thead>
                    <tr>
                      <th>Lp.</th>
                      <th>Nazwa usługi</th>
                      <th>Kod rezerwacji</th>
                      <th>Stawka VAT</th>
                      <th>Kwota netto</th>
                      <th>Kwota brutto</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td>1.</td>
                      <td>
                        <strong>Usługa hotelowa — {activeInvoice.roomNazwa}</strong>
                        <div>Pobyt: {activeInvoice.dataZameldowania} &rarr; {activeInvoice.dataWymeldowania} ({activeInvoice.liczbaGosci} os.)</div>
                      </td>
                      <td>{activeInvoice.numerPotwierdzenia}</td>
                      <td>8%</td>
                      <td>{(activeInvoice.kwotaCalkowita / 1.08).toFixed(2)} PLN</td>
                      <td><strong>{activeInvoice.kwotaCalkowita.toFixed(2)} PLN</strong></td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <div className="doc-total-box">
                <div className="total-row">
                  <span>Kanał płatności elektronicznej:</span>
                  <strong>{activeInvoice.platnosc?.metodaPlatnosci}</strong>
                </div>
                <div className="total-row">
                  <span>Status autoryzacji operatora płatności:</span>
                  <strong>{activeInvoice.platnosc?.status} (Standard PCI-DSS)</strong>
                </div>
                <div className="total-row main">
                  <span>Kwota zaksięgowana łącznie:</span>
                  <strong className="grand-total">{activeInvoice.kwotaCalkowita.toFixed(2)} PLN</strong>
                </div>
              </div>

              <div className="doc-footer">
                <p>Dokument wygenerowany automatycznie po odebraniu podpisu kryptograficznego Webhook ze statusem COMPLETED.</p>
                <p>Nie wymaga podpisu ani pieczęci zgodnie z przepisami o fakturach elektronicznych.</p>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* 3. KARTA MELDUNKOWA GOŚCIA (Procedura Check-in w Recepcji) */}
      {activeMeldunkowa && (
        <div className="modal-overlay" onClick={() => setActiveMeldunkowa(null)}>
          <div className="modal-content doc-modal printable" onClick={e => e.stopPropagation()}>
            <div className="doc-modal__actions no-print">
              <div className="doc-type-indicator">
                <ClipboardCheck size={18} />
                <span>Dokument 3/3: Karta Meldunkowa Gościa (Recepcja)</span>
              </div>
              <div className="doc-action-btns">
                <button type="button" className="btn btn--primary btn--sm" onClick={handlePrint}>
                  <Printer size={15} /> Drukuj Kartę Meldunkową
                </button>
                <button
                  type="button"
                  className="btn btn--secondary btn--sm"
                  onClick={() => downloadReservationPdf(activeMeldunkowa, 'meldunek')}
                >
                  <ClipboardCheck size={15} /> Pobierz PDF (serwer)
                </button>
                <button type="button" className="modal-close-btn-inline" onClick={() => setActiveMeldunkowa(null)}>
                  <X size={20} />
                </button>
              </div>
            </div>

            <div className="document-sheet">
              <div className="doc-header">
                <div>
                  <h1 className="doc-title">Karta Meldunkowa Gościa (Check-in)</h1>
                  <span className="doc-subtitle">
                    {hotelInfo.nazwa} &bull; {hotelInfo.adres} &bull; Dokument rejestracyjny recepcji
                  </span>
                </div>
                <div className="doc-badge-tag">
                  {activeMeldunkowa.numerPotwierdzenia}
                </div>
              </div>

              <div className="meldunek-form-look">
                <div className="meld-row">
                  <div className="field-look">
                    <label>Imię i Nazwisko Gościa:</label>
                    <div className="val-line">{activeMeldunkowa.klient.imie} {activeMeldunkowa.klient.nazwisko}</div>
                  </div>
                  <div className="field-look">
                    <label>Numer telefonu:</label>
                    <div className="val-line">{activeMeldunkowa.klient.telefon}</div>
                  </div>
                </div>

                <div className="meld-row">
                  <div className="field-look">
                    <label>Adres stałego zamieszkania:</label>
                    <div className="val-line">{activeMeldunkowa.klient.adres}</div>
                  </div>
                  <div className="field-look">
                    <label>Adres e-mail:</label>
                    <div className="val-line">{activeMeldunkowa.klient.email || '-'}</div>
                  </div>
                </div>

                <div className="meld-row">
                  <div className="field-look">
                    <label>Przydzielony pokój:</label>
                    <div className="val-line">
                      <strong>{activeMeldunkowa.roomNazwa}</strong> ({activeMeldunkowa.kategoria})
                    </div>
                  </div>
                  <div className="field-look">
                    <label>Termin pobytu i liczba osób:</label>
                    <div className="val-line">
                      {activeMeldunkowa.dataZameldowania} &rarr; {activeMeldunkowa.dataWymeldowania} ({activeMeldunkowa.liczbaGosci} os.)
                    </div>
                  </div>
                </div>

                <div className="meld-row">
                  <div className="field-look">
                    <label>Status opłacenia pobytu:</label>
                    <div className="val-line">
                      {activeMeldunkowa.kwotaCalkowita} PLN — {activeMeldunkowa.platnosc?.status === 'COMPLETED' ? 'OPŁACONO' : 'DO OPŁACENIA'} ({activeMeldunkowa.platnosc?.metodaPlatnosci})
                    </div>
                  </div>
                  <div className="field-look">
                    <label>Uwagi recepcyjne:</label>
                    <div className="val-line">{activeMeldunkowa.uwagi || 'Brak uwag specjalnych'}</div>
                  </div>
                </div>
              </div>

              <div className="rodo-statement">
                <h4>Oświadczenie o akceptacji regulaminu obiektu oraz klauzula RODO:</h4>
                <p>
                  Niniejszym potwierdzam poprawność powyższych danych osobowych oraz oświadczam, że zapoznałem/am się
                  z Regulaminem Obiektu Noclegowego (doba hotelowa trwa od godz. 14:00 do godz. 11:00) i zobowiązuję się
                  do jego przestrzegania. Wyrażam zgodę na przetwarzanie danych osobowych w celu realizacji usługi
                  noclegowej zgodnie z RODO.
                </p>
              </div>

              <div className="signature-grid">
                <div className="sign-box">
                  <div className="sign-line"></div>
                  <span>Data i podpis Recepcjonisty</span>
                </div>
                <div className="sign-box">
                  <div className="sign-line"></div>
                  <span>Czytelny podpis Gościa (Check-in)</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  );
};
