import React, { useState } from 'react';
import { useBooking } from '../context/BookingContext';
import {
  Calendar,
  Users,
  MapPin,
  Star,
  CheckCircle2,
  X,
  CreditCard,
  Sparkles,
  ArrowRight,
  Info,
  Clock,
  ShieldAlert,
  FileCheck2,
  Receipt,
  Filter,
  Wifi,
  Tv,
  Wind,
  Coffee,
  Car,
  Bath,
  Flame,
  Sun,
  Wine,
  Lock,
  Utensils,
  BedDouble,
  Briefcase
} from 'lucide-react';
import './GuestView.scss';

// Dobiera odpowiednią ikonę Lucide na podstawie nazwy udogodnienia pokoju
const getAmenityIcon = (label) => {
  const lower = label.toLowerCase();
  if (lower.includes('wi-fi') || lower.includes('światłowód')) return <Wifi size={16} />;
  if (lower.includes('tv')) return <Tv size={16} />;
  if (lower.includes('klimatyzacj')) return <Wind size={16} />;
  if (lower.includes('kaw') || lower.includes('ekspres')) return <Coffee size={16} />;
  if (lower.includes('parking') || lower.includes('postojow')) return <Car size={16} />;
  if (lower.includes('łazienk') || lower.includes('wann') || lower.includes('jacuzzi')) return <Bath size={16} />;
  if (lower.includes('sauna') || lower.includes('kominek')) return <Flame size={16} />;
  if (lower.includes('balkon') || lower.includes('taras') || lower.includes('parawan') || lower.includes('panorama')) return <Sun size={16} />;
  if (lower.includes('minibar') || lower.includes('wina') || lower.includes('lodówka')) return <Wine size={16} />;
  if (lower.includes('sejf')) return <Lock size={16} />;
  if (lower.includes('kuchenn') || lower.includes('zmywark')) return <Utensils size={16} />;
  if (lower.includes('sypialn') || lower.includes('loft')) return <BedDouble size={16} />;
  if (lower.includes('gabinet') || lower.includes('concierge') || lower.includes('room service')) return <Briefcase size={16} />;
  return <Sparkles size={16} />;
};

