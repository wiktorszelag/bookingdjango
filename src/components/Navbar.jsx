import React from 'react';
import { useBooking } from '../context/BookingContext';
import {
  Hotel,
  ShieldCheck,
  Calendar,
  LogOut,
  LogIn,
  UserPlus,
  Compass,
  BookOpenCheck,
  Sun,
  Moon
} from 'lucide-react';
import './Navbar.scss';

// Górny pasek nawigacji obsługujący przełączanie widoków, kontrolę dostępu ról oraz profil zalogowanego użytkownika
export const Navbar = () => {
  const {
    currentUser,
    currentView,
    setCurrentView,
    setAuthModal,
    logout,
    reservations,
    theme,
    toggleTheme
  } = useBooking();

  // Liczba rezerwacji dla aktualnego klienta
  const clientResCount = currentUser && currentUser.rola === 'Klient'
    ? reservations.filter(r => r.klient.email.toLowerCase() === currentUser.email.toLowerCase()).length
    : reservations.length;

  return (
    <header className="navbar">
      <div className="container navbar__inner">
        {/* Marka / Logo */}
        <div className="navbar__brand" onClick={() => setCurrentView('guest')}>
          <div className="navbar__logo">
            <Hotel size={22} strokeWidth={2.3} />
          </div>
          <div className="navbar__titles">
            <span className="navbar__name">
              PolskieResorty<span className="accent">.pl</span>
            </span>
            <span className="navbar__tagline">
              System Rezerwacji Noclegów &amp; Płatności Online
            </span>
          </div>
        </div>

        {/* Główna nawigacja */}
        <nav className="navbar__navigation" aria-label="Główna nawigacja">
          <button
            type="button"
            className={`nav-link ${currentView === 'guest' ? 'active' : ''}`}
            onClick={() => setCurrentView('guest')}
          >
            <Compass size={16} />
            <span>Oferty Noclegów</span>
          </button>

          <button
            type="button"
            className={`nav-link ${currentView === 'client-panel' ? 'active' : ''}`}
            onClick={() => setCurrentView('client-panel')}
          >
            <BookOpenCheck size={16} />
            <span>{currentUser?.rola === 'Klient' ? 'Panel Klienta' : 'Moje Rezerwacje'}</span>
            <span className="nav-count">{clientResCount}</span>
          </button>

          <button
            type="button"
            className={`nav-link ${currentView === 'receptionist' ? 'active' : ''}`}
            onClick={() => {
              if (!currentUser || (currentUser.rola !== 'Recepcjonista' && currentUser.rola !== 'Manager')) {
                setAuthModal('login');
              } else {
                setCurrentView('receptionist');
              }
            }}
          >
            <Calendar size={16} />
            <span>Panel Recepcji</span>
            {(currentUser?.rola === 'Recepcjonista' || currentUser?.rola === 'Manager') && (
              <span className="tab-pill">Staff</span>
            )}
          </button>

          <button
            type="button"
            className={`nav-link ${currentView === 'manager' ? 'active' : ''}`}
            onClick={() => {
              if (!currentUser || currentUser.rola !== 'Manager') {
                setAuthModal('login');
              } else {
                setCurrentView('manager');
              }
            }}
          >
            <ShieldCheck size={16} />
            <span>Panel Managera</span>
            {currentUser?.rola === 'Manager' && <span className="tab-pill">Admin</span>}
          </button>
        </nav>

        {/* Strefa konta użytkownika (Przełącznik motywu + Logowanie / Rejestracja / Profil JWT) */}
        <div className="navbar__user-area">
          <button
            type="button"
            className="theme-toggle-btn"
            onClick={toggleTheme}
            title={theme === 'dark' ? 'Przełącz na tryb jasny' : 'Przełącz na tryb ciemny'}
            aria-label={theme === 'dark' ? 'Przełącz na tryb jasny' : 'Przełącz na tryb ciemny'}
          >
            {theme === 'dark' ? <Sun size={17} /> : <Moon size={17} />}
          </button>

          {currentUser ? (
            <div className="user-dropdown">
              <div className="user-profile">
                <div className="user-avatar">
                  {currentUser.imie ? currentUser.imie[0].toUpperCase() : 'U'}
                </div>
                <div className="user-meta">
                  <span className="user-name">
                    {currentUser.imie} {currentUser.nazwisko}
                  </span>
                  <div className="user-role-tag">
                    <span className="jwt-badge">JWT</span>
                    <span className="role-text">{currentUser.rola}</span>
                  </div>
                </div>
              </div>

              <button
                type="button"
                className="btn-icon-logout"
                title="Wyloguj się z konta"
                onClick={logout}
              >
                <LogOut size={16} />
                <span className="logout-lbl">Wyloguj</span>
              </button>
            </div>
          ) : (
            <div className="auth-buttons">
              <button
                type="button"
                className="nav-auth-btn nav-auth-btn--register"
                onClick={() => setAuthModal('register')}
              >
                <UserPlus size={15} />
                <span>Zarejestruj się</span>
              </button>
              <button
                type="button"
                className="nav-auth-btn nav-auth-btn--login"
                onClick={() => setAuthModal('login')}
              >
                <LogIn size={15} />
                <span>Zaloguj się</span>
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
};
