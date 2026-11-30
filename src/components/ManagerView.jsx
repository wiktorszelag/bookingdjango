import React, { useState, useEffect } from 'react';
import { useBooking } from '../context/BookingContext';
import {
  BarChart3,
  BedDouble,
  Users,
  CreditCard,
  Plus,
  Trash2,
  Edit2,
  X,
  AlertOctagon,
  Printer,
  Receipt,
  CheckCircle2,
  Layers
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  PieChart,
  Pie,
  Cell,
  CartesianGrid
} from 'recharts';
import './ManagerView.scss';

const CHART_COLORS = ['#006ce4', '#0d9488', '#f59e0b', '#6366f1', '#ec4899'];

// Panel Managera: 5 raportów systemowych, zarządzanie pokojami i kategoriami (CRUD), personelem oraz płatnościami
export const ManagerView = () => {
  const {
    rooms,
    reservations,
    staff,
    categories,
    addRoom,
    updateRoom,
    deleteRoom,
    addCategory,
    addStaff,
    toggleStaffStatus,
    updateStaffRole,
    updateReservationStatus,
    setActiveInvoice,
    setActiveVoucher,
    reportData,
    loadReports
  } = useBooking();

  const [activeTab, setActiveTab] = useState('reports'); // 'reports' | 'rooms' | 'staff' | 'payments'
  const [activeReportIndex, setActiveReportIndex] = useState(1); // 1 do 5 (zgodnie z PDF)
  const [reportDate, setReportDate] = useState(() => {
    const now = new Date();
    return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  });
  const [reportMonth, setReportMonth] = useState(() => {
    const now = new Date();
    return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 7);
  });

  // Modal Pokoju (Dodawanie / Edycja) — pola zgodne z tabelą rooms w ERD
  const [showRoomModal, setShowRoomModal] = useState(false);
  const [editingRoom, setEditingRoom] = useState(null);
  const [roomFormData, setRoomFormData] = useState({
    numerPokoju: '',
    nazwa: '',
    categoryId: 1,
    kategoria: 'Standard',
    pojemnosc: 2,
    cenaZaDobe: 250,
    udogodnienia: 'Wi-Fi, Klimatyzacja, TV Smart, Łazienka',
    czyAktywny: true,
    opis: '',
    zdjecie: 'https://images.unsplash.com/photo-1590490360182-c33d57733427?auto=format&fit=crop&w=1000&q=80'
  });

  // Modal Kategorii
  const [showCategoryModal, setShowCategoryModal] = useState(false);
  const [categoryFormData, setCategoryFormData] = useState({
    name: '',
    description: ''
  });

  // Modal Pracownika
  const [showStaffModal, setShowStaffModal] = useState(false);
  const [staffFormData, setStaffFormData] = useState({
    login: '',
    imie: '',
    nazwisko: '',
    email: '',
    rola: 'Recepcjonista',
    password: ''
  });

  // --- WYLICZENIA DO 5 RAPORTÓW SYSTEMOWYCH (Rozdział 1.4 oraz 4 PDF) ---
  // Dane pobierane są z REST API Django (agregacje PostgreSQL). Poniższe
  // wyliczenia lokalne stanowią wyłącznie awaryjne dane do pierwszego renderu.
  useEffect(() => {
    loadReports({ date: reportDate, month: reportMonth });
  }, [loadReports, reportDate, reportMonth, reservations.length, rooms.length]);

  const serverDaily = reportData?.daily;
  const serverMonthly = reportData?.monthly;
  const serverOccupancy = reportData?.occupancy;
  const serverRanking = reportData?.ranking;
  const serverCancellations = reportData?.cancellations;

  // 1. Dzienny raport przyjazdów i wyjazdów (v_dzisiejszy_ruch_gosci)
  const localDailyReportIn = reservations.filter(
    r => r.dataZameldowania === reportDate && !['ANULOWANA', 'ODRZUCONA'].includes(r.status)
  );
  const localDailyReportOut = reservations.filter(
    r => r.dataWymeldowania === reportDate && !['ANULOWANA', 'ODRZUCONA'].includes(r.status)
  );
  const dailyReportIn = Array.isArray(serverDaily?.check_ins)
    ? serverDaily.check_ins
    : localDailyReportIn;
  const dailyReportOut = Array.isArray(serverDaily?.check_outs)
    ? serverDaily.check_outs
    : localDailyReportOut;

  // 2. Miesięczny raport przychodów i płatności online (v_miesieczne_przychody_i_oblozenie)
  const completedPayments = reservations.filter(
    r => r.platnosc && r.platnosc.status === 'COMPLETED'
  );
  const localTotalRevenue = completedPayments.reduce((acc, curr) => acc + curr.kwotaCalkowita, 0);

  const revenueByMethod = completedPayments.reduce((acc, curr) => {
    const m = curr.platnosc.metodaPlatnosci || 'Inna';
    acc[m] = (acc[m] || 0) + curr.kwotaCalkowita;
    return acc;
  }, {});

  const revenueByCategory = completedPayments.reduce((acc, curr) => {
    const cat = curr.kategoria || 'Standard';
    acc[cat] = (acc[cat] || 0) + curr.kwotaCalkowita;
    return acc;
  }, {});

  // Dane sformatowane dla wykresów Recharts w Panelu Managera
  const localMethodChartData = Object.entries(revenueByMethod).map(([name, value]) => ({ name, value }));
  const localCategoryChartData = Object.entries(revenueByCategory).map(([name, value]) => ({ name, value }));
  const methodChartData =
    Array.isArray(serverMonthly?.by_method) && serverMonthly.by_method.length > 0
      ? serverMonthly.by_method
      : localMethodChartData;
  const categoryChartData =
    Array.isArray(serverMonthly?.by_category) && serverMonthly.by_category.length > 0
      ? serverMonthly.by_category
      : localCategoryChartData;
  const totalRevenue =
    typeof serverMonthly?.net_revenue === 'number' ? serverMonthly.net_revenue : localTotalRevenue;
  const paidReservationsCount =
    typeof serverMonthly?.completed_count === 'number'
      ? serverMonthly.completed_count
      : completedPayments.length;
  const avgTransaction =
    typeof serverMonthly?.avg_transaction === 'number'
      ? serverMonthly.avg_transaction
      : paidReservationsCount > 0
        ? Math.round(totalRevenue / paidReservationsCount)
        : 0;

  // 3. Raport obłożenia bazy noclegowej (Occupancy Rate)
  const activeRooms = rooms.filter(r => r.czyAktywny);
  const localActiveRoomsCount = activeRooms.length;
  const localOccupiedRoomsToday = reservations.filter(r => {
    if (['ANULOWANA', 'ODRZUCONA'].includes(r.status)) return false;
    const s = new Date(r.dataZameldowania);
    const e = new Date(r.dataWymeldowania);
    const t = new Date(reportDate);
    return t >= s && t < e;
  }).length;
  const activeRoomsCount =
    typeof serverOccupancy?.active_rooms_count === 'number'
      ? serverOccupancy.active_rooms_count
      : localActiveRoomsCount;
  const occupiedRoomsToday =
    typeof serverOccupancy?.occupied_rooms_today === 'number'
      ? serverOccupancy.occupied_rooms_today
      : localOccupiedRoomsToday;
  const localOccupancyRate =
    activeRoomsCount > 0 ? Math.min(100, Math.round((occupiedRoomsToday / activeRoomsCount) * 100)) : 0;
  const occupancyRate =
    typeof serverOccupancy?.occupancy_rate === 'number'
      ? serverOccupancy.occupancy_rate
      : localOccupancyRate;
  const localOccupancyChartData = [
    { name: 'Zajęte', value: occupiedRoomsToday },
    { name: 'Wolne', value: Math.max(0, activeRoomsCount - occupiedRoomsToday) }
  ];
  const occupancyChartData = Array.isArray(serverOccupancy?.chart_data) && serverOccupancy.chart_data.length > 0
    ? serverOccupancy.chart_data
    : localOccupancyChartData;

  // Łączna liczba zarezerwowanych osobodni
  const localTotalGuestNights = reservations
    .filter(r => !['ANULOWANA', 'ODRZUCONA'].includes(r.status))
    .reduce((acc, r) => {
      const nights = Math.max(
        1,
        Math.ceil((new Date(r.dataWymeldowania) - new Date(r.dataZameldowania)) / (1000 * 60 * 60 * 24))
      );
      return acc + nights * (r.liczbaGosci || 1);
    }, 0);
  const totalGuestNights =
    typeof serverOccupancy?.total_guest_nights === 'number'
      ? serverOccupancy.total_guest_nights
      : localTotalGuestNights;

  // 4. Ranking popularności pokoi i standardów (COUNT, SUM, AVG, GROUP BY)
  const localRoomStats = rooms
    .map(room => {
      const roomRes = reservations.filter(
        r => Number(r.roomId) === Number(room.id) && !['ANULOWANA', 'ODRZUCONA'].includes(r.status)
      );
      const totalEarnings = roomRes.reduce((sum, res) => sum + res.kwotaCalkowita, 0);
      const totalNights = roomRes.reduce((sum, res) => {
        const n = Math.max(
          1,
          Math.ceil((new Date(res.dataWymeldowania) - new Date(res.dataZameldowania)) / (1000 * 60 * 60 * 24))
        );
        return sum + n;
      }, 0);
      const avgStay = roomRes.length > 0 ? (totalNights / roomRes.length).toFixed(1) : '0.0';

      return {
        ...room,
        reservationCount: roomRes.length,
        totalNights,
        avgStay,
        totalEarnings
      };
    })
    .sort((a, b) => b.totalEarnings - a.totalEarnings || b.reservationCount - a.reservationCount);
  const roomStats =
    Array.isArray(serverRanking?.rooms) && serverRanking.rooms.length > 0
      ? serverRanking.rooms
      : localRoomStats;

  // 5. Raport anulowanych rezerwacji i nieudanych transakcji
  const localCanceledReservations = reservations.filter(
    r => r.status === 'ANULOWANA' || r.status === 'ODRZUCONA' || r.platnosc?.status === 'FAILED'
  );
  const localLostRevenue = localCanceledReservations.reduce((acc, curr) => acc + curr.kwotaCalkowita, 0);
  const canceledReservations = Array.isArray(serverCancellations?.rows)
    ? serverCancellations.rows
    : localCanceledReservations;
  const lostRevenue =
    typeof serverCancellations?.lost_revenue === 'number'
      ? serverCancellations.lost_revenue
      : localLostRevenue;

  // Obsługa CRUD Pokoi
  // Otwiera modal dodawania nowego pokoju lub edycji istniejącego
  const handleOpenRoomModal = (room = null) => {
    if (room) {
      setEditingRoom(room);
      setRoomFormData({
        numerPokoju: room.numerPokoju,
        nazwa: room.nazwa,
        categoryId: room.categoryId || 1,
        kategoria: room.kategoria || 'Standard',
        pojemnosc: room.pojemnosc,
        cenaZaDobe: room.cenaZaDobe,
        udogodnienia: Array.isArray(room.udogodnienia) ? room.udogodnienia.join(', ') : '',
        czyAktywny: room.czyAktywny,
        opis: room.opis,
        zdjecie: room.zdjecie
      });
    } else {
      setEditingRoom(null);
      setRoomFormData({
        numerPokoju: `${Math.floor(403 + Math.random() * 90)}`,
        nazwa: '',
        categoryId: 1,
        kategoria: 'Standard',
        pojemnosc: 2,
        cenaZaDobe: 280,
        udogodnienia: 'Wi-Fi, Klimatyzacja, TV Smart, Balkon',
        czyAktywny: true,
        opis: '',
        zdjecie: 'https://images.unsplash.com/photo-1590490360182-c33d57733427?auto=format&fit=crop&w=1000&q=80'
      });
    }
    setShowRoomModal(true);
  };

  // Zapisuje nowy lub zaktualizowany pokój po konwersji typów liczbowych i listy udogodnień
  const handleSaveRoom = (e) => {
    e.preventDefault();
    const cat = categories.find(c => Number(c.id) === Number(roomFormData.categoryId));
    const payload = {
      ...roomFormData,
      categoryId: Number(roomFormData.categoryId),
      kategoria: cat ? cat.name : 'Standard',
      pojemnosc: Number(roomFormData.pojemnosc),
      cenaZaDobe: Number(roomFormData.cenaZaDobe),
      udogodnienia: roomFormData.udogodnienia
        .split(',')
        .map(s => s.trim())
        .filter(Boolean)
    };

    if (editingRoom) {
      updateRoom(editingRoom.id, payload);
    } else {
      addRoom(payload);
    }
    setShowRoomModal(false);
  };

  // Dodaje nową kategorię standardu pokoju i zamyka modal
  const handleSaveCategory = (e) => {
    e.preventDefault();
    if (!categoryFormData.name.trim()) return;
    addCategory(categoryFormData);
    setCategoryFormData({ name: '', description: '' });
    setShowCategoryModal(false);
  };

  // Zapisuje nowe konto pracownika i resetuje formularz
  const handleSaveStaff = async (e) => {
    e.preventDefault();
    const created = await addStaff(staffFormData);
    if (!created) return;
    setShowStaffModal(false);
    setStaffFormData({
      login: '',
      imie: '',
      nazwisko: '',
      email: '',
      rola: 'Recepcjonista',
      password: ''
    });
  };

  return (
    <div className="manager-view container">
      {/* Nagłówek Panelu Managera */}
      <div className="panel-header">
        <div>
          <span className="panel-badge panel-badge--manager">
            Moduł Zarządzania (Rola: Manager / Administrator)
          </span>
          <h2>Panel Zarządzania Obiektem i Analityki Finansowej</h2>
          <p>
            Konfiguracja katalogu pokoi i cenników (CRUD), uprawnienia pracowników oraz generator 5 raportów systemowych.
          </p>
        </div>

        <div className="summary-pills">
          <div className="stat-pill">
            <span className="stat-pill__label">Przychód z płatności online</span>
            <span className="stat-pill__val">{totalRevenue.toLocaleString('pl-PL')} PLN</span>
          </div>
          <div className="stat-pill">
            <span className="stat-pill__label">Obłożenie ({reportDate})</span>
            <span className="stat-pill__val">{occupancyRate}%</span>
          </div>
          <div className="stat-pill">
            <span className="stat-pill__label">Zarezerwowane osobodoby</span>
            <span className="stat-pill__val">{totalGuestNights}</span>
          </div>
        </div>
      </div>

      {/* Główne zakładki Managera */}
      <div className="manager-tabs">
        <button
          type="button"
          className={`tab-btn ${activeTab === 'reports' ? 'active' : ''}`}
          onClick={() => setActiveTab('reports')}
        >
          <BarChart3 size={17} />
          <span>Moduł 5 Raportów i Statystyk (RaportManager)</span>
        </button>
        <button
          type="button"
          className={`tab-btn ${activeTab === 'rooms' ? 'active' : ''}`}
          onClick={() => setActiveTab('rooms')}
        >
          <BedDouble size={17} />
          <span>Katalog Pokoi, Standardy i Cenniki (CRUD) ({rooms.length})</span>
        </button>
        <button
          type="button"
          className={`tab-btn ${activeTab === 'staff' ? 'active' : ''}`}
          onClick={() => setActiveTab('staff')}
        >
          <Users size={17} />
          <span>Konta Pracowników i Uprawnienia ({staff.length})</span>
        </button>
        <button
          type="button"
          className={`tab-btn ${activeTab === 'payments' ? 'active' : ''}`}
          onClick={() => setActiveTab('payments')}
        >
          <CreditCard size={17} />
          <span>Rejestr Transakcji i Webhooków API ({reservations.length})</span>
        </button>
      </div>

      {/* ZAKŁADKA 1: 5 RAPORTÓW SYSTEMOWYCH */}
      {activeTab === 'reports' && (
        <div className="reports-section">
          <div className="report-picker-bar">
            <div className="report-picker">
              <button
                type="button"
                className={`report-btn ${activeReportIndex === 1 ? 'active' : ''}`}
                onClick={() => setActiveReportIndex(1)}
              >
                1. Dzienny ruch gości
              </button>
              <button
                type="button"
                className={`report-btn ${activeReportIndex === 2 ? 'active' : ''}`}
                onClick={() => setActiveReportIndex(2)}
              >
                2. Miesięczne przychody online
              </button>
              <button
                type="button"
                className={`report-btn ${activeReportIndex === 3 ? 'active' : ''}`}
                onClick={() => setActiveReportIndex(3)}
              >
                3. Obłożenie bazy (Occupancy Rate)
              </button>
              <button
                type="button"
                className={`report-btn ${activeReportIndex === 4 ? 'active' : ''}`}
                onClick={() => setActiveReportIndex(4)}
              >
                4. Ranking popularności pokoi
              </button>
              <button
                type="button"
                className={`report-btn ${activeReportIndex === 5 ? 'active' : ''}`}
                onClick={() => setActiveReportIndex(5)}
              >
                5. Anulowania i utracone przychody
              </button>
            </div>

            <button
              type="button"
              className="btn btn--secondary btn--sm"
              onClick={() => window.print()}
            >
              <Printer size={15} /> Drukuj / Eksportuj raport PDF
            </button>
          </div>

          <div className="report-display-card">
            {/* RAPORT 1: Dzienny raport przyjazdów i wyjazdów */}
            {activeReportIndex === 1 && (
              <div>
                <div className="report-header">
                  <div>
                    <h3>Raport 1: Dzienny raport przyjazdów i wyjazdów (Check-in &amp; Check-out)</h3>
                    <span className="rep-date">
                      Perspektywa SQL: <code>v_dzisiejszy_ruch_gosci</code> &bull; Odbiorcy: Manager, Recepcjonista
                    </span>
                  </div>
                  <div className="report-date-control">
                    <label>Dzień raportowy:</label>
                    <input
                      type="date"
                      value={reportDate}
                      onChange={e => setReportDate(e.target.value)}
                    />
                  </div>
                </div>

                <div className="sub-report-grid">
                  <div>
                    <h4>Rozpoczynający pobyt — Check-in ({dailyReportIn.length})</h4>
                    <table className="rep-table">
                      <thead>
                        <tr>
                          <th>Kod</th>
                          <th>Gość</th>
                          <th>Pokój</th>
                          <th>Status płatności</th>
                        </tr>
                      </thead>
                      <tbody>
                        {dailyReportIn.length === 0 ? (
                          <tr><td colSpan="4">Brak przyjazdów w dniu {reportDate}.</td></tr>
                        ) : (
                          dailyReportIn.map(r => (
                            <tr key={r.id}>
                              <td><strong>{r.numerPotwierdzenia}</strong></td>
                              <td>{r.klient.imie} {r.klient.nazwisko}</td>
                              <td>{r.roomNazwa}</td>
                              <td>
                                <span className={`badge ${r.platnosc?.status === 'COMPLETED' ? 'badge--free' : 'badge--pending'}`}>
                                  {r.platnosc?.status || 'OPŁACONA'}
                                </span>
                              </td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>

                  <div>
                    <h4>Kończący pobyt — Check-out ({dailyReportOut.length})</h4>
                    <table className="rep-table">
                      <thead>
                        <tr>
                          <th>Kod</th>
                          <th>Gość</th>
                          <th>Pokój</th>
                          <th>Status pobytu</th>
                        </tr>
                      </thead>
                      <tbody>
                        {dailyReportOut.length === 0 ? (
                          <tr><td colSpan="4">Brak wyjazdów w dniu {reportDate}.</td></tr>
                        ) : (
                          dailyReportOut.map(r => (
                            <tr key={r.id}>
                              <td><strong>{r.numerPotwierdzenia}</strong></td>
                              <td>{r.klient.imie} {r.klient.nazwisko}</td>
                              <td>{r.roomNazwa}</td>
                              <td><span className="badge badge--completed">{r.status}</span></td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}

            {/* RAPORT 2: Miesięczny raport przychodów i płatności */}
            {activeReportIndex === 2 && (
              <div>
                <div className="report-header">
                  <div>
                    <h3>Raport 2: Miesięczny raport finansowy i przychodów z płatności online</h3>
                    <span className="rep-date">
                      Perspektywa SQL: <code>v_miesieczne_przychody_i_oblozenie</code> &bull; Odbiorcy: Manager, Księgowość
                    </span>
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <label htmlFor="report-month" style={{ fontSize: '0.8rem' }}>Miesiąc:</label>
                    <input
                      id="report-month"
                      type="month"
                      value={reportMonth}
                      onChange={e => setReportMonth(e.target.value)}
                    />
                  </div>
                </div>

                <div className="stats-kpi-row">
                  <div className="kpi-card">
                    <span className="kpi-card__title">Łączny zaksięgowany przychód (COMPLETED)</span>
                    <span className="kpi-card__number">{totalRevenue.toLocaleString('pl-PL')} PLN</span>
                    <span className="kpi-card__sub">Suma autoryzowanych transakcji bezgotówkowych</span>
                  </div>
                  <div className="kpi-card">
                    <span className="kpi-card__title">Liczba opłaconych rezerwacji</span>
                    <span className="kpi-card__number">{paidReservationsCount}</span>
                    <span className="kpi-card__sub">Potwierdzone podpisem kryptograficznym Webhook</span>
                  </div>
                  <div className="kpi-card">
                    <span className="kpi-card__title">Średnia wartość transakcji</span>
                    <span className="kpi-card__number">
                      {avgTransaction.toLocaleString('pl-PL')} PLN
                    </span>
                    <span className="kpi-card__sub">Średni przychód na rezerwację</span>
                  </div>
                </div>

                <div className="sub-report-grid" style={{ marginTop: '1.5rem' }}>
                  <div className="chart-panel-box">
                    <h4>Struktura przychodu wg metod płatności</h4>
                    <div className="chart-wrapper">
                      <ResponsiveContainer width="100%" height={240}>
                        <PieChart>
                          <Pie
                            data={methodChartData}
                            dataKey="value"
                            nameKey="name"
                            cx="50%"
                            cy="50%"
                            innerRadius={55}
                            outerRadius={88}
                            paddingAngle={3}
                          >
                            {methodChartData.map((_, idx) => (
                              <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                            ))}
                          </Pie>
                          <Tooltip formatter={(val) => `${Number(val).toLocaleString('pl-PL')} PLN`} />
                        </PieChart>
                      </ResponsiveContainer>
                    </div>
                    <div className="chart-legend-inline">
                      {methodChartData.map((entry, idx) => (
                        <span key={entry.name} className="chart-legend-chip">
                          <span className="dot" style={{ background: CHART_COLORS[idx % CHART_COLORS.length] }}></span>
                          {entry.name}: <strong>{entry.value.toLocaleString('pl-PL')} PLN</strong>
                        </span>
                      ))}
                    </div>
                  </div>

                  <div className="chart-panel-box">
                    <h4>Przychód wg kategorii pokoi</h4>
                    <div className="chart-wrapper">
                      <ResponsiveContainer width="100%" height={260}>
                        <BarChart data={categoryChartData} margin={{ top: 12, right: 12, left: 0, bottom: 8 }}>
                          <CartesianGrid strokeDasharray="3 3" stroke="rgba(148, 163, 184, 0.25)" />
                          <XAxis dataKey="name" tick={{ fill: '#64748b', fontSize: 12 }} />
                          <YAxis tick={{ fill: '#64748b', fontSize: 12 }} />
                          <Tooltip formatter={(val) => `${Number(val).toLocaleString('pl-PL')} PLN`} />
                          <Bar dataKey="value" name="Przychód (PLN)" fill="#0d9488" radius={[6, 6, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* RAPORT 3: Raport obłożenia bazy noclegowej (Occupancy Rate) */}
            {activeReportIndex === 3 && (
              <div>
                <div className="report-header">
                  <div>
                    <h3>Raport 3: Raport obłożenia bazy noclegowej (Occupancy Rate)</h3>
                    <span className="rep-date">
                      Analiza wykorzystania potencjału noclegowego obiektu oraz zarezerwowanych osobodni
                    </span>
                  </div>
                </div>

                <div className="occupancy-highlight">
                  <div className="occupancy-gauge-wrap">
                    <ResponsiveContainer width={170} height={170}>
                      <PieChart>
                        <Pie
                          data={occupancyChartData}
                          dataKey="value"
                          cx="50%"
                          cy="50%"
                          innerRadius={52}
                          outerRadius={74}
                          startAngle={90}
                          endAngle={-270}
                        >
                          <Cell fill="#006ce4" />
                          <Cell fill="rgba(148, 163, 184, 0.25)" />
                        </Pie>
                        <Tooltip />
                      </PieChart>
                    </ResponsiveContainer>
                    <div className="gauge-center-label">
                      <span className="pct">{occupancyRate}%</span>
                      <span className="lbl">Occupancy</span>
                    </div>
                  </div>
                  <div className="occupancy-info">
                    <p>Aktywnych pokoi w ofercie sprzedażowej: <strong>{activeRoomsCount}</strong> (wyłączonych na remont: {rooms.length - activeRoomsCount})</p>
                    <p>Zajętych pokoi w dniu operacyjnym ({reportDate}): <strong>{occupiedRoomsToday}</strong></p>
                    <p>Wolnych pokoi gotowych do przyjęcia gości: <strong>{Math.max(0, activeRoomsCount - occupiedRoomsToday)}</strong></p>
                    <p>Łączna liczba zrealizowanych i aktywnych osobodni: <strong>{totalGuestNights} osobodni</strong></p>
                    <div className="progress-bar-wrap">
                      <div className="progress-bar-fill" style={{ width: `${occupancyRate}%` }}></div>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* RAPORT 4: Ranking popularności pokoi */}
            {activeReportIndex === 4 && (
              <div>
                <div className="report-header">
                  <div>
                    <h3>Raport 4: Ranking popularności pokoi i standardów</h3>
                    <span className="rep-date">
                      Zestawienie posortowane wg przychodu i liczby rezerwacji (SQL: <code>COUNT</code>, <code>SUM</code>, <code>AVG</code>, <code>GROUP BY</code>)
                    </span>
                  </div>
                </div>

                <div className="chart-panel-box" style={{ marginBottom: '1.25rem' }}>
                  <h4>Przychód wg pokoju (PLN)</h4>
                  <div className="chart-wrapper">
                    <ResponsiveContainer width="100%" height={220}>
                      <BarChart
                        data={roomStats.map(r => ({ name: `Nr ${r.numerPokoju}`, przychod: r.totalEarnings }))}
                        margin={{ top: 10, right: 16, left: 0, bottom: 5 }}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="rgba(148, 163, 184, 0.25)" />
                        <XAxis dataKey="name" tick={{ fill: '#64748b', fontSize: 12 }} />
                        <YAxis tick={{ fill: '#64748b', fontSize: 12 }} />
                        <Tooltip formatter={(val) => `${Number(val).toLocaleString('pl-PL')} PLN`} />
                        <Bar dataKey="przychod" name="Przychód (PLN)" fill="#006ce4" radius={[6, 6, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <table className="rep-table">
                  <thead>
                    <tr>
                      <th>Miejsce</th>
                      <th>Pokój</th>
                      <th>Kategoria</th>
                      <th>Cena / doba</th>
                      <th>Liczba rezerwacji (COUNT)</th>
                      <th>Śr. długość pobytu (AVG)</th>
                      <th>Suma przychodu (SUM)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {roomStats.map((r, index) => (
                      <tr key={r.id}>
                        <td><strong>#{index + 1}</strong></td>
                        <td>
                          <strong>{r.nazwa}</strong>
                        </td>
                        <td><span className="badge badge--checked-in">{r.kategoria}</span></td>
                        <td>{r.cenaZaDobe} PLN</td>
                        <td><span className="badge badge--free">{r.reservationCount} rez.</span></td>
                        <td>{r.avgStay} doby</td>
                        <td><strong>{r.totalEarnings.toLocaleString('pl-PL')} PLN</strong></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {/* RAPORT 5: Raport anulowań i odrzuconych płatności */}
            {activeReportIndex === 5 && (
              <div>
                <div className="report-header">
                  <div>
                    <h3>Raport 5: Raport anulowanych rezerwacji i nieudanych transakcji</h3>
                    <span className="rep-date">
                      Analiza rezerwacji wycofanych przez klientów lub nieopłaconych w wymaganym oknie czasowym
                    </span>
                  </div>
                </div>

                <div className="lost-revenue-alert">
                  <AlertOctagon size={24} />
                  <div>
                    <strong>Łączna wartość utraconych przychodów: {lostRevenue.toLocaleString('pl-PL')} PLN</strong>
                    <div>Liczba anulowanych lub odrzuconych rezerwacji: {canceledReservations.length}</div>
                  </div>
                </div>

                <table className="rep-table">
                  <thead>
                    <tr>
                      <th>Kod rezerwacji</th>
                      <th>Klient</th>
                      <th>Termin pobytu</th>
                      <th>Pokój</th>
                      <th>Utracona kwota</th>
                      <th>Status rezerwacji / płatności</th>
                      <th>Powód / Notatka</th>
                    </tr>
                  </thead>
                  <tbody>
                    {canceledReservations.map(r => (
                      <tr key={r.id}>
                        <td><strong>{r.numerPotwierdzenia}</strong></td>
                        <td>{r.klient.imie} {r.klient.nazwisko}</td>
                        <td>{r.dataZameldowania} &rarr; {r.dataWymeldowania}</td>
                        <td>{r.roomNazwa}</td>
                        <td><strong style={{ color: '#dc2626' }}>{r.kwotaCalkowita} PLN</strong></td>
                        <td>
                          <span className="badge badge--canceled">
                            {r.status} ({r.platnosc?.status})
                          </span>
                        </td>
                        <td>{r.uwagi || 'Rezygnacja klienta'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* ZAKŁADKA 2: KATALOG POKOI I KATEGORII (PEŁNY CRUD) */}
      {activeTab === 'rooms' && (
        <div className="manager-rooms-section">
          <div className="section-head">
            <div>
              <h3>Zarządzanie Ofertą Pokoi, Kategoriami i Cennikami (CRUD)</h3>
              <p style={{ fontSize: '0.84rem', color: '#64748b' }}>
                Dodawaj nowe pokoje, aktualizuj stawki bazowe za dobę oraz przełączaj status techniczny (Aktywny / Remont).
              </p>
            </div>
            <div style={{ display: 'flex', gap: '0.65rem' }}>
              <button type="button" className="btn btn--secondary" onClick={() => setShowCategoryModal(true)}>
                <Layers size={16} /> Kategorie standardu ({categories.length})
              </button>
              <button type="button" className="btn btn--primary" onClick={() => handleOpenRoomModal()}>
                <Plus size={17} /> Dodaj nowy pokój
              </button>
            </div>
          </div>

          <table className="rep-table">
            <thead>
              <tr>
                <th>Nr</th>
                <th>Nazwa pokoju &amp; Opis</th>
                <th>Kategoria</th>
                <th>Pojemność</th>
                <th>Cena / Doba</th>
                <th>Status techniczny</th>
                <th>Akcje CRUD</th>
              </tr>
            </thead>
            <tbody>
              {rooms.map(room => (
                <tr key={room.id}>
                  <td><strong>#{room.numerPokoju}</strong></td>
                  <td>
                    <strong>{room.nazwa}</strong>
                    <div style={{ fontSize: '0.75rem', color: '#64748b' }}>{room.opis}</div>
                  </td>
                  <td><span className="badge badge--checked-in">{room.kategoria}</span></td>
                  <td>do {room.pojemnosc} os.</td>
                  <td><strong>{room.cenaZaDobe} PLN</strong></td>
                  <td>
                    <button
                      type="button"
                      className={`badge ${room.czyAktywny ? 'badge--free' : 'badge--canceled'}`}
                      style={{ cursor: 'pointer' }}
                      title="Kliknij, aby przełączyć dostępność techniczną"
                      onClick={() => updateRoom(room.id, { czyAktywny: !room.czyAktywny })}
                    >
                      {room.czyAktywny ? 'Aktywny w ofercie' : 'Wyłączony (Remont)'}
                    </button>
                  </td>
                  <td>
                    <div style={{ display: 'flex', gap: '0.4rem' }}>
                      <button
                        type="button"
                        className="btn btn--sm btn--secondary"
                        onClick={() => handleOpenRoomModal(room)}
                      >
                        <Edit2 size={14} /> Edytuj
                      </button>
                      <button
                        type="button"
                        className="btn btn--sm btn--danger"
                        onClick={() => {
                          if (window.confirm(`Czy na pewno usunąć pokój nr ${room.numerPokoju}?`)) {
                            deleteRoom(room.id);
                          }
                        }}
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* ZAKŁADKA 3: PRACOWNICY I UPRAWNIENIA */}
      {activeTab === 'staff' && (
        <div className="manager-staff-section">
          <div className="section-head">
            <div>
              <h3>Zarządzanie Kontami Pracowników i Grupami Uprawnień</h3>
              <p style={{ fontSize: '0.84rem', color: '#64748b' }}>
                Relacja M:N użytkowników z rolami (Recepcjonista, Manager) oraz kontrola aktywności kont JWT.
              </p>
            </div>
            <button type="button" className="btn btn--primary" onClick={() => setShowStaffModal(true)}>
              <Plus size={17} /> Utwórz konto pracownika
            </button>
          </div>

          <table className="rep-table">
            <thead>
              <tr>
                <th>Imię i Nazwisko</th>
                <th>Login systemowy</th>
                <th>Adres E-mail</th>
                <th>Przypisana Rola</th>
                <th>Status konta</th>
                <th>Zarządzanie uprawnieniami</th>
              </tr>
            </thead>
            <tbody>
              {staff.map(member => (
                <tr key={member.id}>
                  <td><strong>{member.imie} {member.nazwisko}</strong></td>
                  <td><code>{member.login}</code></td>
                  <td>{member.email}</td>
                  <td>
                    <select
                      value={member.rola}
                      onChange={e => updateStaffRole(member.id, e.target.value)}
                      style={{
                        padding: '0.3rem 0.6rem',
                        borderRadius: '6px',
                        border: '1px solid #cbd5e1',
                        fontWeight: 700,
                        fontSize: '0.8rem'
                      }}
                    >
                      <option value="Recepcjonista">Recepcjonista</option>
                      <option value="Manager">Manager / Admin</option>
                    </select>
                  </td>
                  <td>
                    <span className={`badge ${member.czyAktywny ? 'badge--free' : 'badge--canceled'}`}>
                      {member.czyAktywny ? 'Aktywne' : 'Zablokowane'}
                    </span>
                  </td>
                  <td>
                    <button
                      type="button"
                      className={`btn btn--sm ${member.czyAktywny ? 'btn--danger' : 'btn--primary'}`}
                      onClick={() => toggleStaffStatus(member.id)}
                    >
                      {member.czyAktywny ? 'Zablokuj konto' : 'Odblokuj konto'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* ZAKŁADKA 4: REJESTR PŁATNOŚCI I WEBHOOKÓW */}
      {activeTab === 'payments' && (
        <div className="manager-payments-section">
          <div className="section-head">
            <div>
              <h3>Rejestr Transakcji Płatniczych Online i Webhooków API</h3>
              <p style={{ fontSize: '0.84rem', color: '#64748b' }}>
                Monitorowanie sesji płatniczych (BLIK, Karta Visa/Mastercard, Szybki przelew PayU) oraz generowanie faktur PDF.
              </p>
            </div>
          </div>

          <table className="rep-table">
            <thead>
              <tr>
                <th>ID Transakcji (Bramka)</th>
                <th>Kod rezerwacji</th>
                <th>Płatnik (Gość)</th>
                <th>Kwota i waluta</th>
                <th>Kanał płatności</th>
                <th>Status Webhooka</th>
                <th>Data księgowania</th>
                <th>Dokumenty &amp; Akcje</th>
              </tr>
            </thead>
            <tbody>
              {reservations.map(r => (
                <tr key={r.id}>
                  <td><code>{r.platnosc?.idTransakcji}</code></td>
                  <td><strong>{r.numerPotwierdzenia}</strong></td>
                  <td>{r.klient.imie} {r.klient.nazwisko}</td>
                  <td><strong>{r.platnosc?.kwota} {r.platnosc?.waluta || 'PLN'}</strong></td>
                  <td>{r.platnosc?.metodaPlatnosci}</td>
                  <td>
                    <span
                      className={`badge ${
                        r.platnosc?.status === 'COMPLETED'
                          ? 'badge--free'
                          : r.platnosc?.status === 'PENDING'
                          ? 'badge--pending'
                          : 'badge--canceled'
                      }`}
                    >
                      {r.platnosc?.status}
                    </span>
                  </td>
                  <td>
                    {r.platnosc?.dataKsiegowania
                      ? new Date(r.platnosc.dataKsiegowania).toLocaleString('pl-PL')
                      : 'Oczekuje na wpłatę'}
                  </td>
                  <td>
                    <div style={{ display: 'flex', gap: '0.4rem' }}>
                      <button
                        type="button"
                        className="btn btn--sm btn--secondary"
                        onClick={() => setActiveInvoice(r)}
                      >
                        <Receipt size={14} /> Faktura PDF
                      </button>
                      {r.platnosc?.status === 'PENDING' && (
                        <button
                          type="button"
                          className="btn btn--sm btn--primary"
                          title="Symuluj odebranie pozytywnego Webhooka z bramki płatniczej"
                          onClick={() => updateReservationStatus(r.id, 'POTWIERDZONA_OPLACONA')}
                        >
                          <CheckCircle2 size={14} /> Zatwierdź Webhook
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* MODAL DODAWANIA / EDYCJI POKOJU (pola zgodne z tabelą rooms w ERD) */}
      {showRoomModal && (
        <div className="modal-overlay" onClick={() => setShowRoomModal(false)}>
          <div className="modal-content" onClick={e => e.stopPropagation()}>
            <button type="button" className="modal-close-btn" onClick={() => setShowRoomModal(false)}>
              <X size={20} />
            </button>
            <h3>{editingRoom ? `Edycja pokoju nr ${editingRoom.numerPokoju}` : 'Dodaj nowy pokój do oferty'}</h3>
            <form onSubmit={handleSaveRoom} style={{ marginTop: '1rem' }}>
              <div className="form-grid">
                <div className="form-group">
                  <label>Numer pokoju *</label>
                  <input
                    type="text"
                    required
                    value={roomFormData.numerPokoju}
                    onChange={e => setRoomFormData(prev => ({ ...prev, numerPokoju: e.target.value }))}
                  />
                </div>
                <div className="form-group">
                  <label>Standard / Kategoria</label>
                  <select
                    value={roomFormData.categoryId}
                    onChange={e => setRoomFormData(prev => ({ ...prev, categoryId: e.target.value }))}
                  >
                    {categories.map(c => (
                      <option key={c.id} value={c.id}>{c.name}</option>
                    ))}
                  </select>
                </div>
                <div className="form-group form-group--full">
                  <label>Nazwa pokoju / apartamentu *</label>
                  <input
                    type="text"
                    required
                    placeholder="np. Pokój 403 — Deluxe z Tarasem"
                    value={roomFormData.nazwa}
                    onChange={e => setRoomFormData(prev => ({ ...prev, nazwa: e.target.value }))}
                  />
                </div>
                <div className="form-group">
                  <label>Maks. liczba gości</label>
                  <input
                    type="number"
                    min="1"
                    max="10"
                    value={roomFormData.pojemnosc}
                    onChange={e => setRoomFormData(prev => ({ ...prev, pojemnosc: e.target.value }))}
                  />
                </div>
                <div className="form-group">
                  <label>Cena za dobę (PLN) *</label>
                  <input
                    type="number"
                    min="50"
                    required
                    value={roomFormData.cenaZaDobe}
                    onChange={e => setRoomFormData(prev => ({ ...prev, cenaZaDobe: e.target.value }))}
                  />
                </div>
                <div className="form-group form-group--full">
                  <label>Status techniczny</label>
                  <select
                    value={roomFormData.czyAktywny ? 'true' : 'false'}
                    onChange={e => setRoomFormData(prev => ({ ...prev, czyAktywny: e.target.value === 'true' }))}
                  >
                    <option value="true">Aktywny w ofercie</option>
                    <option value="false">Wyłączony (Remont / Serwis)</option>
                  </select>
                </div>
                <div className="form-group form-group--full">
                  <label>Udogodnienia (oddzielone przecinkami)</label>
                  <input
                    type="text"
                    value={roomFormData.udogodnienia}
                    onChange={e => setRoomFormData(prev => ({ ...prev, udogodnienia: e.target.value }))}
                  />
                </div>
                <div className="form-group form-group--full">
                  <label>URL zdjęcia głównego</label>
                  <input
                    type="text"
                    value={roomFormData.zdjecie}
                    onChange={e => setRoomFormData(prev => ({ ...prev, zdjecie: e.target.value }))}
                  />
                </div>
                <div className="form-group form-group--full">
                  <label>Opis oferty</label>
                  <textarea
                    rows="3"
                    value={roomFormData.opis}
                    onChange={e => setRoomFormData(prev => ({ ...prev, opis: e.target.value }))}
                  ></textarea>
                </div>
              </div>

              <div className="modal-footer">
                <button type="button" className="btn btn--secondary" onClick={() => setShowRoomModal(false)}>
                  Anuluj
                </button>
                <button type="submit" className="btn btn--primary">
                  Zapisz pokój w katalogu
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL KATEGORII POKOI */}
      {showCategoryModal && (
        <div className="modal-overlay" onClick={() => setShowCategoryModal(false)}>
          <div className="modal-content" onClick={e => e.stopPropagation()}>
            <button type="button" className="modal-close-btn" onClick={() => setShowCategoryModal(false)}>
              <X size={20} />
            </button>
            <h3>Kategorie i Standardy Pokoi (room_categories)</h3>
            <div style={{ margin: '1rem 0', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
              {categories.map(cat => (
                <div
                  key={cat.id}
                  style={{
                    padding: '0.75rem',
                    background: '#f8fafc',
                    border: '1px solid #e2e8f0',
                    borderRadius: '8px'
                  }}
                >
                  <strong>{cat.name}</strong>
                  <div style={{ fontSize: '0.8rem', color: '#64748b' }}>{cat.description}</div>
                </div>
              ))}
            </div>

            <form onSubmit={handleSaveCategory}>
              <h4 style={{ fontSize: '0.9rem', marginBottom: '0.5rem' }}>Dodaj nowy standard:</h4>
              <div className="form-grid">
                <div className="form-group form-group--full">
                  <label>Nazwa kategorii *</label>
                  <input
                    type="text"
                    required
                    placeholder="np. Studio Executive"
                    value={categoryFormData.name}
                    onChange={e => setCategoryFormData(prev => ({ ...prev, name: e.target.value }))}
                  />
                </div>
                <div className="form-group form-group--full">
                  <label>Opis standardu *</label>
                  <input
                    type="text"
                    required
                    placeholder="Krótka specyfikacja wyposażenia"
                    value={categoryFormData.description}
                    onChange={e => setCategoryFormData(prev => ({ ...prev, description: e.target.value }))}
                  />
                </div>
              </div>
              <div className="modal-footer">
                <button type="button" className="btn btn--secondary" onClick={() => setShowCategoryModal(false)}>
                  Zamknij
                </button>
                <button type="submit" className="btn btn--primary">
                  Dodaj kategorię
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL DODAWANIA PRACOWNIKA */}
      {showStaffModal && (
        <div className="modal-overlay" onClick={() => setShowStaffModal(false)}>
          <div className="modal-content" onClick={e => e.stopPropagation()}>
            <button type="button" className="modal-close-btn" onClick={() => setShowStaffModal(false)}>
              <X size={20} />
            </button>
            <h3>Rejestracja nowego pracownika obiektu</h3>
            <form onSubmit={handleSaveStaff} style={{ marginTop: '1rem' }}>
              <div className="form-grid">
                <div className="form-group">
                  <label>Imię *</label>
                  <input
                    type="text"
                    required
                    value={staffFormData.imie}
                    onChange={e => setStaffFormData(prev => ({ ...prev, imie: e.target.value }))}
                  />
                </div>
                <div className="form-group">
                  <label>Nazwisko *</label>
                  <input
                    type="text"
                    required
                    value={staffFormData.nazwisko}
                    onChange={e => setStaffFormData(prev => ({ ...prev, nazwisko: e.target.value }))}
                  />
                </div>
                <div className="form-group">
                  <label>Login *</label>
                  <input
                    type="text"
                    required
                    value={staffFormData.login}
                    onChange={e => setStaffFormData(prev => ({ ...prev, login: e.target.value }))}
                  />
                </div>
                <div className="form-group">
                  <label>Adres e-mail *</label>
                  <input
                    type="email"
                    required
                    value={staffFormData.email}
                    onChange={e => setStaffFormData(prev => ({ ...prev, email: e.target.value }))}
                  />
                </div>
                <div className="form-group">
                  <label>Hasło początkowe (opcjonalne, min. 8 znaków)</label>
                  <input
                    type="password"
                    minLength={8}
                    autoComplete="new-password"
                    value={staffFormData.password}
                    onChange={e => setStaffFormData(prev => ({ ...prev, password: e.target.value }))}
                  />
                </div>
                <div className="form-group form-group--full">
                  <label>Rola i uprawnienia w systemie</label>
                  <select
                    value={staffFormData.rola}
                    onChange={e => setStaffFormData(prev => ({ ...prev, rola: e.target.value }))}
                  >
                    <option value="Recepcjonista">Recepcjonista (Obsługa recepcji, Check-in/Check-out, Grafik)</option>
                    <option value="Manager">Manager / Administrator (Pełne uprawnienia CRUD i Raporty)</option>
                  </select>
                </div>
              </div>

              <div className="modal-footer">
                <button type="button" className="btn btn--secondary" onClick={() => setShowStaffModal(false)}>
                  Anuluj
                </button>
                <button type="submit" className="btn btn--primary">
                  Utwórz konto pracownika
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
