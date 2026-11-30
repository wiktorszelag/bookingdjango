import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { HOTEL_INFO } from '../data/mockData';
import {
  TokenService,
  API_ENDPOINTS,
  apiRequest,
  downloadDocument
} from '../services/api';

const BookingContext = createContext();

const STORAGE_VERSION = 'v5';
const USER_STORAGE_KEY = `booking_${STORAGE_VERSION}_user`;

// Zamienia obiekt użytkownika zwrócony przez API na format używany przez interfejs
const mapUser = (user) => ({
  id: user.id,
  email: user.email,
  login: user.login,
  imie: user.imie,
  nazwisko: user.nazwisko,
  telefon: user.telefon || '',
  adres: user.adres || '',
  daneFaktury: user.daneFaktury || '',
  rola: user.rola || 'Klient',
  jwtToken: TokenService.getAccessToken()
});

// Zwraca dzisiejszą datę w formacie RRRR-MM-DD (czas lokalny)
const todayISO = () => {
  const now = new Date();
  const offset = now.getTimezoneOffset();
  return new Date(now.getTime() - offset * 60 * 1000).toISOString().slice(0, 10);
};

// Dodaje dni do daty RRRR-MM-DD
const addDaysISO = (isoDate, days) => {
  const date = new Date(`${isoDate}T12:00:00`);
  date.setDate(date.getDate() + days);
  return date.toISOString().slice(0, 10);
};

const isTerminal = (status) => ['ANULOWANA', 'ODRZUCONA'].includes(status);

