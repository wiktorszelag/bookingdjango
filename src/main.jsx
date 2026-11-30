import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import { BookingProvider } from './context/BookingContext';
import './styles/_global.scss';
import './App.scss';

// Punkt wejścia aplikacji: montuje drzewo React w #root i udostępnia globalny kontekst rezerwacji
ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BookingProvider>
      <App />
    </BookingProvider>
  </React.StrictMode>
);
