import React, { createContext, useContext, useState, useEffect } from 'react';
import {
  INITIAL_ROOMS,
  INITIAL_RESERVATIONS,
  INITIAL_STAFF,
  INITIAL_CATEGORIES,
  INITIAL_REVIEWS,
  CITIES,
  INITIAL_REGISTERED_USERS
} from '../data/mockData';
import { TokenService, API_ENDPOINTS } from '../services/api';

const BookingContext = createContext();

const STORAGE_VERSION = 'v4';

// Główny provider stanu aplikacji (rezerwacje, pokoje, użytkownicy, routing SPA, dokumenty PDF)
export const BookingProvider = ({ children }) => {
  // Jednorazowe czyszczenie przestarzałych kluczy ze starszych wersji
  useEffect(() => {
    const ver = localStorage.getItem('booking_schema_version');
    if (ver !== STORAGE_VERSION) {
      localStorage.removeItem('booking_rooms');
      localStorage.removeItem('booking_reservations');
      localStorage.removeItem('booking_staff');
      localStorage.removeItem('booking_reg_users');
      localStorage.setItem('booking_schema_version', STORAGE_VERSION);
    }
  }, []);

  // Aktualnie zalogowany użytkownik (Klient / Recepcjonista / Manager)
  const [currentUser, setCurrentUser] = useState(() => {
    try {
      const saved = localStorage.getItem(`booking_${STORAGE_VERSION}_user`);
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });

  const [registeredUsers, setRegisteredUsers] = useState(() => {
    try {
      const saved = localStorage.getItem(`booking_${STORAGE_VERSION}_reg_users`);
      return saved ? JSON.parse(saved) : INITIAL_REGISTERED_USERS;
    } catch {
      return INITIAL_REGISTERED_USERS;
    }
  });

  const [categories, setCategories] = useState(() => {
    try {
      const saved = localStorage.getItem(`booking_${STORAGE_VERSION}_categories`);
      return saved ? JSON.parse(saved) : INITIAL_CATEGORIES;
    } catch {
      return INITIAL_CATEGORIES;
    }
  });

  const [rooms, setRooms] = useState(() => {
    try {
      const saved = localStorage.getItem(`booking_${STORAGE_VERSION}_rooms`);
      if (saved) {
        const parsed = JSON.parse(saved);
        if (Array.isArray(parsed) && parsed.length > 0 && parsed[0].miejscowosc && parsed[0].ocena) {
          return parsed;
        }
      }
      return INITIAL_ROOMS;
    } catch {
      return INITIAL_ROOMS;
    }
  });

  const [reservations, setReservations] = useState(() => {
    try {
      const saved = localStorage.getItem(`booking_${STORAGE_VERSION}_reservations`);
      return saved ? JSON.parse(saved) : INITIAL_RESERVATIONS;
    } catch {
      return INITIAL_RESERVATIONS;
    }
  });

  const [staff, setStaff] = useState(() => {
    try {
      const saved = localStorage.getItem(`booking_${STORAGE_VERSION}_staff`);
      return saved ? JSON.parse(saved) : INITIAL_STAFF;
    } catch {
      return INITIAL_STAFF;
    }
  });

  const [reviews, setReviews] = useState(() => {
    try {
      const saved = localStorage.getItem(`booking_${STORAGE_VERSION}_reviews`);
      return saved ? JSON.parse(saved) : INITIAL_REVIEWS;
    } catch {
      return INITIAL_REVIEWS;
    }
  });

  // Kryteria wyszukiwania
  const [searchCriteria, setSearchCriteria] = useState({
    miejscowosc: 'Wszystkie miejscowości',
    checkIn: '2026-11-20',
    checkOut: '2026-11-23',
    guests: 2,
    categoryId: 'all'
  });

  // Aktywny widok oraz adres URL endpointu w przeglądarce
  // 'guest' (/) | 'client-panel' (/client/reservations) | 'payment-gateway' (/payment-gateway/:txId)
  // | 'booking-confirmation' (/booking-confirmation/:code) | 'receptionist' (/reception) | 'manager' (/manager)
  const [currentView, setCurrentViewState] = useState('guest');
  const [currentEndpoint, setCurrentEndpoint] = useState('/');
  const [activePaymentReservation, setActivePaymentReservation] = useState(null);

  // Nawigacja zmieniająca zarówno widok SPA jak i URL w pasku przeglądarki (History API)
  const navigateTo = (viewName, customUrl = null, paymentRes = null) => {
    const defaultUrls = {
      'guest': '/',
      'client-panel': '/client/reservations',
      'receptionist': '/reception',
      'manager': '/manager',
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
  const showNotification = (message, type = 'success') => {
    setToast({ message, type, id: Date.now() });
    setTimeout(() => {
      setToast(prev => (prev && Date.now() - prev.id >= 3800 ? null : prev));
    }, 4000);
  };

  // Synchronizacja z localStorage
  useEffect(() => {
    if (currentUser) {
      localStorage.setItem(`booking_${STORAGE_VERSION}_user`, JSON.stringify(currentUser));
    } else {
      localStorage.removeItem(`booking_${STORAGE_VERSION}_user`);
    }
  }, [currentUser]);

  useEffect(() => {
    localStorage.setItem(`booking_${STORAGE_VERSION}_reg_users`, JSON.stringify(registeredUsers));
  }, [registeredUsers]);

  useEffect(() => {
    localStorage.setItem(`booking_${STORAGE_VERSION}_categories`, JSON.stringify(categories));
  }, [categories]);

  useEffect(() => {
    localStorage.setItem(`booking_${STORAGE_VERSION}_rooms`, JSON.stringify(rooms));
  }, [rooms]);

  useEffect(() => {
    localStorage.setItem(`booking_${STORAGE_VERSION}_reservations`, JSON.stringify(reservations));
  }, [reservations]);

  useEffect(() => {
    localStorage.setItem(`booking_${STORAGE_VERSION}_staff`, JSON.stringify(staff));
  }, [staff]);

  useEffect(() => {
    localStorage.setItem(`booking_${STORAGE_VERSION}_reviews`, JSON.stringify(reviews));
  }, [reviews]);

  // --- AUTORYZACJA JWT (POST /api/auth/token/ oraz POST /api/auth/register/) ---
  // Weryfikuje dane logowania klienta lub pracownika, generuje tokeny JWT i przekierowuje do odpowiedniego panelu
  const loginUser = (identifier, password) => {
    const cleanId = identifier.trim().toLowerCase();

    const foundUser = registeredUsers.find(u => u.email.toLowerCase() === cleanId);
    const foundStaff = staff.find(
      s => s.email.toLowerCase() === cleanId || s.login.toLowerCase() === cleanId
    );

    if (foundStaff && !foundStaff.czyAktywny) {
      return {
        success: false,
        error: 'Konto tego pracownika zostało zablokowane przez Managera.'
      };
    }

    if (!foundUser && !foundStaff) {
      return {
        success: false,
        error: 'Nie znaleziono konta o podanym adresie e-mail lub loginie.'
      };
    }

    if (foundUser && foundUser.password && password !== foundUser.password) {
      return {
        success: false,
        error: 'Wprowadzone hasło jest nieprawidłowe.'
      };
    }

    const account = foundUser || foundStaff;
    const role = account.rola || 'Klient';
    const fullName = `${account.imie} ${account.nazwisko}`.trim();

    const accessPayload = {
      token_type: 'access',
      user_id: account.id,
      email: account.email,
      role,
      name: fullName,
      exp: Math.floor(Date.now() / 1000) + 3600
    };
    const accessToken = `eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.${btoa(unescape(encodeURIComponent(JSON.stringify(accessPayload))))}.django_jwt_sig`;
    const refreshToken = `eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.${btoa(unescape(encodeURIComponent(JSON.stringify({ ...accessPayload, token_type: 'refresh' }))))}.django_refresh_sig`;

    TokenService.setTokens(accessToken, refreshToken);

    const userObj = {
      id: account.id,
      email: account.email,
      login: account.login || account.email.split('@')[0],
      imie: account.imie,
      nazwisko: account.nazwisko,
      telefon: account.telefon || '+48 600 100 200',
      adres: account.adres || 'ul. Marszałkowska 10, 00-001 Warszawa',
      daneFaktury: account.daneFaktury || '',
      rola: role,
      jwtToken: accessToken
    };

    setCurrentUser(userObj);
    setAuthModal(null);

    if (role === 'Recepcjonista') {
      navigateTo('receptionist', '/reception');
      showNotification(`[POST ${API_ENDPOINTS.AUTH_LOGIN}] Zalogowano do Panelu Recepcji (${fullName})`);
    } else if (role === 'Manager') {
      navigateTo('manager', '/manager');
      showNotification(`[POST ${API_ENDPOINTS.AUTH_LOGIN}] Zalogowano do Panelu Managera (${fullName})`);
    } else {
      showNotification(`[POST ${API_ENDPOINTS.AUTH_LOGIN}] Zalogowano pomyślnie jako ${fullName}`);
    }

    return { success: true, user: userObj };
  };

  // Rejestruje nowe konto klienta, zapisuje je w stanie i automatycznie loguje użytkownika
  const registerUser = (userData) => {
    const cleanEmail = userData.email.trim().toLowerCase();
    const exists =
      registeredUsers.some(u => u.email.toLowerCase() === cleanEmail) ||
      staff.some(s => s.email.toLowerCase() === cleanEmail);

    if (exists) {
      return {
        success: false,
        error: 'Konto z tym adresem e-mail już istnieje w systemie. Przejdź do logowania.'
      };
    }

    const newUser = {
      id: Date.now(),
      email: userData.email.trim(),
      password: userData.password,
      imie: userData.imie.trim(),
      nazwisko: userData.nazwisko.trim(),
      telefon: userData.telefon.trim(),
      adres: userData.adres.trim(),
      daneFaktury: (userData.daneFaktury || '').trim(),
      rola: 'Klient',
      createdAt: new Date().toISOString()
    };

    setRegisteredUsers(prev => [...prev, newUser]);

    const accessPayload = {
      token_type: 'access',
      user_id: newUser.id,
      email: newUser.email,
      role: 'Klient',
      exp: Math.floor(Date.now() / 1000) + 3600
    };
    const accessToken = `eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.${btoa(unescape(encodeURIComponent(JSON.stringify(accessPayload))))}.django_jwt_sig`;
    TokenService.setTokens(accessToken, accessToken);

    const userObj = {
      ...newUser,
      jwtToken: accessToken
    };

    setCurrentUser(userObj);
    setAuthModal(null);
    showNotification(`[POST ${API_ENDPOINTS.AUTH_REGISTER}] Konto utworzone! Witamy, ${newUser.imie}.`);
    return { success: true, user: userObj };
  };

  // Wylogowuje użytkownika, czyści tokeny JWT i wraca do widoku publicznego
  const logout = () => {
    TokenService.clearTokens();
    setCurrentUser(null);
    navigateTo('guest', '/');
    showNotification('Wylogowano z systemu.', 'info');
  };

  // --- ALGORYTM KONTROLI DOSTĘPNOŚCI (Eliminacja Overbookingu) ---
  // Sprawdza czy pokój jest wolny w podanym przedziale dat (pomijając anulowane, odrzucone i opcjonalnie edytowaną rezerwację)
  const isRoomAvailable = (roomId, checkIn, checkOut, excludeReservationId = null) => {
    const start = new Date(checkIn);
    const end = new Date(checkOut);
    if (isNaN(start.getTime()) || isNaN(end.getTime()) || end <= start) return false;

    return !reservations.some(res => {
      if (Number(res.roomId) !== Number(roomId)) return false;
      if (excludeReservationId && Number(res.id) === Number(excludeReservationId)) return false;
      if (['ANULOWANA', 'ODRZUCONA'].includes(res.status)) return false;

      const resStart = new Date(res.dataZameldowania);
      const resEnd = new Date(res.dataWymeldowania);
      return resStart < end && resEnd > start;
    });
  };

  // --- TWORZENIE REZERWACJI ---
  // Tworzy nowy obiekt rezerwacji wraz z kodem potwierdzenia i danymi transakcji płatniczej
  const createReservation = (reservationData, options = {}) => {
    const {
      initialStatus = 'POTWIERDZONA_OPLACONA',
      paymentStatus = 'COMPLETED'
    } = options;

    const newId = Date.now();
    const randomCode = Math.floor(1000 + Math.random() * 9000);
    const numerPotwierdzenia = `#BK-2026-${randomCode}`;
    const prefix = paymentStatus === 'COMPLETED' ? 'PAY-OK' : paymentStatus === 'FAILED' ? 'PAY-ERR' : 'PAY-SES';
    const transactionId = `${prefix}-${Math.random().toString(36).substring(2, 8).toUpperCase()}`;

    const newRes = {
      id: newId,
      numerPotwierdzenia,
      roomId: Number(reservationData.roomId),
      roomNazwa: reservationData.roomNazwa,
      kategoria: reservationData.kategoria,
      miejscowosc: reservationData.miejscowosc || 'Zakopane',
      klient: reservationData.klient,
      dataZameldowania: reservationData.dataZameldowania,
      dataWymeldowania: reservationData.dataWymeldowania,
      liczbaGosci: Number(reservationData.liczbaGosci),
      kwotaCalkowita: Number(reservationData.kwotaCalkowita),
      status: initialStatus,
      uwagi: reservationData.uwagi || '',
      createdAt: new Date().toISOString(),
      platnosc: {
        idTransakcji: transactionId,
        kwota: Number(reservationData.kwotaCalkowita),
        waluta: 'PLN',
        metodaPlatnosci: reservationData.metodaPlatnosci || 'BLIK',
        status: paymentStatus,
        dataKsiegowania: paymentStatus === 'COMPLETED' ? new Date().toISOString() : null
      }
    };

    setReservations(prev => [newRes, ...prev]);
    return newRes;
  };

  // KROK 3 & 4 (Diagram Sekwencji str. 22 PDF):
  // POST /api/reservations -> tworzy rezerwację ze statusem OCZEKUJE_NA_PLATNOSC (PENDING)
  // i przekierowuje na endpoint bramki płatniczej /payment-gateway/:transactionId
  const initiateReservationAndRedirectToGateway = (reservationData) => {
    const pendingRes = createReservation(reservationData, {
      initialStatus: 'OCZEKUJE_NA_PLATNOSC',
      paymentStatus: 'PENDING'
    });

    const gatewayEndpoint = `/payment-gateway/${pendingRes.platnosc.idTransakcji}`;
    showNotification(
      `[POST ${API_ENDPOINTS.RESERVATIONS_CREATE} -> 201 Created] Przekierowanie do bramki płatniczej...`,
      'info'
    );
    navigateTo('payment-gateway', gatewayEndpoint, pendingRes);
    return pendingRes;
  };

  // Otwarcie bramki płatniczej dla istniejącej rezerwacji oczekującej na płatność
  const openPaymentGatewayForReservation = (res) => {
    const txId = res.platnosc?.idTransakcji || `PAY-SES-${res.id}`;
    navigateTo('payment-gateway', `/payment-gateway/${txId}`, res);
  };

  // KROK 5 & 6 (Diagram Sekwencji str. 22 PDF):
  // POST /api/payments/webhook/ -> odbiera status COMPLETED lub FAILED z bramki płatniczej,
  // aktualizuje status w bazie danych i przekierowuje na /booking-confirmation/:code
  const processPaymentWebhook = (resId, webhookStatus = 'COMPLETED', paymentMethod = 'BLIK') => {
    let updatedResObj = null;

    setReservations(prev =>
      prev.map(res => {
        if (res.id !== resId) return res;

        const isSuccess = webhookStatus === 'COMPLETED';
        const newStatus = isSuccess ? 'POTWIERDZONA_OPLACONA' : 'ODRZUCONA';
        const newTxId = isSuccess
          ? res.platnosc.idTransakcji.replace('PAY-SES-', 'PAY-OK-').replace('PAY-PEND-', 'PAY-OK-')
          : res.platnosc.idTransakcji.replace('PAY-SES-', 'PAY-ERR-');

        updatedResObj = {
          ...res,
          status: newStatus,
          platnosc: {
            ...res.platnosc,
            idTransakcji: newTxId,
            metodaPlatnosci: paymentMethod || res.platnosc.metodaPlatnosci,
            status: isSuccess ? 'COMPLETED' : 'FAILED',
            dataKsiegowania: isSuccess ? new Date().toISOString() : null
          }
        };

        return updatedResObj;
      })
    );

    if (updatedResObj) {
      setActivePaymentReservation(updatedResObj);
      const codeClean = updatedResObj.numerPotwierdzenia.replace('#', '');
      navigateTo('booking-confirmation', `/booking-confirmation/${codeClean}`, updatedResObj);

      if (webhookStatus === 'COMPLETED') {
        showNotification(
          `[WEBHOOK POST ${API_ENDPOINTS.PAYMENT_WEBHOOK}] Płatność COMPLETED! Rezerwacja ${updatedResObj.numerPotwierdzenia} opłacona.`
        );
      } else {
        showNotification(
          `[WEBHOOK POST ${API_ENDPOINTS.PAYMENT_WEBHOOK}] Płatność odrzucona (FAILED). Rezerwacja zmieniona na ODRZUCONA.`,
          'info'
        );
      }
    }
  };

  // Zmiana statusu rezerwacji
  const updateReservationStatus = (resId, newStatus) => {
    setReservations(prev =>
      prev.map(res => {
        if (res.id !== resId) return res;

        let updatedPlatnosc = { ...res.platnosc };
        if (newStatus === 'POTWIERDZONA_OPLACONA' && updatedPlatnosc.status !== 'COMPLETED') {
          updatedPlatnosc.status = 'COMPLETED';
          updatedPlatnosc.dataKsiegowania = new Date().toISOString();
        } else if (newStatus === 'ANULOWANA' && updatedPlatnosc.status === 'COMPLETED') {
          updatedPlatnosc.status = 'REFUNDED';
        } else if (newStatus === 'ODRZUCONA') {
          updatedPlatnosc.status = 'FAILED';
        }

        return {
          ...res,
          status: newStatus,
          platnosc: updatedPlatnosc
        };
      })
    );
    showNotification(`[PATCH ${API_ENDPOINTS.RESERVATION_STATUS(resId)}] Status zmieniony na: ${newStatus}`);
  };

  // Edycja danych rezerwacji i klienta
  const updateReservationDetails = (resId, updatedFields) => {
    const targetRes = reservations.find(r => r.id === resId);
    if (!targetRes) return { success: false, error: 'Nie znaleziono rezerwacji.' };

    const newRoomId = Number(updatedFields.roomId || targetRes.roomId);
    const newCheckIn = updatedFields.dataZameldowania || targetRes.dataZameldowania;
    const newCheckOut = updatedFields.dataWymeldowania || targetRes.dataWymeldowania;

    if (!isRoomAvailable(newRoomId, newCheckIn, newCheckOut, resId)) {
      return {
        success: false,
        error: 'Wybrany pokój jest już zarezerwowany w nowym przedziale dat (kolizja terminów).'
      };
    }

    const roomObj = rooms.find(r => r.id === newRoomId);
    const dIn = new Date(newCheckIn);
    const dOut = new Date(newCheckOut);
    const nights = Math.max(1, Math.ceil((dOut - dIn) / (1000 * 60 * 60 * 24)));
    const newTotal = roomObj ? nights * roomObj.cenaZaDobe : targetRes.kwotaCalkowita;

    setReservations(prev =>
      prev.map(res => {
        if (res.id !== resId) return res;
        return {
          ...res,
          roomId: newRoomId,
          roomNazwa: roomObj ? `${roomObj.nazwa} (Pokój ${roomObj.numerPokoju})` : res.roomNazwa,
          kategoria: roomObj ? roomObj.kategoria : res.kategoria,
          miejscowosc: roomObj ? roomObj.miejscowosc : res.miejscowosc,
          dataZameldowania: newCheckIn,
          dataWymeldowania: newCheckOut,
          liczbaGosci: Number(updatedFields.liczbaGosci ?? res.liczbaGosci),
          kwotaCalkowita: newTotal,
          uwagi: updatedFields.uwagi ?? res.uwagi,
          klient: {
            ...res.klient,
            ...(updatedFields.klient || {})
          },
          platnosc: {
            ...res.platnosc,
            kwota: newTotal
          }
        };
      })
    );

    showNotification(`[PUT ${API_ENDPOINTS.RESERVATION_DETAIL(resId)}] Zaktualizowano dane rezerwacji ${targetRes.numerPotwierdzenia}`);
    return { success: true };
  };

  // Anuluje wskazaną rezerwację i aktualizuje status płatności na REFUNDED jeśli była opłacona
  const cancelReservation = (resId) => {
    updateReservationStatus(resId, 'ANULOWANA');
  };

  // --- ZARZĄDZANIE POKOJAMI I KATEGORIAMI (CRUD Managera) ---
  // Dodaje nowy pokój do katalogu obiektów
  const addRoom = (roomData) => {
    const newId = Number(roomData.numerPokoju) || Date.now();
    const newRoom = {
      ...roomData,
      id: newId,
      cenaZaDobe: Number(roomData.cenaZaDobe),
      pojemnosc: Number(roomData.pojemnosc),
      ocena: 5.0,
      liczbaOpinii: 1,
      galeria: [roomData.zdjecie]
    };
    setRooms(prev => [...prev, newRoom]);
    showNotification(`[POST ${API_ENDPOINTS.ROOMS_LIST}] Dodano nowy pokój: ${newRoom.nazwa}`);
  };

  // Aktualizuje parametry istniejącego pokoju (cena, status aktywności, opis itp.)
  const updateRoom = (roomId, updatedFields) => {
    setRooms(prev =>
      prev.map(r => (r.id === roomId ? { ...r, ...updatedFields } : r))
    );
    showNotification(`[PATCH ${API_ENDPOINTS.ROOM_DETAIL(roomId)}] Zapisano zmiany w konfiguracji pokoju.`);
  };

  // Usuwa pokój z katalogu na podstawie identyfikatora
  const deleteRoom = (roomId) => {
    setRooms(prev => prev.filter(r => r.id !== roomId));
    showNotification(`[DELETE ${API_ENDPOINTS.ROOM_DETAIL(roomId)}] Usunięto pokój z katalogu.`, 'info');
  };

  // Dodaje nową kategorię standardu pokoju (np. VIP, Apartament)
  const addCategory = (catData) => {
    const newCat = {
      id: Date.now(),
      name: catData.name,
      description: catData.description
    };
    setCategories(prev => [...prev, newCat]);
    showNotification(`[POST ${API_ENDPOINTS.CATEGORIES_LIST}] Dodano kategorię standardu: ${newCat.name}`);
  };

  // --- ZARZĄDZANIE PERSONELEM (CRUD Managera) ---
  // Tworzy nowe konto pracownika (Recepcjonista / Manager) z domyślnym statusem aktywnym
  const addStaff = (member) => {
    const newMember = {
      ...member,
      id: Date.now(),
      czyAktywny: true
    };
    setStaff(prev => [...prev, newMember]);
    showNotification(`[POST ${API_ENDPOINTS.STAFF_LIST}] Utworzono konto pracownika: ${member.imie} ${member.nazwisko}`);
  };

  // Przełącza blokadę konta pracownika (aktywne / zablokowane)
  const toggleStaffStatus = (staffId) => {
    setStaff(prev =>
      prev.map(s => (s.id === staffId ? { ...s, czyAktywny: !s.czyAktywny } : s))
    );
    showNotification(`[PATCH ${API_ENDPOINTS.STAFF_DETAIL(staffId)}] Zmieniono status aktywności konta pracownika.`);
  };

  // Zmienia rolę uprawnień wybranego pracownika
  const updateStaffRole = (staffId, newRole) => {
    setStaff(prev =>
      prev.map(s => (s.id === staffId ? { ...s, rola: newRole } : s))
    );
    showNotification(`[PATCH ${API_ENDPOINTS.STAFF_DETAIL(staffId)}] Zmieniono rolę pracownika na: ${newRole}`);
  };

  return (
    <BookingContext.Provider
      value={{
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
        reviews,
        cities: CITIES,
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
