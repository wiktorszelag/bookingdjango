/**
 * Warstwa komunikacji REST API (Django REST Framework + SimpleJWT + Bramka Płatnicza Webhook)
 * Zawiera wszystkie endpointy opisane w dokumentacji projektowej:
 * - Krok 1 & 2: GET /api/rooms/?check_in=...&check_out=...&guests=...&category=...
 * - Krok 3: POST /api/reservations/ (transaction.atomic(), status: OCZEKUJE_NA_PLATNOSC)
 * - Krok 4: Przekierowanie do sesji bramki płatniczej (/payment-gateway/:transactionId)
 * - Krok 5: POST /api/payments/webhook/ (Weryfikacja podpisu HMAC, status: COMPLETED / FAILED)
 * - Krok 6: Widok potwierdzenia z voucherem (/booking-confirmation/:code) oraz panele Recepcji i Managera
 */

// Adres API: domyślnie ścieżka względna "/api" (proxy Vite w trybie dev,
// nginx w kontenerze Docker). Można nadpisać zmienną VITE_API_URL.
export const API_CONFIG = {
  BASE_URL: (import.meta.env.VITE_API_URL || '').replace(/\/$/, '')
};

// Słownik wszystkich endpointów REST API systemu Booking Django
export const API_ENDPOINTS = {
  // Autoryzacja JWT (django.contrib.auth + SimpleJWT)
  AUTH_LOGIN: '/api/auth/token/',
  AUTH_REFRESH: '/api/auth/token/refresh/',
  AUTH_REGISTER: '/api/auth/register/',
  AUTH_ME: '/api/auth/me/',

  // Katalog pokoi i kategorii (Moduł publiczny & CRUD Managera)
  ROOMS_LIST: '/api/rooms/',
  ROOM_DETAIL: (id) => `/api/rooms/${id}/`,
  CATEGORIES_LIST: '/api/room-categories/',

  // Rezerwacje (Klient, Recepcjonista, Manager)
  RESERVATIONS_CREATE: '/api/reservations/',
  RESERVATIONS_MY: '/api/reservations/my/',
  RESERVATIONS_ALL: '/api/reservations/',
  RESERVATION_DETAIL: (id) => `/api/reservations/${id}/`,
  RESERVATION_STATUS: (id) => `/api/reservations/${id}/status/`,
  RESERVATION_CANCEL: (id) => `/api/reservations/${id}/cancel/`,
  RESERVATION_VOUCHER: (code) => `/api/reservations/${encodeURIComponent(code)}/voucher/`,

  // Bramka płatności online i Webhooki API
  PAYMENT_CREATE_SESSION: '/api/payments/create-session/',
  PAYMENT_SIMULATE: '/api/payments/simulate/',
  PAYMENT_WEBHOOK: '/api/payments/webhook/',
  PAYMENTS_LIST: '/api/payments/',
  PAYMENT_INVOICE: (txId) => `/api/payments/${encodeURIComponent(txId)}/invoice/`,

  // Panel Recepcji
  RECEPTION_DAILY_TRAFFIC: '/api/reception/daily-traffic/',
  RECEPTION_WALK_IN: '/api/reception/walk-in/',
  RECEPTION_CHECK_IN: (id) => `/api/reception/reservations/${id}/check-in/`,
  RECEPTION_CHECK_OUT: (id) => `/api/reception/reservations/${id}/check-out/`,
  RECEPTION_ONSITE_PAYMENT: (id) => `/api/reception/reservations/${id}/onsite-payment/`,
  RECEPTION_CHECK_IN_CARD: (id) => `/api/reception/reservations/${id}/meldunek/`,

  // Panel Managera - Personel i 5 Raportów (RaportManager)
  STAFF_LIST: '/api/staff/',
  STAFF_DETAIL: (id) => `/api/staff/${id}/`,
  REPORT_DAILY_TRAFFIC: '/api/reports/daily-traffic/',         // v_dzisiejszy_ruch_gosci
  REPORT_MONTHLY_REVENUE: '/api/reports/monthly-revenue/',     // v_miesieczne_przychody_i_oblozenie
  REPORT_OCCUPANCY_RATE: '/api/reports/occupancy-rate/',       // Occupancy Rate
  REPORT_ROOM_RANKING: '/api/reports/room-ranking/',           // COUNT, SUM, GROUP BY
  REPORT_CANCELLATIONS: '/api/reports/cancellations/'          // Utracone przychody
};

