import React, { useState } from 'react';
import { useBooking } from '../context/BookingContext';
import {
  CalendarDays,
  UserCheck,
  UserX,
  PlusCircle,
  FileText,
  Search,
  Clock,
  X,
  Edit2,
  Receipt,
  FileCheck2,
  AlertCircle,
  CheckCircle2,
  Lock
} from 'lucide-react';
import './ReceptionistView.scss';

// Bieżąca data operacyjna w formacie RRRR-MM-DD (czas lokalny przeglądarki)
const localTodayISO = () => {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60 * 1000).toISOString().slice(0, 10);
};

const addDaysISO = (isoDate, days) => {
  const date = new Date(`${isoDate}T12:00:00`);
  date.setDate(date.getDate() + days);
  return date.toISOString().slice(0, 10);
};

// Panel Recepcjonisty: obsługa dziennego ruchu gości (Check-in / Check-out), grafik pokoi, Walk-in i edycja rezerwacji
export const ReceptionistView = () => {
  const {
    rooms,
    reservations,
    updateReservationStatus,
    updateReservationDetails,
    createReservation,
    setActiveMeldunkowa,
    setActiveVoucher,
    setActiveInvoice,
    isRoomAvailable
  } = useBooking();

  const [operationalDate, setOperationalDate] = useState(() => localTodayISO());
  const [activeSubTab, setActiveSubTab] = useState('daily'); // 'daily' | 'timeline'
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');

  // Modal Walk-in (rezerwacja z ulicy / telefoniczna)
  const [showWalkInModal, setShowWalkInModal] = useState(false);
  const [walkInError, setWalkInError] = useState('');
  const [walkInForm, setWalkInForm] = useState({
    roomId: rooms[0]?.id || '',
    imie: '',
    nazwisko: '',
    email: '',
    telefon: '',
    adres: '',
    daneFaktury: '',
    dataZameldowania: localTodayISO(),
    dataWymeldowania: addDaysISO(localTodayISO(), 2),
    liczbaGosci: 2,
    metodaPlatnosci: 'Karta płatnicza',
    uwagi: 'Rezerwacja bezpośrednia w recepcji (Walk-in)'
  });

  // Modal Edycji Rezerwacji i Danych Klienta (Przypadek użycia ze str. 17-18 PDF)
  const [editingReservation, setEditingReservation] = useState(null);
  const [editError, setEditError] = useState('');
  const [editForm, setEditForm] = useState({
    roomId: '',
    dataZameldowania: '',
    dataWymeldowania: '',
    liczbaGosci: 2,
    imie: '',
    nazwisko: '',
    telefon: '',
    email: '',
    adres: '',
    daneFaktury: '',
    uwagi: ''
  });

  // Dzisiejsze przyjazdy (Check-in) oraz wyjazdy (Check-out)
  const checkInsToday = reservations.filter(
    r => r.dataZameldowania === operationalDate && !['ANULOWANA', 'ODRZUCONA'].includes(r.status)
  );
  const checkOutsToday = reservations.filter(
    r => r.dataWymeldowania === operationalDate && !['ANULOWANA', 'ODRZUCONA'].includes(r.status)
  );

  // Filtrowana lista wszystkich rezerwacji
  const filteredReservations = reservations.filter(r => {
    if (statusFilter !== 'ALL' && r.status !== statusFilter) return false;
    const text = `${r.numerPotwierdzenia} ${r.klient.imie} ${r.klient.nazwisko} ${r.klient.telefon} ${r.roomNazwa} ${r.kategoria}`.toLowerCase();
    return text.includes(searchTerm.toLowerCase());
  });

  // Tworzy bezpośrednią rezerwację Walk-in (z ulicy/telefonu), weryfikując dostępność pokoju i otwierając kartę meldunkową
  const handleWalkInSubmit = async (e) => {
    e.preventDefault();
    setWalkInError('');

    const targetRoom = rooms.find(r => r.id === Number(walkInForm.roomId));
    if (!targetRoom) return;

    const dIn = new Date(walkInForm.dataZameldowania);
    const dOut = new Date(walkInForm.dataWymeldowania);
    if (dOut <= dIn) {
      setWalkInError('Data wymeldowania musi być późniejsza niż data zameldowania.');
      return;
    }

    if (!isRoomAvailable(targetRoom.id, walkInForm.dataZameldowania, walkInForm.dataWymeldowania)) {
      setWalkInError('Wybrany pokój jest już zajęty w tym przedziale czasowym (kolizja terminów).');
      return;
    }

    const nights = Math.max(1, Math.ceil((dOut - dIn) / (1000 * 60 * 60 * 24)));
    const totalCost = nights * targetRoom.cenaZaDobe;

    try {
      const newRes = await createReservation(
        {
          roomId: targetRoom.id,
          roomNazwa: targetRoom.nazwa,
          kategoria: targetRoom.kategoria,
          klient: {
            imie: walkInForm.imie,
            nazwisko: walkInForm.nazwisko,
            email: walkInForm.email || 'walkin@guest.pl',
            telefon: walkInForm.telefon,
            adres: walkInForm.adres,
            daneFaktury: walkInForm.daneFaktury
          },
          dataZameldowania: walkInForm.dataZameldowania,
          dataWymeldowania: walkInForm.dataWymeldowania,
          liczbaGosci: walkInForm.liczbaGosci,
          kwotaCalkowita: totalCost,
          metodaPlatnosci: walkInForm.metodaPlatnosci,
          uwagi: walkInForm.uwagi
        },
        {
          initialStatus: 'ZAMELDOWANA',
          paymentStatus: 'COMPLETED'
        }
      );

      if (!newRes) {
        setWalkInError('Nie udało się utworzyć rezerwacji. Spróbuj ponownie.');
        return;
      }

      setShowWalkInModal(false);
      setActiveMeldunkowa(newRes);
    } catch (error) {
      setWalkInError(error.message);
    }
  };

  // Otwiera modal edycji wybranej rezerwacji i wypełnia formularz jej aktualnymi danymi
  const handleOpenEditModal = (res) => {
    setEditingReservation(res);
    setEditError('');
    setEditForm({
      roomId: res.roomId,
      dataZameldowania: res.dataZameldowania,
      dataWymeldowania: res.dataWymeldowania,
      liczbaGosci: res.liczbaGosci,
      imie: res.klient.imie,
      nazwisko: res.klient.nazwisko,
      telefon: res.klient.telefon,
      email: res.klient.email,
      adres: res.klient.adres,
      daneFaktury: res.klient.daneFaktury || '',
      uwagi: res.uwagi || ''
    });
  };

  // Zapisuje zmodyfikowane dane rezerwacji i gościa po walidacji dat
  const handleEditSubmit = async (e) => {
    e.preventDefault();
    setEditError('');

    const dIn = new Date(editForm.dataZameldowania);
    const dOut = new Date(editForm.dataWymeldowania);
    if (dOut <= dIn) {
      setEditError('Data wymeldowania musi być późniejsza niż data zameldowania.');
      return;
    }

    const result = await updateReservationDetails(editingReservation.id, {
      roomId: Number(editForm.roomId),
      dataZameldowania: editForm.dataZameldowania,
      dataWymeldowania: editForm.dataWymeldowania,
      liczbaGosci: Number(editForm.liczbaGosci),
      uwagi: editForm.uwagi,
      klient: {
        imie: editForm.imie,
        nazwisko: editForm.nazwisko,
        telefon: editForm.telefon,
        email: editForm.email,
        adres: editForm.adres,
        daneFaktury: editForm.daneFaktury
      }
    });

    if (!result.success) {
      setEditError(result.error);
      return;
    }

    setEditingReservation(null);
  };

  // Kolorystyka grafiku zgodna z PDF (str. 14):
  // czerwony = zajęty, zielony = wolny, żółty = oczekuje na płatność
  const getRoomTimelineStatus = (room, dateStr) => {
    const targetDate = new Date(dateStr);
    const res = reservations.find(r => {
      if (Number(r.roomId) !== Number(room.id)) return false;
      if (['ANULOWANA', 'ODRZUCONA', 'ZREALIZOWANA'].includes(r.status)) return false;
      const s = new Date(r.dataZameldowania);
      const e = new Date(r.dataWymeldowania);
      return targetDate >= s && targetDate < e;
    });

    if (!res) return { type: 'free', label: 'Wolny', res: null };
    if (res.status === 'OCZEKUJE_NA_PLATNOSC') {
      return { type: 'pending', label: `Oczekuje (${res.klient.nazwisko})`, res };
    }
    return { type: 'occupied', label: `${res.klient.nazwisko} (${res.status === 'ZAMELDOWANA' ? 'W pokoju' : 'Opłacony'})`, res };
  };

  // Generuje listę 7 kolejnych dni (YYYY-MM-DD) począwszy od wybranej daty operacyjnej
  const next7Days = Array.from({ length: 7 }).map((_, i) => {
    const d = new Date(operationalDate);
    d.setDate(d.getDate() + i);
    return d.toISOString().split('T')[0];
  });

  return (
    <div className="receptionist-view container">
      {/* Nagłówek Panelu Recepcji */}
      <div className="panel-header">
        <div>
          <span className="panel-badge">Moduł Pracowniczy (Rola: Recepcjonista)</span>
          <h2>Panel Obsługi Recepcji — Check-in, Check-out &amp; Grafik</h2>
          <p>
            Weryfikacja przyjazdów i wyjazdów, wydruk kart meldunkowych oraz rejestracja gości z ulicy (Walk-in).
          </p>
        </div>

        <div className="panel-actions-group">
          <div className="operational-date-picker">
            <label>Data operacyjna:</label>
            <input
              type="date"
              value={operationalDate}
              onChange={e => setOperationalDate(e.target.value)}
            />
          </div>

          <button type="button" className="btn btn--primary" onClick={() => setShowWalkInModal(true)}>
            <PlusCircle size={17} />
            <span>Rezerwacja z ulicy / telefon (Walk-in)</span>
          </button>
        </div>
      </div>

      {/* Zakładki operacyjne */}
      <div className="sub-tabs">
        <button
          type="button"
          className={`sub-tab ${activeSubTab === 'daily' ? 'active' : ''}`}
          onClick={() => setActiveSubTab('daily')}
        >
          <CalendarDays size={17} />
          <span>Dzienny Ruch Gości — Check-in ({checkInsToday.length}) / Check-out ({checkOutsToday.length})</span>
        </button>
        <button
          type="button"
          className={`sub-tab ${activeSubTab === 'timeline' ? 'active' : ''}`}
          onClick={() => setActiveSubTab('timeline')}
        >
          <Clock size={17} />
          <span>Grafik Dostępności Pokoi (Kalendarz Kolorów Statusu)</span>
        </button>
      </div>

      {/* ZAKŁADKA 1: DZIENNY RUCH GOŚCI */}
      {activeSubTab === 'daily' && (
        <div className="daily-traffic-grid">
          {/* Przyjazdy (Check-in) */}
          <div className="traffic-card">
            <div className="traffic-card__header traffic-card__header--in">
              <UserCheck size={20} />
              <h3>Przyjazdy w dniu {operationalDate} (Check-in) — {checkInsToday.length}</h3>
            </div>
            <div className="traffic-card__body">
              {checkInsToday.length === 0 ? (
                <div className="empty-state">Brak zaplanowanych przyjazdów w wybranym dniu ({operationalDate}).</div>
              ) : (
                checkInsToday.map(r => (
                  <div key={r.id} className="traffic-row">
                    <div className="row-info">
                      <strong>{r.klient.imie} {r.klient.nazwisko}</strong>
                      <span className="room-ref">{r.roomNazwa}</span>
                      <span className="dates-ref">
                        Pobyt: {r.dataZameldowania} &rarr; {r.dataWymeldowania} ({r.liczbaGosci} os.) &bull; Płatność: {r.platnosc?.status}
                      </span>
                      <span className="code-ref">{r.numerPotwierdzenia} &bull; Tel: {r.klient.telefon}</span>
                    </div>

                    <div className="row-actions">
                      {r.status !== 'ZAMELDOWANA' ? (
                        <button
                          type="button"
                          className="btn btn--sm btn--primary"
                          onClick={() => {
                            updateReservationStatus(r.id, 'ZAMELDOWANA');
                            setActiveMeldunkowa(r);
                          }}
                        >
                          <UserCheck size={14} /> Zamelduj (Check-in)
                        </button>
                      ) : (
                        <span className="badge badge--checked-in">Zameldowany w pokoju</span>
                      )}

                      <button
                        type="button"
                        className="btn btn--sm btn--secondary"
                        title="Wydrukuj Kartę Meldunkową Gościa"
                        onClick={() => setActiveMeldunkowa(r)}
                      >
                        <FileText size={14} /> Karta Meldunkowa
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>

          {/* Wyjazdy (Check-out) */}
          <div className="traffic-card">
            <div className="traffic-card__header traffic-card__header--out">
              <UserX size={20} />
              <h3>Wyjazdy w dniu {operationalDate} (Check-out) — {checkOutsToday.length}</h3>
            </div>
            <div className="traffic-card__body">
              {checkOutsToday.length === 0 ? (
                <div className="empty-state">Brak zaplanowanych wyjazdów w wybranym dniu ({operationalDate}).</div>
              ) : (
                checkOutsToday.map(r => (
                  <div key={r.id} className="traffic-row">
                    <div className="row-info">
                      <strong>{r.klient.imie} {r.klient.nazwisko}</strong>
                      <span className="room-ref">{r.roomNazwa}</span>
                      <span className="dates-ref">Pobyt od: {r.dataZameldowania} &bull; Kwota: {r.kwotaCalkowita} PLN</span>
                      <span className="code-ref">{r.numerPotwierdzenia}</span>
                    </div>

                    <div className="row-actions">
                      {r.status !== 'ZREALIZOWANA' ? (
                        <button
                          type="button"
                          className="btn btn--sm btn--accent"
                          onClick={() => updateReservationStatus(r.id, 'ZREALIZOWANA')}
                        >
                          <UserX size={14} /> Wymelduj (Check-out)
                        </button>
                      ) : (
                        <span className="badge badge--completed">Zrealizowana (Wymeldowany)</span>
                      )}

                      <button
                        type="button"
                        className="btn btn--sm btn--secondary"
                        onClick={() => setActiveInvoice(r)}
                      >
                        <Receipt size={14} /> Faktura
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* ZAKŁADKA 2: GRAFIK DOSTĘPNOŚCI POKOI (TIMELINE KOLORÓW) */}
      {activeSubTab === 'timeline' && (
        <div className="timeline-container">
          <div className="timeline-legend">
            <span className="legend-item">
              <span className="legend-box legend-box--free"></span>
              <strong>Zielony</strong> — Pokój wolny
            </span>
            <span className="legend-item">
              <span className="legend-box legend-box--pending"></span>
              <strong>Żółty</strong> — Oczekuje na płatność
            </span>
            <span className="legend-item">
              <span className="legend-box legend-box--occupied"></span>
              <strong>Czerwony</strong> — Pokój zajęty (Opłacony / Zameldowany)
            </span>
            <span className="legend-hint">
              Kliknij w zajęty kafelek, aby otworzyć Kartę Meldunkową Gościa.
            </span>
          </div>

          <div className="timeline-grid-wrap">
            <table className="timeline-table">
              <thead>
                <tr>
                  <th className="th-room" style={{ minWidth: '220px' }}>Pokój / Standard</th>
                  {next7Days.map(date => {
                    const dObj = new Date(date);
                    const weekday = dObj.toLocaleDateString('pl-PL', { weekday: 'short' });
                    const shortDate = dObj.toLocaleDateString('pl-PL', { day: '2-digit', month: '2-digit' });
                    const isWeekend = dObj.getDay() === 0 || dObj.getDay() === 6;
                    return (
                      <th
                        key={date}
                        className={`${date === operationalDate ? 'th-today' : ''} ${isWeekend ? 'th-weekend' : ''}`}
                      >
                        <span className="th-weekday">{weekday}</span>
                        <span className="th-date">{shortDate}</span>
                        {date === operationalDate && <span className="today-badge">WYBRANY DZIEŃ</span>}
                      </th>
                    );
                  })}
                </tr>
              </thead>
              <tbody>
                {rooms.map(room => (
                  <tr key={room.id} className="timeline-row">
                    <td className="room-col">
                      <div className="room-col__title">
                        <span className="room-num-pill">Nr {room.numerPokoju}</span>
                        <strong>{room.nazwa}</strong>
                      </div>
                      <span className="category-sub">
                        {room.kategoria} {!room.czyAktywny && '(Remont)'}
                      </span>
                    </td>

                    {next7Days.map(date => {
                      const status = getRoomTimelineStatus(room, date);
                      return (
                        <td key={date} className="cell-day">
                          <div
                            className={`timeline-slot timeline-slot--${status.type}`}
                            title={
                              status.res
                                ? `${room.nazwa} (${date}) — ${status.res.klient.imie} ${status.res.klient.nazwisko} (${status.res.numerPotwierdzenia}). Kliknij, aby otworzyć Kartę Meldunkową.`
                                : `${room.nazwa} (${date}): Pokój wolny`
                            }
                            onClick={() => {
                              if (status.res) {
                                setActiveMeldunkowa(status.res);
                              }
                            }}
                          >
                            {status.type === 'free' && <CheckCircle2 size={13} />}
                            {status.type === 'pending' && <Clock size={13} />}
                            {status.type === 'occupied' && <Lock size={13} />}
                            <span className="slot-text">{status.label}</span>
                          </div>
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TABELA WSZYSTKICH REZERWACJI Z EDYCJĄ DANYCH I ZMIANĄ STATUSU */}
      <div className="all-reservations-section">
        <div className="section-head">
          <div>
            <h3>Rejestr Wszystkich Rezerwacji i Obsługa Gości</h3>
            <p className="meta-sub">Zmieniaj statusy pobytu, edytuj terminy lub dane kontaktowe klientów i drukuj dokumenty.</p>
          </div>

          <div className="filter-bar-right">
            <select
              value={statusFilter}
              onChange={e => setStatusFilter(e.target.value)}
              className="status-filter-select"
            >
              <option value="ALL">Wszystkie statusy ({reservations.length})</option>
              <option value="POTWIERDZONA_OPLACONA">Opłacona / Potwierdzona</option>
              <option value="OCZEKUJE_NA_PLATNOSC">Oczekująca na płatność</option>
              <option value="ZAMELDOWANA">Zameldowana (Check-in)</option>
              <option value="ZREALIZOWANA">Zrealizowana (Check-out)</option>
              <option value="ANULOWANA">Anulowana</option>
              <option value="ODRZUCONA">Odrzucona</option>
            </select>

            <div className="search-input-wrap">
              <Search size={16} />
              <input
                type="text"
                placeholder="Szukaj po kodzie, nazwisku, telefonie..."
                value={searchTerm}
                onChange={e => setSearchTerm(e.target.value)}
              />
            </div>
          </div>
        </div>

        <div className="table-responsive">
          <table className="reservations-table">
            <thead>
              <tr>
                <th>Kod</th>
                <th>Pokój &amp; Standard</th>
                <th>Dane Gościa</th>
                <th>Termin Pobytu</th>
                <th>Płatność</th>
                <th>Status Rezerwacji</th>
                <th>Zarządzanie / Dokumenty</th>
              </tr>
            </thead>
            <tbody>
              {filteredReservations.map(r => (
                <tr key={r.id}>
                  <td>
                    <span className="code-badge">{r.numerPotwierdzenia}</span>
                  </td>
                  <td>
                    <strong>{r.roomNazwa}</strong>
                    <div className="meta-sub">Standard: {r.kategoria}</div>
                  </td>
                  <td>
                    <strong>{r.klient.imie} {r.klient.nazwisko}</strong>
                    <div className="meta-sub">{r.klient.telefon} &bull; {r.klient.email}</div>
                  </td>
                  <td>
                    <div>{r.dataZameldowania} &rarr; {r.dataWymeldowania}</div>
                    <div className="meta-sub">Liczba osób: {r.liczbaGosci}</div>
                  </td>
                  <td>
                    <strong>{r.kwotaCalkowita} PLN</strong>
                    <div className="meta-sub">
                      {r.platnosc?.metodaPlatnosci} ({r.platnosc?.status})
                    </div>
                  </td>
                  <td>
                    <span
                      className={`badge ${
                        r.status === 'POTWIERDZONA_OPLACONA'
                          ? 'badge--free'
                          : r.status === 'ZAMELDOWANA'
                          ? 'badge--checked-in'
                          : r.status === 'OCZEKUJE_NA_PLATNOSC'
                          ? 'badge--pending'
                          : r.status === 'ANULOWANA' || r.status === 'ODRZUCONA'
                          ? 'badge--canceled'
                          : 'badge--completed'
                      }`}
                    >
                      {r.status}
                    </span>
                  </td>
                  <td>
                    <div className="action-btns">
                      <select
                        value={r.status}
                        onChange={e => updateReservationStatus(r.id, e.target.value)}
                        className="status-select"
                        title="Zmień status rezerwacji"
                      >
                        <option value="NOWA">Nowa</option>
                        <option value="OCZEKUJE_NA_PLATNOSC">Oczekująca na płatność</option>
                        <option value="POTWIERDZONA_OPLACONA">Potwierdzona / Opłacona</option>
                        <option value="ZAMELDOWANA">Zameldowana (Check-in)</option>
                        <option value="ZREALIZOWANA">Zrealizowana (Check-out)</option>
                        <option value="ANULOWANA">Anulowana</option>
                        <option value="ODRZUCONA">Odrzucona</option>
                      </select>

                      <button
                        type="button"
                        className="btn btn--sm btn--secondary"
                        title="Edytuj termin lub dane klienta"
                        onClick={() => handleOpenEditModal(r)}
                      >
                        <Edit2 size={13} /> Edytuj
                      </button>

                      <button
                        type="button"
                        className="btn btn--sm btn--secondary"
                        title="Karta Meldunkowa Gościa"
                        onClick={() => setActiveMeldunkowa(r)}
                      >
                        <FileText size={13} /> Karta
                      </button>

                      <button
                        type="button"
                        className="btn btn--sm btn--secondary"
                        title="Voucher Rezerwacyjny PDF"
                        onClick={() => setActiveVoucher(r)}
                      >
                        <FileCheck2 size={13} /> Voucher
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* MODAL 1: RĘCZNE DODANIE REZERWACJI (WALK-IN / TELEFON) */}
      {showWalkInModal && (
        <div className="modal-overlay" onClick={() => setShowWalkInModal(false)}>
          <div className="modal-content" onClick={e => e.stopPropagation()}>
            <button type="button" className="modal-close-btn" onClick={() => setShowWalkInModal(false)}>
              <X size={20} />
            </button>

            <h3>Ręczna rejestracja rezerwacji (Walk-in / Telefon)</h3>
            <p className="subtitle" style={{ fontSize: '0.85rem', color: '#64748b', marginBottom: '1.25rem' }}>
              Wprowadź dane gościa w recepcji, przydziel wolny pokój i zarejestruj płatność na miejscu.
            </p>

            {walkInError && (
              <div className="form-error-alert" style={{ marginBottom: '1rem' }}>
                <AlertCircle size={17} /> <span>{walkInError}</span>
              </div>
            )}

            <form onSubmit={handleWalkInSubmit} className="walk-in-form">
              <div className="form-grid">
                <div className="form-group form-group--full">
                  <label>Wybierz dostępny pokój *</label>
                  <select
                    value={walkInForm.roomId}
                    onChange={e => setWalkInForm(prev => ({ ...prev, roomId: e.target.value }))}
                  >
                    {rooms
                      .filter(r => r.czyAktywny)
                      .map(room => (
                        <option key={room.id} value={room.id}>
                          {room.nazwa} ({room.cenaZaDobe} PLN/doba, max {room.pojemnosc} os.)
                        </option>
                      ))}
                  </select>
                </div>

                <div className="form-group">
                  <label>Data zameldowania (Check-in) *</label>
                  <input
                    type="date"
                    value={walkInForm.dataZameldowania}
                    onChange={e => setWalkInForm(prev => ({ ...prev, dataZameldowania: e.target.value }))}
                    required
                  />
                </div>

                <div className="form-group">
                  <label>Data wymeldowania (Check-out) *</label>
                  <input
                    type="date"
                    value={walkInForm.dataWymeldowania}
                    onChange={e => setWalkInForm(prev => ({ ...prev, dataWymeldowania: e.target.value }))}
                    required
                  />
                </div>

                <div className="form-group">
                  <label>Imię gościa *</label>
                  <input
                    type="text"
                    placeholder="np. Marek"
                    value={walkInForm.imie}
                    onChange={e => setWalkInForm(prev => ({ ...prev, imie: e.target.value }))}
                    required
                  />
                </div>

                <div className="form-group">
                  <label>Nazwisko gościa *</label>
                  <input
                    type="text"
                    placeholder="np. Adamski"
                    value={walkInForm.nazwisko}
                    onChange={e => setWalkInForm(prev => ({ ...prev, nazwisko: e.target.value }))}
                    required
                  />
                </div>

                <div className="form-group">
                  <label>Telefon kontaktowy *</label>
                  <input
                    type="tel"
                    placeholder="+48 600 000 000"
                    value={walkInForm.telefon}
                    onChange={e => setWalkInForm(prev => ({ ...prev, telefon: e.target.value }))}
                    required
                  />
                </div>

                <div className="form-group">
                  <label>Adres e-mail</label>
                  <input
                    type="email"
                    placeholder="gość@example.com"
                    value={walkInForm.email}
                    onChange={e => setWalkInForm(prev => ({ ...prev, email: e.target.value }))}
                  />
                </div>

                <div className="form-group form-group--full">
                  <label>Adres zamieszkania (do karty meldunkowej) *</label>
                  <input
                    type="text"
                    value={walkInForm.adres}
                    onChange={e => setWalkInForm(prev => ({ ...prev, adres: e.target.value }))}
                    placeholder="ul. Długa 15/3, 00-001 Warszawa"
                    required
                  />
                </div>

                <div className="form-group">
                  <label>Liczba gości</label>
                  <input
                    type="number"
                    min="1"
                    max="6"
                    value={walkInForm.liczbaGosci}
                    onChange={e => setWalkInForm(prev => ({ ...prev, liczbaGosci: e.target.value }))}
                  />
                </div>

                <div className="form-group">
                  <label>Metoda płatności w recepcji</label>
                  <select
                    value={walkInForm.metodaPlatnosci}
                    onChange={e => setWalkInForm(prev => ({ ...prev, metodaPlatnosci: e.target.value }))}
                  >
                    <option value="Karta płatnicza">Terminal POS (Karta płatnicza)</option>
                    <option value="BLIK">BLIK na terminalu</option>
                    <option value="Gotówka">Gotówka w kasie recepcji</option>
                  </select>
                </div>
              </div>

              <div className="modal-footer">
                <button type="button" className="btn btn--secondary" onClick={() => setShowWalkInModal(false)}>
                  Anuluj
                </button>
                <button type="submit" className="btn btn--primary">
                  Zamelduj gościa i otwórz Kartę Meldunkową
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL 2: EDYCJA DANYCH REZERWACJI I KLIENTA (Przypadek użycia ze str. 17-18 PDF) */}
      {editingReservation && (
        <div className="modal-overlay" onClick={() => setEditingReservation(null)}>
          <div className="modal-content" onClick={e => e.stopPropagation()}>
            <button type="button" className="modal-close-btn" onClick={() => setEditingReservation(null)}>
              <X size={20} />
            </button>

            <h3>Edycja rezerwacji {editingReservation.numerPotwierdzenia}</h3>
            <p className="subtitle" style={{ fontSize: '0.85rem', color: '#64748b', marginBottom: '1.25rem' }}>
              Aktualizacja terminu pobytu, przypisanego pokoju lub danych kontaktowych klienta.
            </p>

            {editError && (
              <div className="form-error-alert" style={{ marginBottom: '1rem' }}>
                <AlertCircle size={17} /> <span>{editError}</span>
              </div>
            )}

            <form onSubmit={handleEditSubmit}>
              <div className="form-grid">
                <div className="form-group form-group--full">
                  <label>Przypisany pokój *</label>
                  <select
                    value={editForm.roomId}
                    onChange={e => setEditForm(prev => ({ ...prev, roomId: Number(e.target.value) }))}
                  >
                    {rooms.map(room => (
                      <option key={room.id} value={room.id}>
                        {room.nazwa} ({room.cenaZaDobe} PLN/doba)
                      </option>
                    ))}
                  </select>
                </div>

                <div className="form-group">
                  <label>Data zameldowania *</label>
                  <input
                    type="date"
                    value={editForm.dataZameldowania}
                    onChange={e => setEditForm(prev => ({ ...prev, dataZameldowania: e.target.value }))}
                    required
                  />
                </div>

                <div className="form-group">
                  <label>Data wymeldowania *</label>
                  <input
                    type="date"
                    value={editForm.dataWymeldowania}
                    onChange={e => setEditForm(prev => ({ ...prev, dataWymeldowania: e.target.value }))}
                    required
                  />
                </div>

                <div className="form-group">
                  <label>Imię klienta *</label>
                  <input
                    type="text"
                    value={editForm.imie}
                    onChange={e => setEditForm(prev => ({ ...prev, imie: e.target.value }))}
                    required
                  />
                </div>

                <div className="form-group">
                  <label>Nazwisko klienta *</label>
                  <input
                    type="text"
                    value={editForm.nazwisko}
                    onChange={e => setEditForm(prev => ({ ...prev, nazwisko: e.target.value }))}
                    required
                  />
                </div>

                <div className="form-group">
                  <label>Telefon *</label>
                  <input
                    type="tel"
                    value={editForm.telefon}
                    onChange={e => setEditForm(prev => ({ ...prev, telefon: e.target.value }))}
                    required
                  />
                </div>

                <div className="form-group">
                  <label>Adres e-mail *</label>
                  <input
                    type="email"
                    value={editForm.email}
                    onChange={e => setEditForm(prev => ({ ...prev, email: e.target.value }))}
                    required
                  />
                </div>

                <div className="form-group form-group--full">
                  <label>Adres zamieszkania *</label>
                  <input
                    type="text"
                    value={editForm.adres}
                    onChange={e => setEditForm(prev => ({ ...prev, adres: e.target.value }))}
                    required
                  />
                </div>

                <div className="form-group form-group--full">
                  <label>Notatki / Uwagi gościa</label>
                  <input
                    type="text"
                    value={editForm.uwagi}
                    onChange={e => setEditForm(prev => ({ ...prev, uwagi: e.target.value }))}
                  />
                </div>
              </div>

              <div className="modal-footer">
                <button type="button" className="btn btn--secondary" onClick={() => setEditingReservation(null)}>
                  Anuluj
                </button>
                <button type="submit" className="btn btn--primary">
                  Zapisz zaktualizowane dane
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
