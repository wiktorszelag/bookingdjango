import React, { useState, useEffect } from 'react';
import { Star, Hotel, ShieldCheck } from 'lucide-react';
import './HotelIntro.scss';

// Ekran ładowania (preloader) z animacją 5 gwiazdek i paskiem postępu przed uruchomieniem aplikacji
export const HotelIntro = ({ onComplete }) => {
  const [progress, setProgress] = useState(0);
  const [activeStar, setActiveStar] = useState(0);
  const [isFadingOut, setIsFadingOut] = useState(false);

  // Stopniowo zwiększa pasek postępu i uruchamia animację zanikania po osiągnięciu 100%
  useEffect(() => {
    const interval = setInterval(() => {
      setProgress((prev) => {
        if (prev >= 100) {
          clearInterval(interval);
          setTimeout(() => {
            setIsFadingOut(true);
            setTimeout(() => {
              if (onComplete) onComplete();
            }, 450);
          }, 220);
          return 100;
        }
        const step = Math.floor(Math.random() * 14) + 10;
        return Math.min(prev + step, 100);
      });
    }, 85);

    return () => clearInterval(interval);
  }, [onComplete]);

  // Zapala kolejne gwiazdki hotelu proporcjonalnie do postępu ładowania
  useEffect(() => {
    if (progress >= 85) setActiveStar(5);
    else if (progress >= 65) setActiveStar(4);
    else if (progress >= 45) setActiveStar(3);
    else if (progress >= 25) setActiveStar(2);
    else if (progress >= 10) setActiveStar(1);
  }, [progress]);

  return (
    <div className={`hotel-preloader ${isFadingOut ? 'hotel-preloader--fade-out' : ''}`}>
      <div className="preloader-backdrop-pattern"></div>

      <div className="preloader-card">
        {/* Hotel Crest */}
        <div className="preloader-crest">
          <div className="crest-badge">
            <Hotel size={36} strokeWidth={2.2} />
          </div>
        </div>

        {/* 5 Hotel Stars lighting up sequentially */}
        <div className="preloader-stars" aria-label="Standard 5 gwiazdek">
          {[1, 2, 3, 4, 5].map((idx) => (
            <div
              key={idx}
              className={`star-item ${activeStar >= idx ? 'star-item--lit' : ''}`}
            >
              <Star
                size={22}
                fill={activeStar >= idx ? '#ffb700' : 'rgba(255, 255, 255, 0.15)'}
                color={activeStar >= idx ? '#ffb700' : 'rgba(255, 255, 255, 0.35)'}
              />
            </div>
          ))}
        </div>

        {/* Brand Title */}
        <div className="preloader-brand">
          <span className="brand-eyebrow">System Rezerwacji Noclegów &bull; Polska</span>
          <h1 className="brand-title">
            PolskieResorty<span className="gold-dot">.pl</span>
          </h1>
          <p className="brand-subtitle">
            Hotele &bull; Apartamenty VIP &bull; Płatności Online 24/7
          </p>
        </div>

        {/* Unified Gold & White Progress Bar */}
        <div className="preloader-progress">
          <div className="progress-track">
            <div
              className="progress-fill"
              style={{ width: `${progress}%` }}
            ></div>
          </div>
          <div className="progress-meta">
            <span className="progress-status">
              <ShieldCheck size={14} />
              {progress < 45 && 'Ładowanie katalogu pokoi i cenników...'}
              {progress >= 45 && progress < 85 && 'Weryfikacja kalendarza dostępności...'}
              {progress >= 85 && 'Gotowe do rezerwacji'}
            </span>
            <span className="progress-percent">{progress}%</span>
          </div>
        </div>
      </div>
    </div>
  );
};