// Zarządzanie tokenami JWT (Authorization: Bearer <token>)
export const TokenService = {
  // Pobiera token dostępowy JWT z pamięci przeglądarki
  getAccessToken: () => localStorage.getItem('jwt_access_token'),
  // Pobiera token odświeżający JWT z pamięci przeglądarki
  getRefreshToken: () => localStorage.getItem('jwt_refresh_token'),
  // Zapisuje tokeny JWT po udanym logowaniu lub rejestracji
  setTokens: (access, refresh) => {
    if (access) localStorage.setItem('jwt_access_token', access);
    if (refresh) localStorage.setItem('jwt_refresh_token', refresh);
  },
  // Usuwa tokeny JWT podczas wylogowywania użytkownika
  clearTokens: () => {
    localStorage.removeItem('jwt_access_token');
    localStorage.removeItem('jwt_refresh_token');
  },
  // Buduje nagłówki HTTP z tokenem Bearer dla zapytań do chronionego API
  getAuthHeaders: () => {
    const token = localStorage.getItem('jwt_access_token');
    return {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {})
    };
  }
};

// Odświeża token dostępowy na podstawie tokenu refresh (SimpleJWT)
async function refreshAccessToken() {
  const refresh = TokenService.getRefreshToken();
  if (!refresh) return false;
  try {
    const response = await fetch(`${API_CONFIG.BASE_URL}${API_ENDPOINTS.AUTH_REFRESH}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh })
    });
    if (!response.ok) {
      TokenService.clearTokens();
      return false;
    }
    const data = await response.json();
    if (data.access) {
      TokenService.setTokens(data.access, refresh);
      return true;
    }
    return false;
  } catch {
    return false;
  }
}

// Wyciąga czytelny komunikat błędu z odpowiedzi DRF (detail lub błędy pól)
function extractErrorMessage(errorData, status) {
  if (errorData && typeof errorData.detail === 'string' && errorData.detail) {
    return errorData.detail;
  }
  if (errorData && typeof errorData === 'object') {
    const messages = [];
    const walk = (value) => {
      if (typeof value === 'string') messages.push(value);
      else if (Array.isArray(value)) value.forEach(walk);
      else if (value && typeof value === 'object') Object.values(value).forEach(walk);
    };
    walk(errorData);
    if (messages.length) return messages[0];
  }
  return `Błąd komunikacji z API (${status})`;
}

// Pomocniczy klient HTTP (Fetch wrapper z obsługą JWT, nagłówków i błędów API)
export async function apiRequest(endpoint, options = {}, allowRetry = true) {
  const url = `${API_CONFIG.BASE_URL}${endpoint}`;
  const isFormData = options.body instanceof FormData;
  const headers = {
    ...TokenService.getAuthHeaders(),
    ...(isFormData ? {} : {}),
    ...(options.headers || {})
  };
  if (isFormData) {
    delete headers['Content-Type'];
  }

  const response = await fetch(url, { ...options, headers });

  if (response.status === 401 && allowRetry && TokenService.getRefreshToken()) {
    const refreshed = await refreshAccessToken();
    if (refreshed) {
      return apiRequest(endpoint, options, false);
    }
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    const error = new Error(extractErrorMessage(errorData, response.status));
    error.status = response.status;
    error.data = errorData;
    throw error;
  }

  if (response.status === 204) return null;
  return response.json();
}

// Pobiera dokument PDF (voucher/faktura/karta meldunkowa) i zapisuje go w przeglądarce
export async function downloadDocument(endpoint, filename) {
  const response = await fetch(`${API_CONFIG.BASE_URL}${endpoint}`, {
    headers: {
      ...(TokenService.getAccessToken()
        ? { Authorization: `Bearer ${TokenService.getAccessToken()}` }
        : {})
    }
  });
  if (!response.ok) {
    throw new Error(`Nie udało się pobrać dokumentu (${response.status}).`);
  }
  const blob = await response.blob();
  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = objectUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(objectUrl);
}
