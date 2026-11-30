/**
 * Warstwa komunikacji REST API (Django REST Framework + SimpleJWT + Bramka Płatnicza Webhook)
 * Zawiera wszystkie endpointy opisane w dokumentacji projektowej:
 * - Krok 1 & 2: GET /api/rooms/?check_in=...&check_out=...&guests=...&category=...
 * - Krok 3: POST /api/reservations/ (transaction.atomic(), status: OCZEKUJE_NA_PLATNOSC)
 * - Krok 4: Przekierowanie do sesji bramki płatniczej (/payment-gateway/:transactionId)
 * - Krok 5: POST /api/payments/webhook/ (Weryfikacja podpisu HMAC, status: COMPLETED / FAILED)
 * - Krok 6: Widok potwierdzenia z voucherem (/booking-confirmation/:code) oraz panele Recepcji i Managera
 */

export const API_CONFIG = {
  BASE_URL: import.meta.env.VITE_API_URL || 'http://localhost:8000/api',
  USE_BACKEND_API: false // Przełącz na true po uruchomieniu kontenera Docker z Django REST Framework
};

// Słownik wszystkich endpointów REST API systemu Booking Django
export const API_ENDPOINTS = {
  // Autoryzacja JWT (django.contrib.auth + SimpleJWT)
  AUTH_LOGIN: '/api/auth/token/',
  AUTH_REFRESH: '/api/auth/token/refresh/',
  AUTH_REGISTER: '/api/auth/register/',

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
  RESERVATION_VOUCHER: (code) => `/api/reservations/${encodeURIComponent(code)}/voucher/`,

  // Bramka płatności online i Webhooki API
  PAYMENT_CREATE_SESSION: '/api/payments/create-session/',
  PAYMENT_WEBHOOK: '/api/payments/webhook/',
  PAYMENT_INVOICE: (txId) => `/api/payments/${txId}/invoice/`,

  // Panel Recepcji
  RECEPTION_DAILY_TRAFFIC: '/api/reception/daily-traffic/',
  RECEPTION_WALK_IN: '/api/reception/walk-in/',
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

// Pomocniczy klient HTTP (Fetch wrapper z obsługą JWT, nagłówków i błędów API)
export async function apiRequest(endpoint, options = {}) {
  const url = `${API_CONFIG.BASE_URL}${endpoint}`;
  const response = await fetch(url, {
    ...options,
    headers: {
      ...TokenService.getAuthHeaders(),
      ...(options.headers || {})
    }
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || `Błąd komunikacji z API (${response.status})`);
  }

  return response.json();
}