// Główny provider stanu aplikacji (rezerwacje, pokoje, użytkownicy, routing SPA, dokumenty PDF)
export const BookingProvider = ({ children }) => {
  const initialDate = todayISO();

  // Jednorazowe czyszczenie przestarzałych kluczy ze starszych wersji
  useEffect(() => {
    const ver = localStorage.getItem('booking_schema_version');
    if (ver !== STORAGE_VERSION) {
      localStorage.removeItem('booking_rooms');
      localStorage.removeItem('booking_reservations');
      localStorage.removeItem('booking_staff');
      localStorage.removeItem('booking_reg_users');
      localStorage.removeItem('booking_v4_rooms');
      localStorage.removeItem('booking_v4_reservations');
      localStorage.removeItem('booking_v4_staff');
      localStorage.removeItem('booking_v4_reg_users');
      localStorage.removeItem('booking_v4_reviews');
      localStorage.setItem('booking_schema_version', STORAGE_VERSION);
    }
  }, []);

  // Aktualnie zalogowany użytkownik (Klient / Recepcjonista / Manager)
  const [currentUser, setCurrentUser] = useState(() => {
    try {
      const saved = localStorage.getItem(USER_STORAGE_KEY);
      if (!saved || !TokenService.getAccessToken()) return null;
      return JSON.parse(saved);
    } catch {
      return null;
    }
  });

  const [categories, setCategories] = useState([]);
  const [rooms, setRooms] = useState([]);
  const [reservations, setReservations] = useState([]);
  const [staff, setStaff] = useState([]);
  const [availabilityMap, setAvailabilityMap] = useState({});
  const [availabilityDates, setAvailabilityDates] = useState({ checkIn: null, checkOut: null });
  const [reportData, setReportData] = useState({});

  // Kryteria wyszukiwania (zgodne z dokumentacją: check_in, check_out, liczba gości, kategoria)
  const [searchCriteria, setSearchCriteria] = useState({
    checkIn: initialDate,
    checkOut: addDaysISO(initialDate, 3),
    guests: 2,
    categoryId: 'all'
  });

  // Aktywny widok oraz adres URL endpointu w przeglądarce
  // 'guest' (/) | 'client-panel' (/client/reservations) | 'payment-gateway' (/payment-gateway/:txId)
  // | 'booking-confirmation' (/booking-confirmation/:code) | 'receptionist' (/reception) | 'manager' (/manager)
  const [currentView, setCurrentViewState] = useState('guest');
  const [currentEndpoint, setCurrentEndpoint] = useState('/');
  const [activePaymentReservation, setActivePaymentReservation] = useState(null);

  const isManager = currentUser?.rola === 'Manager';
  const isReceptionStaff = isManager || currentUser?.rola === 'Recepcjonista';

  // Nawigacja zmieniająca zarówno widok SPA jak i URL w pasku przeglądarki (History API)
  const navigateTo = (viewName, customUrl = null, paymentRes = null) => {
    const defaultUrls = {
      guest: '/',
      'client-panel': '/client/reservations',
      receptionist: '/reception',
      manager: '/manager',
      'payment-gateway': '/payment-gateway/session',
      'booking-confirmation': '/booking-confirmation/confirmed'
    };

    const targetUrl = customUrl || defaultUrls[viewName] || '/';
    setCurrentViewState(viewName);
    setCurrentEndpoint(targetUrl);

    if (paymentRes) {
      setActivePaymentReservation(paymentRes);
    }

    try {
      window.history.pushState({ viewName, targetUrl }, '', targetUrl);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch {
      // Ignoruj w środowisku bez History API
    }
  };

  // Kompatybilny setter widoku dla istniejących komponentów
  const setCurrentView = (viewName) => {
    navigateTo(viewName);
  };

  // Obsługa przycisku Wstecz / Dalej w przeglądarce
  useEffect(() => {
    // Synchronizuje widok SPA z aktualnym adresem URL po zmianie historii przeglądarki
    const handlePopState = (e) => {
      if (e.state && e.state.viewName) {
        setCurrentViewState(e.state.viewName);
        setCurrentEndpoint(e.state.targetUrl || window.location.pathname);
      } else {
        const path = window.location.pathname;
        if (path.startsWith('/reception')) setCurrentViewState('receptionist');
        else if (path.startsWith('/manager')) setCurrentViewState('manager');
        else if (path.startsWith('/client')) setCurrentViewState('client-panel');
        else if (path.startsWith('/payment-gateway')) setCurrentViewState('payment-gateway');
        else if (path.startsWith('/booking-confirmation')) setCurrentViewState('booking-confirmation');
        else setCurrentViewState('guest');
        setCurrentEndpoint(path);
      }
    };

    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  }, []);

  // Stan modala autoryzacji: null | 'login' | 'register'
  const [authModal, setAuthModal] = useState(null);

  // Modale 3 dokumentów systemowych (Rozdział 1.5 oraz 5 PDF)
  const [activeVoucher, setActiveVoucher] = useState(null);
  const [activeInvoice, setActiveInvoice] = useState(null);
  const [activeMeldunkowa, setActiveMeldunkowa] = useState(null);

  // Motyw kolorystyczny aplikacji ('light' | 'dark') zapisywany w localStorage
  const [theme, setTheme] = useState(() => localStorage.getItem('booking_theme') || 'light');

  // Synchronizuje atrybut data-theme w elemencie <html> oraz zapisuje wybrany motyw w localStorage
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('booking_theme', theme);
  }, [theme]);

  // Przełącza motyw między trybem jasnym i ciemnym
  const toggleTheme = () => {
    setTheme(prev => (prev === 'light' ? 'dark' : 'light'));
  };

  // Powiadomienia systemowe (Toast)
  const [toast, setToast] = useState(null);

  // Wyświetla tymczasowy komunikat Toast w prawym górnym rogu na 4 sekundy
  const showNotification = useCallback((message, type = 'success') => {
    setToast({ message, type, id: Date.now() });
    setTimeout(() => {
      setToast(prev => (prev && Date.now() - prev.id >= 3800 ? null : prev));
    }, 4000);
  }, []);

  // Zapamiętuje zalogowanego użytkownika w localStorage
  useEffect(() => {
    if (currentUser) {
      localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(currentUser));
    } else {
      localStorage.removeItem(USER_STORAGE_KEY);
    }
  }, [currentUser]);

  // --- POBIERANIE DANYCH Z REST API -----------------------------------------

  // Pobiera katalog pokoi wraz z informacją o dostępności w wybranym terminie
  const refreshRooms = useCallback(async () => {
    const params = new URLSearchParams({
      check_in: searchCriteria.checkIn,
      check_out: searchCriteria.checkOut,
      include_unavailable: 'true'
    });
    if (isReceptionStaff) params.set('include_inactive', 'true');
    try {
      const data = await apiRequest(`${API_ENDPOINTS.ROOMS_LIST}?${params.toString()}`);
      const list = Array.isArray(data) ? data : [];
      setRooms(list);
      const map = {};
      list.forEach(room => {
        map[room.id] = room.dostepny !== false;
      });
      setAvailabilityMap(map);
      setAvailabilityDates({ checkIn: searchCriteria.checkIn, checkOut: searchCriteria.checkOut });
    } catch (error) {
      showNotification(`Nie udało się pobrać oferty pokoi: ${error.message}`, 'info');
      setRooms([]);
    }
  }, [searchCriteria.checkIn, searchCriteria.checkOut, isReceptionStaff, showNotification]);

  // Pobiera kategorie standardów
  const refreshCategories = useCallback(async () => {
    try {
      const data = await apiRequest(API_ENDPOINTS.CATEGORIES_LIST);
      setCategories(Array.isArray(data) ? data : []);
    } catch {
      setCategories([]);
    }
  }, []);

  // Pobiera rezerwacje: klient widzi własne, personel wszystkie
  const refreshReservations = useCallback(async () => {
    if (!currentUser) {
      setReservations([]);
      return;
    }
    const endpoint = isReceptionStaff
      ? API_ENDPOINTS.RESERVATIONS_ALL
      : API_ENDPOINTS.RESERVATIONS_MY;
    try {
      const data = await apiRequest(endpoint);
      setReservations(Array.isArray(data) ? data : []);
    } catch (error) {
      if (error.status !== 401) {
        showNotification(`Nie udało się pobrać rezerwacji: ${error.message}`, 'info');
      }
      setReservations([]);
    }
  }, [currentUser, isReceptionStaff, showNotification]);

  // Pobiera listę pracowników (tylko Manager)
  const refreshStaff = useCallback(async () => {
    if (!isManager) {
      setStaff([]);
      return;
    }
    try {
      const data = await apiRequest(API_ENDPOINTS.STAFF_LIST);
      setStaff(Array.isArray(data) ? data : []);
    } catch {
      setStaff([]);
    }
  }, [isManager]);

  // Pobiera pięć raportów systemowych (tylko Manager)
  const loadReports = useCallback(async ({ date, month } = {}) => {
    if (!isManager) return;
    const dailyQuery = date ? `?date=${encodeURIComponent(date)}` : '';
    const monthlyQuery = month ? `?month=${encodeURIComponent(month)}` : '';
    const occupancyQuery = date ? `?date=${encodeURIComponent(date)}` : '';
    const requests = [
      ['daily', `${API_ENDPOINTS.REPORT_DAILY_TRAFFIC}${dailyQuery}`],
      ['monthly', `${API_ENDPOINTS.REPORT_MONTHLY_REVENUE}${monthlyQuery}`],
      ['occupancy', `${API_ENDPOINTS.REPORT_OCCUPANCY_RATE}${occupancyQuery}`],
      ['ranking', API_ENDPOINTS.REPORT_ROOM_RANKING],
      ['cancellations', API_ENDPOINTS.REPORT_CANCELLATIONS]
    ];
    const results = await Promise.allSettled(requests.map(([, url]) => apiRequest(url)));
    setReportData(prev => {
      const next = { ...prev };
      results.forEach((result, index) => {
        if (result.status === 'fulfilled') {
          next[requests[index][0]] = result.value;
        }
      });
      return next;
    });
  }, [isManager]);

  // Weryfikuje zapisany token JWT i odświeża dane po odświeżeniu strony
  useEffect(() => {
    let active = true;
    const verify = async () => {
      if (TokenService.getAccessToken()) {
        try {
          const me = await apiRequest(API_ENDPOINTS.AUTH_ME);
          if (active) setCurrentUser(mapUser(me));
        } catch {
          TokenService.clearTokens();
          if (active) setCurrentUser(null);
        }
      }
    };
    verify();
    return () => {
      active = false;
    };
  }, []);

  // Pobiera katalog przy zmianie kryteriów wyszukiwania lub roli użytkownika
  useEffect(() => {
    refreshRooms();
  }, [refreshRooms, searchCriteria.checkIn, searchCriteria.checkOut, currentUser?.rola]);

  // Pobiera rezerwacje po zmianie użytkownika
  useEffect(() => {
    refreshReservations();
  }, [refreshReservations, currentUser?.id]);

  // Kategorie są publiczne - pobierane raz
  useEffect(() => {
    refreshCategories();
  }, [refreshCategories]);

  // Lista pracowników dotyczy wyłącznie Managera
  useEffect(() => {
    refreshStaff();
  }, [refreshStaff]);

  // --- AUTORYZACJA JWT (POST /api/auth/token/ oraz POST /api/auth/register/) ---
  // Weryfikuje dane logowania w Django, zapisuje tokeny JWT i przekierowuje do panelu
  const loginUser = async (identifier, password) => {
    try {
      const data = await apiRequest(API_ENDPOINTS.AUTH_LOGIN, {
        method: 'POST',
        body: JSON.stringify({ email: identifier.trim(), password })
      });
      TokenService.setTokens(data.access, data.refresh);
      const userObj = mapUser(data.user);
      setCurrentUser(userObj);
      setAuthModal(null);

      const fullName = `${userObj.imie} ${userObj.nazwisko}`.trim();
      if (userObj.rola === 'Recepcjonista') {
        navigateTo('receptionist', '/reception');
        showNotification(`[POST ${API_ENDPOINTS.AUTH_LOGIN}] Zalogowano do Panelu Recepcji (${fullName})`);
      } else if (userObj.rola === 'Manager') {
        navigateTo('manager', '/manager');
        showNotification(`[POST ${API_ENDPOINTS.AUTH_LOGIN}] Zalogowano do Panelu Managera (${fullName})`);
      } else {
        showNotification(`[POST ${API_ENDPOINTS.AUTH_LOGIN}] Zalogowano pomyślnie jako ${fullName}`);
      }

      return { success: true, user: userObj };
    } catch (error) {
      return { success: false, error: error.message };
    }
  };

  // Rejestruje nowe konto klienta w backendzie i automatycznie loguje użytkownika
  const registerUser = async (userData) => {
    try {
      const data = await apiRequest(API_ENDPOINTS.AUTH_REGISTER, {
        method: 'POST',
        body: JSON.stringify({
          imie: userData.imie.trim(),
          nazwisko: userData.nazwisko.trim(),
          email: userData.email.trim(),
          telefon: userData.telefon.trim(),
          adres: userData.adres.trim(),
          daneFaktury: (userData.daneFaktury || '').trim(),
          password: userData.password
        })
      });
      TokenService.setTokens(data.access, data.refresh);
      const userObj = mapUser(data.user);
      setCurrentUser(userObj);
      setAuthModal(null);
      showNotification(`[POST ${API_ENDPOINTS.AUTH_REGISTER}] Konto utworzone! Witamy, ${userObj.imie}.`);
      return { success: true, user: userObj };
    } catch (error) {
      return { success: false, error: error.message };
    }
  };

  // Wylogowuje użytkownika, czyści tokeny JWT i wraca do widoku publicznego
  const logout = () => {
    TokenService.clearTokens();
    setCurrentUser(null);
    setReservations([]);
    setStaff([]);
    setReportData({});
    navigateTo('guest', '/');
    showNotification('Wylogowano z systemu.', 'info');
  };

  // --- ALGORYTM KONTROLI DOSTĘPNOŚCI (Eliminacja Overbookingu) ---
  // Sprawdza lokalnie kolizję terminów na podstawie wczytanych rezerwacji
  const hasLocalOverlap = (roomId, checkIn, checkOut, excludeReservationId = null) => {
    const start = new Date(checkIn);
    const end = new Date(checkOut);
    if (isNaN(start.getTime()) || isNaN(end.getTime()) || end <= start) return false;
    return reservations.some(res => {
      if (Number(res.roomId) !== Number(roomId)) return false;
      if (excludeReservationId && Number(res.id) === Number(excludeReservationId)) return false;
      if (isTerminal(res.status)) return false;
      return new Date(res.dataZameldowania) < end && new Date(res.dataWymeldowania) > start;
    });
  };

  // Sprawdza dostępność pokoju: korzysta z danych serwera dla wybranego terminu
  const isRoomAvailable = (roomId, checkIn, checkOut, excludeReservationId = null) => {
    const mapMatches =
      availabilityDates.checkIn === checkIn && availabilityDates.checkOut === checkOut;
    if (mapMatches && roomId in availabilityMap) {
      if (availabilityMap[roomId]) return true;
      // Edytowana rezerwacja nie powinna blokować sama siebie
      return Boolean(excludeReservationId) && !hasLocalOverlap(roomId, checkIn, checkOut, excludeReservationId);
    }
    return !hasLocalOverlap(roomId, checkIn, checkOut, excludeReservationId);
  };

  // --- TWORZENIE REZERWACJI ---
  // Tworzy rezerwację w backendzie (cena i status wyliczane są po stronie serwera)
  const createReservation = async (reservationData, options = {}) => {
    const isWalkIn = options.initialStatus === 'ZAMELDOWANA';
    const payload = {
      roomId: Number(reservationData.roomId),
      klient: reservationData.klient,
      dataZameldowania: reservationData.dataZameldowania,
      dataWymeldowania: reservationData.dataWymeldowania,
      liczbaGosci: Number(reservationData.liczbaGosci),
      metodaPlatnosci: reservationData.metodaPlatnosci || 'BLIK',
      uwagi: reservationData.uwagi || ''
    };

    const endpoint = isWalkIn ? API_ENDPOINTS.RECEPTION_WALK_IN : API_ENDPOINTS.RESERVATIONS_CREATE;
    const created = await apiRequest(endpoint, {
      method: 'POST',
      body: JSON.stringify(payload)
    });

    setReservations(prev => [created, ...prev.filter(item => item.id !== created.id)]);
    refreshRooms();
    showNotification(
      isWalkIn
        ? `[POST ${endpoint}] Zarejestrowano rezerwację walk-in ${created.numerPotwierdzenia}.`
        : `[POST ${endpoint} -> 201 Created] Utworzono rezerwację ${created.numerPotwierdzenia}.`
    );
    return created;
  };

  // KROK 3 & 4: POST /api/reservations -> status OCZEKUJE_NA_PLATNOSC
  // i przekierowanie na endpoint bramki płatniczej /payment-gateway/:transactionId
  const initiateReservationAndRedirectToGateway = async (reservationData) => {
    try {
      const pendingRes = await createReservation(reservationData);
      const transactionId = pendingRes.platnosc?.idTransakcji || `PAY-SES-${pendingRes.id}`;
      showNotification(
        `[POST ${API_ENDPOINTS.RESERVATIONS_CREATE} -> 201 Created] Przekierowanie do bramki płatniczej...`,
        'info'
      );
      navigateTo('payment-gateway', `/payment-gateway/${transactionId}`, pendingRes);
      return pendingRes;
    } catch (error) {
      showNotification(`Nie udało się utworzyć rezerwacji: ${error.message}`, 'info');
      return null;
    }
  };

  // Otwarcie bramki płatniczej dla istniejącej rezerwacji oczekującej na płatność
  const openPaymentGatewayForReservation = (res) => {
    const txId = res.platnosc?.idTransakcji || `PAY-SES-${res.id}`;
    navigateTo('payment-gateway', `/payment-gateway/${txId}`, res);
  };

  // KROK 5 & 6: POST /api/payments/simulate/ (podpisany webhook po stronie serwera)
  // -> aktualizacja statusu w PostgreSQL i przekierowanie na /booking-confirmation/:code
  const processPaymentWebhook = async (resId, webhookStatus = 'COMPLETED', paymentMethod = 'BLIK') => {
    const reservation =
      reservations.find(res => Number(res.id) === Number(resId)) || activePaymentReservation;
    if (!reservation || !reservation.platnosc) {
      showNotification('Nie znaleziono aktywnej sesji płatniczej.', 'info');
      return;
    }

    try {
      const data = await apiRequest(API_ENDPOINTS.PAYMENT_SIMULATE, {
        method: 'POST',
        body: JSON.stringify({
          transaction_id: reservation.platnosc.idTransakcji,
          status: webhookStatus,
          payment_method: paymentMethod || reservation.platnosc.metodaPlatnosci,
          session_token: reservation.platnosc.tokenPlatnosci || ''
        })
      });

      const updated = data.reservation;
      setReservations(prev =>
        prev.map(item => (Number(item.id) === Number(updated.id) ? updated : item))
      );
      setActivePaymentReservation(updated);
      const codeClean = updated.numerPotwierdzenia.replace('#', '');
      navigateTo('booking-confirmation', `/booking-confirmation/${codeClean}`, updated);
      refreshRooms();
      refreshReservations();

      if (webhookStatus === 'COMPLETED') {
        showNotification(
          `[WEBHOOK POST ${API_ENDPOINTS.PAYMENT_WEBHOOK}] Płatność COMPLETED! Rezerwacja ${updated.numerPotwierdzenia} opłacona.`
        );
      } else {
        showNotification(
          `[WEBHOOK POST ${API_ENDPOINTS.PAYMENT_WEBHOOK}] Płatność odrzucona (FAILED). Rezerwacja zmieniona na ODRZUCONA.`,
          'info'
        );
      }
    } catch (error) {
      showNotification(`Błąd płatności: ${error.message}`, 'info');
    }
  };

  // Zmiana statusu rezerwacji przez API (PATCH /api/reservations/:id/status/)
  const updateReservationStatus = async (resId, newStatus) => {
    try {
      const updated = await apiRequest(API_ENDPOINTS.RESERVATION_STATUS(resId), {
        method: 'PATCH',
        body: JSON.stringify({ status: newStatus })
      });
      setReservations(prev =>
        prev.map(res => (Number(res.id) === Number(updated.id) ? updated : res))
      );
      refreshRooms();
      showNotification(`[PATCH ${API_ENDPOINTS.RESERVATION_STATUS(resId)}] Status zmieniony na: ${updated.status}`);
      return { success: true, reservation: updated };
    } catch (error) {
      showNotification(`Nie udało się zmienić statusu: ${error.message}`, 'info');
      return { success: false, error: error.message };
    }
  };

  // Edycja danych rezerwacji i klienta (PUT/PATCH /api/reservations/:id/)
  const updateReservationDetails = async (resId, updatedFields) => {
    try {
      const updated = await apiRequest(API_ENDPOINTS.RESERVATION_DETAIL(resId), {
        method: 'PATCH',
        body: JSON.stringify(updatedFields)
      });
      setReservations(prev =>
        prev.map(res => (Number(res.id) === Number(updated.id) ? updated : res))
      );
      refreshRooms();
      showNotification(`[PUT ${API_ENDPOINTS.RESERVATION_DETAIL(resId)}] Zaktualizowano dane rezerwacji ${updated.numerPotwierdzenia}`);
      return { success: true, reservation: updated };
    } catch (error) {
      return { success: false, error: error.message };
    }
  };

  // Anuluje wskazaną rezerwację (backend zwraca środki, jeśli rezerwacja była opłacona)
  const cancelReservation = (resId) => {
    return updateReservationStatus(resId, 'ANULOWANA');
  };

  // --- ZARZĄDZANIE POKOJAMI I KATEGORIAMI (CRUD Managera) ---
  const addRoom = async (roomData) => {
    try {
      const created = await apiRequest(API_ENDPOINTS.ROOMS_LIST, {
        method: 'POST',
        body: JSON.stringify(roomData)
      });
      await refreshRooms();
      showNotification(`[POST ${API_ENDPOINTS.ROOMS_LIST}] Dodano nowy pokój: ${created.nazwa}`);
      return created;
    } catch (error) {
      showNotification(`Nie udało się dodać pokoju: ${error.message}`, 'info');
      return null;
    }
  };

  const updateRoom = async (roomId, updatedFields) => {
    try {
      const updated = await apiRequest(API_ENDPOINTS.ROOM_DETAIL(roomId), {
        method: 'PATCH',
        body: JSON.stringify(updatedFields)
      });
      setRooms(prev => prev.map(room => (Number(room.id) === Number(updated.id) ? updated : room)));
      showNotification(`[PATCH ${API_ENDPOINTS.ROOM_DETAIL(roomId)}] Zapisano zmiany w konfiguracji pokoju.`);
      return updated;
    } catch (error) {
      showNotification(`Nie udało się zapisać pokoju: ${error.message}`, 'info');
      return null;
    }
  };

  const deleteRoom = async (roomId) => {
    try {
      await apiRequest(API_ENDPOINTS.ROOM_DETAIL(roomId), { method: 'DELETE' });
      setRooms(prev => prev.filter(room => Number(room.id) !== Number(roomId)));
      showNotification(`[DELETE ${API_ENDPOINTS.ROOM_DETAIL(roomId)}] Usunięto pokój z katalogu.`, 'info');
      return true;
    } catch (error) {
      showNotification(`Nie udało się usunąć pokoju: ${error.message}`, 'info');
      return false;
    }
  };

  const addCategory = async (catData) => {
    try {
      const created = await apiRequest(API_ENDPOINTS.CATEGORIES_LIST, {
        method: 'POST',
        body: JSON.stringify(catData)
      });
      setCategories(prev => [...prev, created]);
      showNotification(`[POST ${API_ENDPOINTS.CATEGORIES_LIST}] Dodano kategorię standardu: ${created.name}`);
      return created;
    } catch (error) {
      showNotification(`Nie udało się dodać kategorii: ${error.message}`, 'info');
      return null;
    }
  };

  // --- ZARZĄDZANIE PERSONELEM (CRUD Managera) ---
  const addStaff = async (member) => {
    try {
      const created = await apiRequest(API_ENDPOINTS.STAFF_LIST, {
        method: 'POST',
        body: JSON.stringify(member)
      });
      setStaff(prev => [...prev.filter(item => item.id !== created.id), created]);
      const generated = created.hasloTymczasowe ? ` Hasło tymczasowe: ${created.hasloTymczasowe}` : '';
      showNotification(`[POST ${API_ENDPOINTS.STAFF_LIST}] Utworzono konto pracownika: ${member.imie} ${member.nazwisko}.${generated}`);
      return created;
    } catch (error) {
      showNotification(`Nie udało się utworzyć konta: ${error.message}`, 'info');
      return null;
    }
  };

  const toggleStaffStatus = async (staffId) => {
    const member = staff.find(item => Number(item.id) === Number(staffId));
    if (!member) return;
    try {
      const updated = await apiRequest(API_ENDPOINTS.STAFF_DETAIL(staffId), {
        method: 'PATCH',
        body: JSON.stringify({ czyAktywny: !member.czyAktywny })
      });
      setStaff(prev => prev.map(item => (Number(item.id) === Number(updated.id) ? updated : item)));
      showNotification(`[PATCH ${API_ENDPOINTS.STAFF_DETAIL(staffId)}] Zmieniono status aktywności konta pracownika.`);
    } catch (error) {
      showNotification(`Nie udało się zmienić statusu konta: ${error.message}`, 'info');
    }
  };

  const updateStaffRole = async (staffId, newRole) => {
    try {
      const updated = await apiRequest(API_ENDPOINTS.STAFF_DETAIL(staffId), {
        method: 'PATCH',
        body: JSON.stringify({ rola: newRole })
      });
      setStaff(prev => prev.map(item => (Number(item.id) === Number(updated.id) ? updated : item)));
      showNotification(`[PATCH ${API_ENDPOINTS.STAFF_DETAIL(staffId)}] Zmieniono rolę pracownika na: ${newRole}`);
    } catch (error) {
      showNotification(`Nie udało się zmienić roli: ${error.message}`, 'info');
    }
  };

  // Pobiera wybrany dokument PDF z backendu (voucher, faktura, karta meldunkowa)
  const downloadReservationPdf = async (reservation, kind = 'voucher') => {
    if (!reservation) return;
    try {
      let endpoint = '';
      let filename = '';
      const token = reservation.platnosc?.tokenPlatnosci;
      const tokenQuery = token ? `?token=${encodeURIComponent(token)}` : '';
      if (kind === 'voucher') {
        endpoint = `${API_ENDPOINTS.RESERVATION_VOUCHER(reservation.numerPotwierdzenia)}${tokenQuery}`;
        filename = `voucher-${reservation.numerPotwierdzenia.replace('#', '')}.pdf`;
      } else if (kind === 'invoice') {
        const txId = reservation.platnosc?.idTransakcji;
        if (!txId) {
          showNotification('Brak identyfikatora transakcji dla tej rezerwacji.', 'info');
          return;
        }
        endpoint = `${API_ENDPOINTS.PAYMENT_INVOICE(txId)}${tokenQuery}`;
        filename = `potwierdzenie-${txId}.pdf`;
      } else if (kind === 'meldunek') {
        endpoint = API_ENDPOINTS.RECEPTION_CHECK_IN_CARD(reservation.id);
        filename = `karta-meldunkowa-${reservation.numerPotwierdzenia.replace('#', '')}.pdf`;
      }
      await downloadDocument(endpoint, filename);
      showNotification(`Pobrano dokument PDF (${filename}).`);
    } catch (error) {
      showNotification(`Nie udało się pobrać dokumentu: ${error.message}`, 'info');
    }
  };

  return (
    <BookingContext.Provider
      value={{
        hotelInfo: HOTEL_INFO,
        currentUser,
        currentView,
        setCurrentView,
        currentEndpoint,
        navigateTo,
        activePaymentReservation,
        initiateReservationAndRedirectToGateway,
        openPaymentGatewayForReservation,
        processPaymentWebhook,
        authModal,
        setAuthModal,
        loginUser,
        registerUser,
        logout,
        rooms,
        reservations,
        staff,
        categories,
        searchCriteria,
        setSearchCriteria,
        isRoomAvailable,
        createReservation,
        updateReservationStatus,
        updateReservationDetails,
        cancelReservation,
        addRoom,
        updateRoom,
        deleteRoom,
        addCategory,
        addStaff,
        toggleStaffStatus,
        updateStaffRole,
        reportData,
        loadReports,
        downloadReservationPdf,
        activeVoucher,
        setActiveVoucher,
        activeInvoice,
        setActiveInvoice,
        activeMeldunkowa,
        setActiveMeldunkowa,
        toast,
        showNotification,
        theme,
        toggleTheme
      }}
    >
      {children}
    </BookingContext.Provider>
  );
};

// Hook pomocniczy ułatwiający dostęp do globalnego kontekstu rezerwacji w komponentach
export const useBooking = () => useContext(BookingContext);
