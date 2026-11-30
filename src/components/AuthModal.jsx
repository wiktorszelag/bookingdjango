import React, { useState, useEffect } from 'react';
import { useBooking } from '../context/BookingContext';
import {
  X,
  Lock,
  Mail,
  User,
  Phone,
  MapPin,
  Building,
  KeyRound,
  Eye,
  EyeOff,
  AlertCircle,
  CheckCircle2,
  LogIn,
  UserPlus
} from 'lucide-react';
import './AuthModal.scss';

// Okno modalne obsługujące logowanie (JWT) oraz rejestrację nowego konta klienta
export const AuthModal = () => {
  const { authModal, setAuthModal, loginUser, registerUser } = useBooking();
  const isLogin = authModal === 'login';

  const [showPassword, setShowPassword] = useState(false);

  // Stan formularza logowania
  const [loginData, setLoginData] = useState({
    email: '',
    password: ''
  });

  // Stan formularza rejestracji
  const [regData, setRegData] = useState({
    imie: '',
    nazwisko: '',
    email: '',
    telefon: '',
    adres: '',
    daneFaktury: '',
    password: '',
    confirmPassword: '',
    acceptTerms: true
  });

  const [errorMsg, setErrorMsg] = useState('');
  const [loading, setLoading] = useState(false);

  // Czyści komunikat błędu przy przełączaniu między zakładką logowania i rejestracji
  useEffect(() => {
    setErrorMsg('');
  }, [authModal]);

  if (!authModal) return null;

  // Waliduje i wysyła formularz logowania użytkownika (POST /api/auth/token/)
  const handleLoginSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg('');

    if (!loginData.email.trim() || !loginData.password.trim()) {
      setErrorMsg('Wprowadź adres e-mail (lub login) oraz hasło.');
      return;
    }

    setLoading(true);
    try {
      const result = await loginUser(loginData.email, loginData.password);
      if (!result.success) {
        setErrorMsg(result.error);
      }
    } finally {
      setLoading(false);
    }
  };

  // Waliduje wszystkie pola rejestracji (e-mail, telefon, adres, hasło, RODO) i tworzy konto klienta
  const handleRegisterSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg('');

    if (!regData.imie.trim() || !regData.nazwisko.trim()) {
      setErrorMsg('Imię oraz nazwisko są wymagane.');
      return;
    }
    if (!/\S+@\S+\.\S+/.test(regData.email)) {
      setErrorMsg('Podaj poprawny adres e-mail.');
      return;
    }
    if (regData.telefon.trim().length < 9) {
      setErrorMsg('Podaj poprawny numer telefonu (min. 9 znaków).');
      return;
    }
    if (!regData.adres.trim()) {
      setErrorMsg('Adres zamieszkania jest wymagany do karty meldunkowej.');
      return;
    }
    if (regData.password.length < 8) {
      setErrorMsg('Hasło musi składać się z co najmniej 8 znaków.');
      return;
    }
    if (regData.password !== regData.confirmPassword) {
      setErrorMsg('Wprowadzone hasła nie są identyczne.');
      return;
    }
    if (!regData.acceptTerms) {
      setErrorMsg('Wymagana jest akceptacja regulaminu oraz klauzuli RODO.');
      return;
    }

    setLoading(true);
    try {
      const res = await registerUser(regData);
      if (!res.success) {
        setErrorMsg(res.error);
      }
    } finally {
      setLoading(false);
    }
  };

  // Automatycznie uzupełnia formularz logowania danymi wybranego konta testowego
  const fillAccount = (email, password) => {
    setErrorMsg('');
    setLoginData({ email, password });
  };

  return (
    <div className="modal-overlay auth-modal-overlay" onClick={() => setAuthModal(null)}>
      <div
        className={`modal-content auth-modal ${!isLogin ? 'auth-modal--wide' : ''}`}
        onClick={(e) => e.stopPropagation()}
      >
        <button
          type="button"
          className="modal-close-btn"
          onClick={() => setAuthModal(null)}
          aria-label="Zamknij okno"
        >
          <X size={20} />
        </button>

        {/* Przełącznik zakładek: Logowanie / Rejestracja */}
        <div className="auth-tabs">
          <button
            type="button"
            className={`auth-tab ${isLogin ? 'active' : ''}`}
            onClick={() => setAuthModal('login')}
          >
            <LogIn size={16} />
            <span>Logowanie</span>
          </button>
          <button
            type="button"
            className={`auth-tab ${!isLogin ? 'active' : ''}`}
            onClick={() => setAuthModal('register')}
          >
            <UserPlus size={16} />
            <span>Rejestracja konta</span>
          </button>
        </div>

        {/* Nagłówek */}
        <div className="auth-header">
          <h2>{isLogin ? 'Zaloguj się do systemu' : 'Załóż konto klienta'}</h2>
          <p>
            {isLogin
              ? 'Wprowadź swój adres e-mail oraz hasło, aby uzyskać dostęp do panelu.'
              : 'Zarejestruj profil gościa, aby szybciej rezerwować pokoje i pobierać faktury PDF.'}
          </p>
        </div>

        {errorMsg && (
          <div className="auth-error-banner">
            <AlertCircle size={18} />
            <span>{errorMsg}</span>
          </div>
        )}

        {isLogin ? (
          /* FORMULARZ LOGOWANIA */
          <form onSubmit={handleLoginSubmit} className="auth-form">
            <div className="form-group">
              <label>Adres e-mail lub login</label>
              <div className="input-with-icon">
                <Mail size={18} className="field-icon" />
                <input
                  type="text"
                  required
                  placeholder="np. jan.kowalski@example.com"
                  value={loginData.email}
                  onChange={e => setLoginData(prev => ({ ...prev, email: e.target.value }))}
                />
              </div>
            </div>

            <div className="form-group">
              <label>Hasło</label>
              <div className="input-with-icon">
                <Lock size={18} className="field-icon" />
                <input
                  type={showPassword ? 'text' : 'password'}
                  required
                  placeholder="Wprowadź hasło"
                  value={loginData.password}
                  onChange={e => setLoginData(prev => ({ ...prev, password: e.target.value }))}
                />
                <button
                  type="button"
                  className="password-toggle-btn"
                  onClick={() => setShowPassword(prev => !prev)}
                  tabIndex={-1}
                >
                  {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                </button>
              </div>
            </div>

            <div className="auth-actions">
              <button type="submit" className="btn btn--primary btn--lg w-full" disabled={loading}>
                {loading ? 'Uwierzytelnianie JWT...' : 'Zaloguj się'}
              </button>
            </div>

            {/* Pomocnicza tabela kont predefiniowanych z dokumentacji */}
            <div className="demo-accounts-card">
              <div className="demo-accounts-card__title">
                <KeyRound size={14} />
                <span>Konta użytkowników z dokumentacji (kliknij, aby uzupełnić):</span>
              </div>
              <div className="demo-accounts-list">
                <button
                  type="button"
                  className="demo-account-row"
                  onClick={() => fillAccount('jan.kowalski@example.com', 'Haslo123!')}
                >
                  <div className="demo-role">
                    <span className="role-dot role-dot--client"></span>
                    <strong>Klient (Gość)</strong>
                  </div>
                  <code>jan.kowalski@example.com</code>
                </button>

                <button
                  type="button"
                  className="demo-account-row"
                  onClick={() => fillAccount('recepcja@tatrzanskiwidok.pl', 'Recepcja123!')}
                >
                  <div className="demo-role">
                    <span className="role-dot role-dot--staff"></span>
                    <strong>Recepcjonista</strong>
                  </div>
                  <code>recepcja@tatrzanskiwidok.pl</code>
                </button>

                <button
                  type="button"
                  className="demo-account-row"
                  onClick={() => fillAccount('manager@tatrzanskiwidok.pl', 'Manager123!')}
                >
                  <div className="demo-role">
                    <span className="role-dot role-dot--manager"></span>
                    <strong>Manager / Admin</strong>
                  </div>
                  <code>manager@tatrzanskiwidok.pl</code>
                </button>
              </div>
            </div>

            <div className="auth-footer-switch">
              Nie masz jeszcze konta?{' '}
              <button type="button" onClick={() => setAuthModal('register')}>
                Zarejestruj się teraz
              </button>
            </div>
          </form>
        ) : (
          /* FORMULARZ REJESTRACJI */
          <form onSubmit={handleRegisterSubmit} className="auth-form">
            <div className="form-grid-2">
              <div className="form-group">
                <label>Imię *</label>
                <div className="input-with-icon">
                  <User size={18} className="field-icon" />
                  <input
                    type="text"
                    required
                    placeholder="np. Piotr"
                    value={regData.imie}
                    onChange={e => setRegData(prev => ({ ...prev, imie: e.target.value }))}
                  />
                </div>
              </div>

              <div className="form-group">
                <label>Nazwisko *</label>
                <div className="input-with-icon">
                  <User size={18} className="field-icon" />
                  <input
                    type="text"
                    required
                    placeholder="np. Nowak"
                    value={regData.nazwisko}
                    onChange={e => setRegData(prev => ({ ...prev, nazwisko: e.target.value }))}
                  />
                </div>
              </div>
            </div>

            <div className="form-grid-2">
              <div className="form-group">
                <label>Adres e-mail *</label>
                <div className="input-with-icon">
                  <Mail size={18} className="field-icon" />
                  <input
                    type="email"
                    required
                    placeholder="piotr.nowak@example.com"
                    value={regData.email}
                    onChange={e => setRegData(prev => ({ ...prev, email: e.target.value }))}
                  />
                </div>
              </div>

              <div className="form-group">
                <label>Numer telefonu *</label>
                <div className="input-with-icon">
                  <Phone size={18} className="field-icon" />
                  <input
                    type="tel"
                    required
                    placeholder="+48 600 123 456"
                    value={regData.telefon}
                    onChange={e => setRegData(prev => ({ ...prev, telefon: e.target.value }))}
                  />
                </div>
              </div>
            </div>

            <div className="form-group">
              <label>Adres zamieszkania (wymagany do karty meldunkowej) *</label>
              <div className="input-with-icon">
                <MapPin size={18} className="field-icon" />
                <input
                  type="text"
                  required
                  placeholder="ul. Klonowa 14/2, 00-001 Warszawa"
                  value={regData.adres}
                  onChange={e => setRegData(prev => ({ ...prev, adres: e.target.value }))}
                />
              </div>
            </div>

            <div className="form-group">
              <label>Dane do faktury VAT (opcjonalnie nazwa firmy i NIP)</label>
              <div className="input-with-icon">
                <Building size={18} className="field-icon" />
                <input
                  type="text"
                  placeholder="Nowak Solutions Sp. z o.o., NIP: 5250001122"
                  value={regData.daneFaktury}
                  onChange={e => setRegData(prev => ({ ...prev, daneFaktury: e.target.value }))}
                />
              </div>
            </div>

            <div className="form-grid-2">
              <div className="form-group">
                <label>Hasło (min. 6 znaków) *</label>
                <div className="input-with-icon">
                  <Lock size={18} className="field-icon" />
                  <input
                    type={showPassword ? 'text' : 'password'}
                    required
                    placeholder="Min. 6 znaków"
                    value={regData.password}
                    onChange={e => setRegData(prev => ({ ...prev, password: e.target.value }))}
                  />
                </div>
              </div>

              <div className="form-group">
                <label>Powtórz hasło *</label>
                <div className="input-with-icon">
                  <Lock size={18} className="field-icon" />
                  <input
                    type={showPassword ? 'text' : 'password'}
                    required
                    placeholder="Powtórz hasło"
                    value={regData.confirmPassword}
                    onChange={e => setRegData(prev => ({ ...prev, confirmPassword: e.target.value }))}
                  />
                </div>
              </div>
            </div>

            <label className="checkbox-label">
              <input
                type="checkbox"
                checked={regData.acceptTerms}
                onChange={e => setRegData(prev => ({ ...prev, acceptTerms: e.target.checked }))}
              />
              <span>
                Akceptuję regulamin rezerwacji online oraz wyrażam zgodę na przetwarzanie danych osobowych zgodnie z RODO.
              </span>
            </label>

            <div className="auth-actions">
              <button type="submit" className="btn btn--primary btn--lg w-full" disabled={loading}>
                {loading ? 'Rejestrowanie konta...' : 'Utwórz konto i zaloguj się'}
              </button>
            </div>

            <div className="auth-footer-switch">
              Posiadasz już konto?{' '}
              <button type="button" onClick={() => setAuthModal('login')}>
                Przejdź do logowania
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
};