// Widok publiczny (katalog i wyszukiwarka pokoi) oraz Panel Klienta (historia rezerwacji i dokumenty)
export const GuestView = () => {
  const {
    rooms,
    categories,
    cities,
    searchCriteria,
    setSearchCriteria,
    isRoomAvailable,
    initiateReservationAndRedirectToGateway,
    openPaymentGatewayForReservation,
    setActiveVoucher,
    setActiveInvoice,
    reservations,
    cancelReservation,
    currentUser,
    currentView,
    navigateTo,
    setAuthModal
  } = useBooking();

  // Synchronizacja widoku z górnym paskiem nawigacji (/ vs /client/reservations)
  const activeTab = currentView === 'client-panel' ? 'my-reservations' : 'browse';
  // Przełącza zakładkę między katalogiem pokoi a panelem rezerwacji klienta
  const setActiveTab = (tab) => {
    if (tab === 'my-reservations') {
      navigateTo('client-panel', '/client/reservations');
    } else {
      navigateTo('guest', '/');
    }
  };

  // Modal formularza rezerwacji (Krok 3 ze str. 11 i 22 PDF -> przekierowanie do Bramki Płatniczej)
  const [selectedRoom, setSelectedRoom] = useState(null);

  // Dane formularza rezerwacji
  const [formData, setFormData] = useState({
    imie: '',
    nazwisko: '',
    email: '',
    telefon: '',
    adres: '',
    daneFaktury: '',
    uwagi: '',
    metodaPlatnosci: 'BLIK'
  });

  const [formErrors, setFormErrors] = useState({});

  // Otwiera modal rezerwacji dla wybranego pokoju i wstępnie wypełnia dane zalogowanego użytkownika
  const handleOpenBooking = (room) => {
    setSelectedRoom(room);
    setFormErrors({});

    if (currentUser) {
      setFormData(prev => ({
        ...prev,
        imie: currentUser.imie || '',
        nazwisko: currentUser.nazwisko || '',
        email: currentUser.email || '',
        telefon: currentUser.telefon || '',
        adres: currentUser.adres || '',
        daneFaktury: currentUser.daneFaktury || ''
      }));
    }
  };

  // Obliczanie liczby dób hotelowych (check_out > check_in)
  const checkInDate = new Date(searchCriteria.checkIn);
  const checkOutDate = new Date(searchCriteria.checkOut);
  const diffTime = checkOutDate.getTime() - checkInDate.getTime();
  const calculatedNights = Math.max(1, Math.ceil(diffTime / (1000 * 60 * 60 * 24)));

  // Filtrowanie pokoi ściśle wg kryteriów z PDF (Data zameldowania, wymeldowania, liczba gości, kategoria + miejscowość)
  const filteredRooms = rooms.filter(room => {
    if (!room.czyAktywny) return false;

    if (
      searchCriteria.miejscowosc !== 'Wszystkie miejscowości' &&
      room.miejscowosc !== searchCriteria.miejscowosc
    ) {
      return false;
    }

    if (
      searchCriteria.categoryId !== 'all' &&
      room.categoryId !== Number(searchCriteria.categoryId)
    ) {
      return false;
    }

    if (room.pojemnosc < Number(searchCriteria.guests)) {
      return false;
    }

    return true;
  });

  // Aktualizuje pola formularza rezerwacji i czyści ewentualny błąd walidacji danego pola
  const handleFormChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({ ...prev, [name]: value }));
    if (formErrors[name]) {
      setFormErrors(prev => ({ ...prev, [name]: null }));
    }
  };

  // Walidacja formularza po stronie klienta (pkt 1.1 str. 14 oraz Diagram Czynności str. 19 PDF)
  const validateGuestForm = () => {
    const errors = {};
    if (!formData.imie.trim()) errors.imie = 'Imię jest wymagane';
    if (!formData.nazwisko.trim()) errors.nazwisko = 'Nazwisko jest wymagane';
    if (!formData.email.trim() || !/\S+@\S+\.\S+/.test(formData.email)) {
      errors.email = 'Wprowadź poprawny adres e-mail';
    }
    if (!formData.telefon.trim() || formData.telefon.trim().length < 9) {
      errors.telefon = 'Podaj poprawny numer telefonu (min. 9 cyfr)';
    }
    if (!formData.adres.trim()) {
      errors.adres = 'Adres zamieszkania jest wymagany do meldunku';
    }
    if (checkOutDate <= checkInDate) {
      errors.dates = 'Data wymeldowania musi być późniejsza niż data zameldowania';
    }

    setFormErrors(errors);
    return Object.keys(errors).length === 0;
  };

  // Krok 3 i 4 z Diagramu Sekwencji (str. 22 PDF):
  // POST /api/reservations -> tworzy rezerwację ze statusem OCZEKUJE_NA_PLATNOSC
  // i przekierowuje na endpoint bramki płatniczej /payment-gateway/:transactionId
  const handleCreateReservationAndRedirect = (e) => {
    e.preventDefault();
    if (!validateGuestForm()) return;

    const available = isRoomAvailable(selectedRoom.id, searchCriteria.checkIn, searchCriteria.checkOut);
    if (!available) {
      setFormErrors({
        general: 'Brak wolnych miejsc w wybranym terminie — pokój został właśnie zarezerwowany.'
      });
      return;
    }

    const totalCost = calculatedNights * selectedRoom.cenaZaDobe;
    const roomToBook = selectedRoom;
    setSelectedRoom(null);

    initiateReservationAndRedirectToGateway({
      roomId: roomToBook.id,
      roomNazwa: `${roomToBook.nazwa} (Pokój ${roomToBook.numerPokoju})`,
      kategoria: roomToBook.kategoria,
      miejscowosc: roomToBook.miejscowosc,
      klient: {
        imie: formData.imie,
        nazwisko: formData.nazwisko,
        email: formData.email,
        telefon: formData.telefon,
        adres: formData.adres,
        daneFaktury: formData.daneFaktury
      },
      dataZameldowania: searchCriteria.checkIn,
      dataWymeldowania: searchCriteria.checkOut,
      liczbaGosci: searchCriteria.guests,
      kwotaCalkowita: totalCost,
      metodaPlatnosci: formData.metodaPlatnosci,
      uwagi: formData.uwagi
    });
  };

  // Izolacja danych w Panelu Klienta (pkt 7 str. 12 PDF: wgląd we własną historię rezerwacji)
  const displayedReservations = currentUser && currentUser.rola === 'Klient'
    ? reservations.filter(r => r.klient.email.toLowerCase() === currentUser.email.toLowerCase())
    : reservations;

  return (
    <div className="guest-view">
      {/* Sekcja Hero z Wyszukiwarką */}
      <section className="search-hero">
        <div className="container">
          <div className="search-hero__badge">
            <Sparkles size={14} />
            <span>Dostępność oferty 24/7 &bull; Eliminacja podwójnych rezerwacji (Overbooking)</span>
          </div>

          <h1 className="search-hero__title">
            System Rezerwacji Noclegów i Obiektów Online
          </h1>
          <p className="search-hero__subtitle">
            Wybierz miejscowość, termin pobytu oraz standard pokoju. Opłać rezerwację w bramce płatności online i pobierz elektroniczny voucher PDF.
          </p>

          {/* Wyszukiwarka wolnych pokoi (Miejscowość, Data zameldowania, Data wymeldowania, Liczba gości, Kategoria) */}
          <div className="booking-search-card">
            <div className="search-grid search-grid--5cols">
              {/* 1. Miejscowość */}
              <div className="search-box">
                <label className="search-box__label">
                  <MapPin size={15} /> Miejscowość
                </label>
                <select
                  value={searchCriteria.miejscowosc}
                  onChange={e => setSearchCriteria(prev => ({ ...prev, miejscowosc: e.target.value }))}
                  className="search-box__select"
                >
                  {cities.map(city => (
                    <option key={city} value={city}>{city}</option>
                  ))}
                </select>
                <span className="search-box__hint">Lokalizacja obiektu</span>
              </div>

              {/* 2. Data zameldowania */}
              <div className="search-box">
                <label className="search-box__label">
                  <Calendar size={15} /> Zameldowanie (Check-in)
                </label>
                <input
                  type="date"
                  value={searchCriteria.checkIn}
                  onChange={e => setSearchCriteria(prev => ({ ...prev, checkIn: e.target.value }))}
                  className="search-box__input"
                />
                <span className="search-box__hint">Data rozpoczęcia pobytu</span>
              </div>

              {/* 3. Data wymeldowania */}
              <div className="search-box">
                <label className="search-box__label">
                  <Calendar size={15} /> Wymeldowanie (Check-out)
                </label>
                <input
                  type="date"
                  value={searchCriteria.checkOut}
                  min={searchCriteria.checkIn}
                  onChange={e => setSearchCriteria(prev => ({ ...prev, checkOut: e.target.value }))}
                  className="search-box__input"
                />
                <span className="search-box__hint">
                  Liczba dób: {calculatedNights}
                </span>
              </div>

              {/* 4. Liczba gości */}
              <div className="search-box">
                <label className="search-box__label">
                  <Users size={15} /> Liczba gości
                </label>
                <select
                  value={searchCriteria.guests}
                  onChange={e => setSearchCriteria(prev => ({ ...prev, guests: e.target.value }))}
                  className="search-box__select"
                >
                  <option value={1}>1 osoba</option>
                  <option value={2}>2 osoby</option>
                  <option value={3}>3 osoby</option>
                  <option value={4}>4 osoby</option>
                  <option value={6}>6 osób</option>
                </select>
                <span className="search-box__hint">Pojemność pokoju</span>
              </div>

              {/* 5. Kategoria / Standard pokoju */}
              <div className="search-box">
                <label className="search-box__label">
                  <Filter size={15} /> Kategoria pokoju
                </label>
                <select
                  value={searchCriteria.categoryId}
                  onChange={e => setSearchCriteria(prev => ({ ...prev, categoryId: e.target.value }))}
                  className="search-box__select"
                >
                  <option value="all">Wszystkie standardy</option>
                  {categories.map(c => (
                    <option key={c.id} value={c.id}>{c.name}</option>
                  ))}
                </select>
                <span className="search-box__hint">Standard / Deluxe / VIP</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Główna zawartość */}
      <div className="container view-content-wrap">
        {/* Pasek zakładek Modułu Publicznego i Panelu Klienta */}
        <div className="view-navigation-bar">
          <div className="nav-pills-wrap">
            <button
              type="button"
              className={`pill-btn ${activeTab === 'browse' ? 'active' : ''}`}
              onClick={() => setActiveTab('browse')}
            >
              Katalog Pokoi i Apartamentów ({filteredRooms.length})
            </button>
            <button
              type="button"
              className={`pill-btn ${activeTab === 'my-reservations' ? 'active' : ''}`}
              onClick={() => setActiveTab('my-reservations')}
            >
              Panel Klienta — Moje Rezerwacje ({displayedReservations.length})
            </button>
          </div>

          <div className="current-criteria-summary">
            <span>
              Termin pobytu: <strong>{searchCriteria.checkIn} &rarr; {searchCriteria.checkOut}</strong> ({calculatedNights} {calculatedNights === 1 ? 'doba' : 'doby'})
            </span>
          </div>
        </div>

        {/* WIDOK 1: PRZEGLĄDANIE DOSTĘPNOŚCI POKOI */}
        {activeTab === 'browse' && (
          <div className="rooms-section">
            {filteredRooms.length === 0 ? (
              <div className="empty-search-alert">
                <Info size={36} />
                <h3>Brak wolnych pokoi dla wybranych kryteriów</h3>
                <p>Proponujemy zmianę terminu pobytu, miejscowości lub kategorii pokoju.</p>
                <button
                  type="button"
                  className="btn btn--primary"
                  onClick={() =>
                    setSearchCriteria(prev => ({
                      ...prev,
                      miejscowosc: 'Wszystkie miejscowości',
                      categoryId: 'all',
                      guests: 2
                    }))
                  }
                >
                  Pokaż wszystkie pokoje
                </button>
              </div>
            ) : (
              <div className="rooms-list">
                {filteredRooms.map(room => {
                  const available = isRoomAvailable(room.id, searchCriteria.checkIn, searchCriteria.checkOut);
                  const totalPrice = calculatedNights * room.cenaZaDobe;

                  return (
                    <article
                      key={room.id}
                      className={`room-row-card ${!available ? 'room-row-card--disabled' : ''}`}
                    >
                      <div className="room-row-card__media">
                        <img src={room.zdjecie} alt={room.nazwa} loading="lazy" />
                        <span className="room-tag">{room.kategoria}</span>
                        <span className="room-city-badge">
                          <MapPin size={12} /> {room.miejscowosc}
                        </span>
                      </div>

                      <div className="room-row-card__content">
                        <div className="content-top">
                          <div>
                            <div className="location-pin">
                              <MapPin size={14} />
                              <span>{room.adresObiektu || room.miejscowosc}</span>
                            </div>
                            <h3 className="room-name">{room.nazwa}</h3>
                            <div className="room-sub">
                              <span>Numer pokoju: <strong>{room.numerPokoju}</strong></span>
                              <span>&bull;</span>
                              <span>Maksymalna liczba gości: <strong>do {room.pojemnosc} os.</strong></span>
                            </div>
                          </div>

                          <div className="rating-box">
                            <div className="rating-text">
                              <span className="rating-word">Ocena gości</span>
                              <span className="reviews-count">{room.liczbaOpinii || 45} opinii</span>
                            </div>
                            <span className="score">
                              <Star size={13} fill="#ffb700" color="#ffb700" />
                              {(room.ocena || 4.8).toFixed(1)}
                            </span>
                          </div>
                        </div>

                        <p className="room-desc">{room.opis}</p>

                        <div className="amenities-chips">
                          {room.udogodnienia.map((amenity, i) => (
                            <span
                              key={i}
                              className="amenity-chip amenity-chip--icon"
                              title={amenity}
                              aria-label={amenity}
                            >
                              {getAmenityIcon(amenity)}
                            </span>
                          ))}
                        </div>

                        <div className="content-bottom">
                          <div className="availability-indicator">
                            {available ? (
                              <span className="avail-badge avail-badge--yes">
                                <CheckCircle2 size={16} /> Wolny w wybranym terminie
                              </span>
                            ) : (
                              <span className="avail-badge avail-badge--no">
                                <Clock size={16} /> Brak wolnych miejsc w tym terminie
                              </span>
                            )}
                          </div>

                          <div className="pricing-actions">
                            <div className="price-info">
                              <span className="period">
                                Koszt całkowity ({calculatedNights} {calculatedNights === 1 ? 'doba' : 'doby'}):
                              </span>
                              <div className="price-big">{totalPrice} PLN</div>
                              <span className="per-night">Cena za dobę: {room.cenaZaDobe} PLN</span>
                            </div>

                            <button
                              type="button"
                              className="btn btn--primary btn--lg"
                              disabled={!available}
                              onClick={() => handleOpenBooking(room)}
                            >
                              {available ? (
                                <>
                                  <span>Rezerwuj i zapłać</span>
                                  <ArrowRight size={16} />
                                </>
                              ) : (
                                'Zajęty w terminie'
                              )}
                            </button>
                          </div>
                        </div>
                      </div>
                    </article>
                  );
                })}
              </div>
            )}
          </div>
        )}

        {/* WIDOK 2: PANEL KLIENTA — PODGLĄD I ANULOWANIE WŁASNYCH REZERWACJI */}
        {activeTab === 'my-reservations' && (
          <div className="my-reservations-section">
            <div className="section-head">
              <div>
                <h2>Panel Klienta — Historia Rezerwacji i Dokumenty PDF</h2>
                <p>
                  {currentUser && currentUser.rola === 'Klient'
                    ? `Zalogowany klient: ${currentUser.imie} ${currentUser.nazwisko} (${currentUser.email})`
                    : 'Podgląd statusu własnych rezerwacji, pobieranie Voucherów PDF, Faktur oraz możliwość anulowania rezerwacji.'}
                </p>
              </div>

              {!currentUser && (
                <button
                  type="button"
                  className="btn btn--primary btn--sm"
                  onClick={() => setAuthModal('login')}
                >
                  Zaloguj się do Panelu Klienta
                </button>
              )}
            </div>

            <div className="res-table-wrap">
              <table className="custom-table">
                <thead>
                  <tr>
                    <th>Kod potwierdzenia</th>
                    <th>Pokój &amp; Kategoria</th>
                    <th>Miejscowość</th>
                    <th>Przedział czasowy</th>
                    <th>Dane gościa</th>
                    <th>Kwota całkowita</th>
                    <th>Status rezerwacji</th>
                    <th>Bramka Płatności / Dokumenty</th>
                  </tr>
                </thead>
                <tbody>
                  {displayedReservations.length === 0 ? (
                    <tr>
                      <td colSpan="8" style={{ textAlign: 'center', padding: '2.5rem', color: '#64748b' }}>
                        Brak zarejestrowanych rezerwacji dla tego konta.
                      </td>
                    </tr>
                  ) : (
                    displayedReservations.map(res => (
                      <tr key={res.id}>
                        <td>
                          <span className="code-pill">{res.numerPotwierdzenia}</span>
                        </td>
                        <td>
                          <strong>{res.roomNazwa}</strong>
                          <div className="sub-tag">Standard: {res.kategoria}</div>
                        </td>
                        <td>{res.miejscowosc || 'Polska'}</td>
                        <td>
                          <div>{res.dataZameldowania} &rarr; {res.dataWymeldowania}</div>
                          <div className="sub-tag">Liczba gości: {res.liczbaGosci} os.</div>
                        </td>
                        <td>
                          <div>{res.klient.imie} {res.klient.nazwisko}</div>
                          <div className="sub-tag">{res.klient.telefon}</div>
                        </td>
                        <td>
                          <strong>{res.kwotaCalkowita} PLN</strong>
                          <div className="sub-tag">
                            {res.platnosc?.metodaPlatnosci} ({res.platnosc?.status})
                          </div>
                        </td>
                        <td>
                          <span
                            className={`badge ${
                              res.status === 'POTWIERDZONA_OPLACONA'
                                ? 'badge--free'
                                : res.status === 'ZAMELDOWANA'
                                ? 'badge--checked-in'
                                : res.status === 'OCZEKUJE_NA_PLATNOSC'
                                ? 'badge--pending'
                                : res.status === 'ANULOWANA' || res.status === 'ODRZUCONA'
                                ? 'badge--canceled'
                                : 'badge--completed'
                            }`}
                          >
                            {res.status}
                          </span>
                        </td>
                        <td>
                          <div className="action-buttons-cell">
                            {res.status === 'OCZEKUJE_NA_PLATNOSC' && (
                              <button
                                type="button"
                                className="btn btn--sm btn--primary"
                                onClick={() => openPaymentGatewayForReservation(res)}
                              >
                                <CreditCard size={14} /> Przejdź do bramki płatności
                              </button>
                            )}

                            <button
                              type="button"
                              className="btn btn--sm btn--secondary"
                              onClick={() => setActiveVoucher(res)}
                            >
                              <FileCheck2 size={14} /> Voucher PDF
                            </button>

                            <button
                              type="button"
                              className="btn btn--sm btn--secondary"
                              onClick={() => setActiveInvoice(res)}
                            >
                              <Receipt size={14} /> Faktura PDF
                            </button>

                            {!['ANULOWANA', 'ZREALIZOWANA', 'ODRZUCONA'].includes(res.status) && (
                              <button
                                type="button"
                                className="btn btn--sm btn--danger"
                                onClick={() => {
                                  if (
                                    window.confirm(
                                      `Czy na pewno chcesz anulować rezerwację ${res.numerPotwierdzenia}?`
                                    )
                                  ) {
                                    cancelReservation(res.id);
                                  }
                                }}
                              >
                                Anuluj
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      {/* MODAL FORMULARZA REZERWACJI (Krok 3 ze str. 11 i 22 PDF -> POST /api/reservations/ -> Przekierowanie do Bramki Płatniczej) */}
      {selectedRoom && (
        <div className="modal-overlay" onClick={() => setSelectedRoom(null)}>
          <div className="modal-content checkout-modal" onClick={e => e.stopPropagation()}>
            <button type="button" className="modal-close-btn" onClick={() => setSelectedRoom(null)}>
              <X size={20} />
            </button>

            <div className="checkout-stepper">
              <div className="step-dot active">
                <span className="num">1</span>
                <span>Formularz Rezerwacji</span>
              </div>
              <div className="step-connector"></div>
              <div className="step-dot">
                <span className="num">2</span>
                <span>Bramka Płatności (/payment-gateway)</span>
              </div>
              <div className="step-connector"></div>
              <div className="step-dot">
                <span className="num">3</span>
                <span>Potwierdzenie &amp; Voucher</span>
              </div>
            </div>

            <form onSubmit={handleCreateReservationAndRedirect} className="checkout-step-body">
              <div className="order-summary-box">
                <div className="summary-left">
                  <h4>{selectedRoom.nazwa} (Pokój {selectedRoom.numerPokoju})</h4>
                  <span className="room-city">
                    <MapPin size={14} /> {selectedRoom.miejscowosc} &bull; Termin: {searchCriteria.checkIn} &rarr; {searchCriteria.checkOut}
                  </span>
                </div>
                <div className="summary-pricing">
                  <span className="calc">
                    {calculatedNights} {calculatedNights === 1 ? 'doba' : 'doby'} &times; {selectedRoom.cenaZaDobe} PLN
                  </span>
                  <strong className="sum">{calculatedNights * selectedRoom.cenaZaDobe} PLN</strong>
                </div>
              </div>

              {formErrors.general && (
                <div className="form-error-alert">
                  <ShieldAlert size={18} /> {formErrors.general}
                </div>
              )}

              <div className="form-grid-2">
                <div className="form-field">
                  <label>Imię *</label>
                  <input
                    type="text"
                    name="imie"
                    value={formData.imie}
                    placeholder="np. Jan"
                    onChange={handleFormChange}
                  />
                  {formErrors.imie && <span className="err-msg">{formErrors.imie}</span>}
                </div>

                <div className="form-field">
                  <label>Nazwisko *</label>
                  <input
                    type="text"
                    name="nazwisko"
                    value={formData.nazwisko}
                    placeholder="np. Kowalski"
                    onChange={handleFormChange}
                  />
                  {formErrors.nazwisko && <span className="err-msg">{formErrors.nazwisko}</span>}
                </div>
              </div>

              <div className="form-grid-2">
                <div className="form-field">
                  <label>Adres e-mail *</label>
                  <input
                    type="email"
                    name="email"
                    value={formData.email}
                    placeholder="jan.kowalski@example.com"
                    onChange={handleFormChange}
                  />
                  {formErrors.email && <span className="err-msg">{formErrors.email}</span>}
                </div>

                <div className="form-field">
                  <label>Numer telefonu *</label>
                  <input
                    type="tel"
                    name="telefon"
                    value={formData.telefon}
                    placeholder="+48 601 234 567"
                    onChange={handleFormChange}
                  />
                  {formErrors.telefon && <span className="err-msg">{formErrors.telefon}</span>}
                </div>
              </div>

              <div className="form-field">
                <label>Adres zamieszkania *</label>
                <input
                  type="text"
                  name="adres"
                  value={formData.adres}
                  placeholder="ul. Marszałkowska 12/4, 00-001 Warszawa"
                  onChange={handleFormChange}
                />
                {formErrors.adres && <span className="err-msg">{formErrors.adres}</span>}
              </div>

              <div className="form-field">
                <label>Dane do faktury (opcjonalnie Firma, NIP)</label>
                <input
                  type="text"
                  name="daneFaktury"
                  value={formData.daneFaktury}
                  placeholder="Firma Sp. z o.o., NIP: 5250001122"
                  onChange={handleFormChange}
                />
              </div>

              <div className="form-field">
                <label>Domyślna metoda płatności w bramce</label>
                <select
                  name="metodaPlatnosci"
                  value={formData.metodaPlatnosci}
                  onChange={handleFormChange}
                  style={{
                    padding: '0.62rem 0.85rem',
                    border: '1px solid #cbd5e1',
                    borderRadius: '8px',
                    fontWeight: 600
                  }}
                >
                  <option value="BLIK">BLIK (Kod 6-cyfrowy)</option>
                  <option value="Karta płatnicza">Karta płatnicza (Visa / Mastercard)</option>
                  <option value="Szybki przelew">Szybki przelew online (PayU / Przelewy24)</option>
                </select>
              </div>

              <div className="form-field">
                <label>Uwagi gościa (np. późny przyjazd)</label>
                <textarea
                  name="uwagi"
                  rows="2"
                  value={formData.uwagi}
                  placeholder="Dodatkowe życzenia dotyczące pobytu"
                  onChange={handleFormChange}
                ></textarea>
              </div>

              <div className="modal-actions-footer">
                <button type="button" className="btn btn--secondary" onClick={() => setSelectedRoom(null)}>
                  Anuluj
                </button>
                <button type="submit" className="btn btn--primary">
                  <CreditCard size={17} />
                  <span>Rezerwuj i przejdź do bramki płatności ({calculatedNights * selectedRoom.cenaZaDobe} PLN) &rarr;</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
