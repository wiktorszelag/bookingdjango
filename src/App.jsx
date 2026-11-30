import React, { useState } from 'react';
import { useBooking } from './context/BookingContext';
import { Navbar } from './components/Navbar';
import { GuestView } from './components/GuestView';
import { ReceptionistView } from './components/ReceptionistView';
import { ManagerView } from './components/ManagerView';
import { PaymentGatewayView } from './components/PaymentGatewayView';
import { DocumentsModal } from './components/DocumentsModal';
import { AuthModal } from './components/AuthModal';
import { HotelIntro } from './components/HotelIntro';
import { CheckCircle2, Info } from 'lucide-react';

// Główny komponent aplikacji SPA spinający routing widoków, nawigację, stopkę oraz modale
export const App = () => {
  const { currentView, toast } = useBooking();
  const [isLoading, setIsLoading] = useState(true);

  return (
    <div className="app-layout">
      {/* Spójny kolorystycznie ekran ładowania hotelu (5 gwiazdek) */}
      {isLoading && <HotelIntro onComplete={() => setIsLoading(false)} />}

      {/* Powiadomienie systemowe (Toast z informacją o wywołanym endpoincie REST API) */}
      {toast && (
        <div className={`system-toast system-toast--${toast.type}`}>
          {toast.type === 'info' ? <Info size={18} /> : <CheckCircle2 size={18} />}
          <span>{toast.message}</span>
        </div>
      )}

      {/* Górny pasek nawigacji */}
      <Navbar />

      {/* Główny obszar widoku z routingiem endpointów SPA */}
      <main className="app-main">
        {(currentView === 'guest' || currentView === 'client-panel') && <GuestView />}
        {(currentView === 'payment-gateway' || currentView === 'booking-confirmation') && <PaymentGatewayView />}
        {currentView === 'receptionist' && <ReceptionistView />}
        {currentView === 'manager' && <ManagerView />}
      </main>

      {/* Stopka systemowa */}
      <footer className="app-footer no-print">
        <div className="container footer-inner">
          <div className="footer-col-main">
            <strong>PolskieResorty.pl &bull; System Rezerwacji Noclegów i Obiektów z Płatnościami Online</strong>
            <p>
              Architektura trójwarstwowa: React (Vite) + SASS/SCSS | Backend API: Python / Django REST Framework + SimpleJWT | Baza danych: PostgreSQL 16.
            </p>
            <p className="footer-author">Opracował: Bartłomiej Gruszczyński</p>
          </div>
          <div className="footer-col-meta">
            <span className="meta-badge">Kontrola Overbookingu 24/7</span>
            <span className="meta-badge">Bramka Płatności BLIK / PayU / Stripe</span>
            <span className="meta-badge">Autoryzacja JWT &amp; RODO / PCI-DSS</span>
          </div>
        </div>
      </footer>

      {/* Modale Dokumentów PDF oraz Logowania/Rejestracji */}
      <DocumentsModal />
      <AuthModal />
    </div>
  );
};

export default App;
