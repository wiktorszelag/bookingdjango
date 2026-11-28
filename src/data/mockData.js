// Dane początkowe zgodne ze schematem bazy PostgreSQL 16 z dokumentacji:
// 8 tabel: roles, users, user_roles, clients, room_categories, rooms, reservations, payments + opinie

export const CITIES = [
  'Wszystkie miejscowości',
  'Zakopane',
  'Sopot',
  'Kraków',
  'Gdańsk',
  'Karpacz',
  'Warszawa',
  'Kołobrzeg',
  'Wrocław'
];

export const INITIAL_CATEGORIES = [
  {
    id: 1,
    name: 'Standard',
    description: 'Komfortowy pokój hotelowy z łazienką, szybkim Wi-Fi i strefą do pracy.'
  },
  {
    id: 2,
    name: 'Deluxe',
    description: 'Przestronny pokój o podwyższonym standardzie z balkonem, minibarem i ekspresem do kawy.'
  },
  {
    id: 3,
    name: 'Apartament VIP',
    description: 'Dwupokojowy, luksusowy apartament z salonem, prywatną sauną lub jacuzzi oraz panoramicznym widokiem.'
  }
];

export const CATEGORIES = INITIAL_CATEGORIES;

export const INITIAL_ROOMS = [
  {
    id: 101,
    numerPokoju: '101',
    nazwa: 'Tatrzański Widok — Pokój Standard',
    miejscowosc: 'Zakopane',
    adresObiektu: 'ul. Krupówki 42, 34-500 Zakopane',
    metraz: '24 m²',
    ocena: 4.8,
    liczbaOpinii: 124,
    categoryId: 1,
    kategoria: 'Standard',
    pojemnosc: 2,
    cenaZaDobe: 240,
    udogodnienia: ['Wi-Fi 300 Mb/s', 'TV Smart 50"', 'Łazienka z prysznicem', 'Balkon z widokiem na Giewont', 'Zestaw powitalny (kawa/herbata)', 'Suszarka do włosów'],
    czyAktywny: true,
    zdjecie: 'https://images.unsplash.com/photo-1590490360182-c33d57733427?auto=format&fit=crop&w=1000&q=80',
    galeria: [
      'https://images.unsplash.com/photo-1590490360182-c33d57733427?auto=format&fit=crop&w=1000&q=80',
      'https://images.unsplash.com/photo-1582719478250-c89cae4dc85b?auto=format&fit=crop&w=1000&q=80',
      'https://images.unsplash.com/photo-1566665797739-1674de7a421a?auto=format&fit=crop&w=1000&q=80'
    ],
    opis: 'Przytulny, nowocześnie urządzony pokój dwuosobowy w samym sercu Zakopanego. Z przestronnego balkonu roztacza się bezpośredni widok na pasmo Tatr.'
  },
  {
    id: 102,
    numerPokoju: '102',
    nazwa: 'Sopocka Bryza — Pokój Deluxe z Tarasem',
    miejscowosc: 'Sopot',
    adresObiektu: 'ul. Bohaterów Monte Cassino 18, 81-706 Sopot',
    metraz: '34 m²',
    ocena: 4.9,
    liczbaOpinii: 215,
    categoryId: 2,
    kategoria: 'Deluxe',
    pojemnosc: 2,
    cenaZaDobe: 390,
    udogodnienia: ['Wi-Fi 600 Mb/s', 'Klimatyzacja', 'Taras słoneczny', 'Ekspres Nespresso', 'Minibar', 'Sejf cyfrowy', 'Szlafroki i kapcie'],
    czyAktywny: true,
    zdjecie: 'https://images.unsplash.com/photo-1582719478250-c89cae4dc85b?auto=format&fit=crop&w=1000&q=80',
    galeria: [
      'https://images.unsplash.com/photo-1582719478250-c89cae4dc85b?auto=format&fit=crop&w=1000&q=80',
      'https://images.unsplash.com/photo-1590490360182-c33d57733427?auto=format&fit=crop&w=1000&q=80'
    ],
    opis: 'Jasny, przestronny pokój typu Deluxe położony zaledwie 200 metrów od sopockiego molo i piaszczystej plaży. Wyposażony w prywatny taras wypoczynkowy.'
  },
  {
    id: 201,
    numerPokoju: '201',
    nazwa: 'Królewski Apartament Wawelski VIP',
    miejscowosc: 'Kraków',
    adresObiektu: 'ul. Kanonicza 15, Stare Miasto, 31-002 Kraków',
    metraz: '62 m²',
    ocena: 5.0,
    liczbaOpinii: 98,
    categoryId: 3,
    kategoria: 'Apartament VIP',
    pojemnosc: 4,
    cenaZaDobe: 750,
    udogodnienia: ['Wi-Fi 1 Gb/s', 'Klimatyzacja dwustrefowa', 'Prywatne Jacuzzi', 'Salon wypoczynkowy', 'Chłodziarka do wina', 'Room Service 24/7', 'Parking podziemny'],
    czyAktywny: true,
    zdjecie: 'https://images.unsplash.com/photo-1578683010236-d716f9a3f461?auto=format&fit=crop&w=1000&q=80',
    galeria: [
      'https://images.unsplash.com/photo-1578683010236-d716f9a3f461?auto=format&fit=crop&w=1000&q=80',
      'https://images.unsplash.com/photo-1618773928121-c32242e63f39?auto=format&fit=crop&w=1000&q=80'
    ],
    opis: 'Reprezentacyjny dwupokojowy apartament u stóp Wawelu. Oferuje prywatną strefę relaksu z wanną z hydromasażem oraz widok na zabytkową architekturę Krakowa.'
  },
  {
    id: 202,
    numerPokoju: '202',
    nazwa: 'Gdańska Starówka — Apartament Rodzinny Deluxe',
    miejscowosc: 'Gdańsk',
    adresObiektu: 'ul. Długa 28, 80-827 Gdańsk',
    metraz: '48 m²',
    ocena: 4.7,
    liczbaOpinii: 87,
    categoryId: 2,
    kategoria: 'Deluxe',
    pojemnosc: 4,
    cenaZaDobe: 480,
    udogodnienia: ['Wi-Fi', 'Klimatyzacja', 'Aneks kuchenny ze zmywarką', 'Dwie sypialnie', 'TV 55" Smart', 'Parking w cenie'],
    czyAktywny: true,
    zdjecie: 'https://images.unsplash.com/photo-1566665797739-1674de7a421a?auto=format&fit=crop&w=1000&q=80',
    galeria: [
      'https://images.unsplash.com/photo-1566665797739-1674de7a421a?auto=format&fit=crop&w=1000&q=80'
    ],
    opis: 'Funkcjonalny apartament rodzinny w odrestaurowanej kamienicy przy Długim Targu. Posiada oddzielną część dzienną oraz kompletnie wyposażony aneks kuchenny.'
  },
  {
    id: 301,
    numerPokoju: '301',
    nazwa: 'Karkonoska Przystań VIP z Prywatną Sauną',
    miejscowosc: 'Karpacz',
    adresObiektu: 'ul. Olimpijska 12, 58-540 Karpacz',
    metraz: '55 m²',
    ocena: 4.9,
    liczbaOpinii: 162,
    categoryId: 3,
    kategoria: 'Apartament VIP',
    pojemnosc: 3,
    cenaZaDobe: 620,
    udogodnienia: ['Prywatna sauna fińska', 'Wi-Fi', 'Kominek', 'Taras widokowy z leżakami', 'Ekspres ciśnieniowy', 'Klimatyzacja'],
    czyAktywny: true,
    zdjecie: 'https://images.unsplash.com/photo-1618773928121-c32242e63f39?auto=format&fit=crop&w=1000&q=80',
    galeria: [
      'https://images.unsplash.com/photo-1618773928121-c32242e63f39?auto=format&fit=crop&w=1000&q=80'
    ],
    opis: 'Ekskluzywny apartament położony u podnóża Śnieżki. Własna sauna fińska oraz kominek gwarantują pełną regenerację po górskich wędrówkach.'
  },
  {
    id: 302,
    numerPokoju: '302',
    nazwa: 'Skyline Business Penthouse VIP',
    miejscowosc: 'Warszawa',
    adresObiektu: 'ul. Emilii Plater 53, Śródmieście, 00-113 Warszawa',
    metraz: '70 m²',
    ocena: 4.95,
    liczbaOpinii: 74,
    categoryId: 3,
    kategoria: 'Apartament VIP',
    pojemnosc: 2,
    cenaZaDobe: 890,
    udogodnienia: ['Panorama z 32. piętra', 'Światłowód 1 Gb/s', 'Gabinet do pracy', 'Ekspres kolbowy', 'Wanna wolnostojąca', 'Obsługa Concierge'],
    czyAktywny: true,
    zdjecie: 'https://images.unsplash.com/photo-1502672260266-1c1ef2d93688?auto=format&fit=crop&w=1000&q=80',
    galeria: [
      'https://images.unsplash.com/photo-1502672260266-1c1ef2d93688?auto=format&fit=crop&w=1000&q=80'
    ],
    opis: 'Prestiżowy penthouse z przeszklonym salonem i widokiem na panoramę centrum Warszawy. Stworzony z myślą o wymagających podróżach biznesowych.'
  },
  {
    id: 401,
    numerPokoju: '401',
    nazwa: 'Bałtycki Klif — Pokój Standard 2-os.',
    miejscowosc: 'Kołobrzeg',
    adresObiektu: 'ul. Sułkowskiego 10, 78-100 Kołobrzeg',
    metraz: '22 m²',
    ocena: 4.6,
    liczbaOpinii: 53,
    categoryId: 1,
    kategoria: 'Standard',
    pojemnosc: 2,
    cenaZaDobe: 210,
    udogodnienia: ['Wi-Fi', 'TV Smart', 'Łazienka z prysznicem', 'Lodówka hotelowa', 'Balkon', 'Parawan plażowy'],
    czyAktywny: true,
    zdjecie: 'https://images.unsplash.com/photo-1631049307264-da0ec9d70304?auto=format&fit=crop&w=1000&q=80',
    galeria: [
      'https://images.unsplash.com/photo-1631049307264-da0ec9d70304?auto=format&fit=crop&w=1000&q=80'
    ],
    opis: 'Wygodny pokój wypoczynkowy w strefie uzdrowiskowej Kołobrzegu, zaledwie 150 metrów od zejścia na szeroką, piaszczystą plażę.'
  },
  {
    id: 402,
    numerPokoju: '402',
    nazwa: 'Wrocławski Rynek — Loft Deluxe',
    miejscowosc: 'Wrocław',
    adresObiektu: 'ul. Oławska 7, 50-123 Wrocław',
    metraz: '38 m²',
    ocena: 4.85,
    liczbaOpinii: 110,
    categoryId: 2,
    kategoria: 'Deluxe',
    pojemnosc: 3,
    cenaZaDobe: 360,
    udogodnienia: ['Wi-Fi', 'Klimatyzacja', 'Wnętrze typu Loft', 'Ekspres do kawy', 'Miejsce postojowe'],
    czyAktywny: false, // Wyłączony np. na czas remontu (zgodnie z PDF str. 9)
    zdjecie: 'https://images.unsplash.com/photo-1591088398332-8a7791972843?auto=format&fit=crop&w=1000&q=80',
    galeria: [
      'https://images.unsplash.com/photo-1591088398332-8a7791972843?auto=format&fit=crop&w=1000&q=80'
    ],
    opis: 'Designerski loft w sąsiedztwie wrocławskiego Rynku (aktualnie wyłączony ze sprzedaży na czas planowej konserwacji).'
  }
];

export const INITIAL_REVIEWS = [
  {
    id: 1,
    roomId: 101,
    reservationCode: '#BK-2026-7841',
    autor: 'Jan Kowalski',
    ocena: 5,
    komentarz: 'Rewelacyjny widok na Giewont prosto z balkonu! Bardzo czysto, szybkie zameldowanie na podstawie vouchera PDF.',
    dataWystawienia: '2026-11-12'
  },
  {
    id: 2,
    roomId: 102,
    reservationCode: '#BK-2026-8812',
    autor: 'Magdalena Zielińska',
    ocena: 5,
    komentarz: 'Pokój dokładnie taki jak na zdjęciach. Płatność BLIK przeszła w kilka sekund, a lokalizacja przy samym molo w Sopocie jest bezkonkurencyjna.',
    dataWystawienia: '2026-11-14'
  },
  {
    id: 3,
    roomId: 201,
    reservationCode: '#BK-2026-9043',
    autor: 'Michał Lewandowski',
    ocena: 5,
    komentarz: 'Apartament Królewski na najwyższym poziomie. Jacuzzi po całym dniu spotkań w Krakowie to strzał w dziesiątkę. Faktura VAT wygenerowana od ręki.',
    dataWystawienia: '2026-11-17'
  },
  {
    id: 4,
    roomId: 301,
    reservationCode: '#BK-2026-6120',
    autor: 'Katarzyna Kamińska',
    ocena: 5,
    komentarz: 'Prywatna sauna w apartamencie działa znakomicie. Cisza, spokój i piękny widok na Karkonosze.',
    dataWystawienia: '2026-11-08'
  }
];

export const INITIAL_STAFF = [
  {
    id: 1,
    login: 'recepcja1',
    email: 'recepcja@polskieresorty.pl',
    imie: 'Anna',
    nazwisko: 'Nowak',
    rola: 'Recepcjonista',
    czyAktywny: true
  },
  {
    id: 2,
    login: 'recepcja2',
    email: 'tomasz.wisniewski@polskieresorty.pl',
    imie: 'Tomasz',
    nazwisko: 'Wiśniewski',
    rola: 'Recepcjonista',
    czyAktywny: true
  },
  {
    id: 3,
    login: 'manager1',
    email: 'manager@polskieresorty.pl',
    imie: 'Bartłomiej',
    nazwisko: 'Gruszczyński',
    rola: 'Manager',
    czyAktywny: true
  }
];

export const INITIAL_RESERVATIONS = [
  {
    id: 1,
    numerPotwierdzenia: '#BK-2026-7841',
    roomId: 101,
    roomNazwa: 'Tatrzański Widok — Pokój Standard (Pokój 101)',
    kategoria: 'Standard',
    miejscowosc: 'Zakopane',
    klient: {
      imie: 'Jan',
      nazwisko: 'Kowalski',
      email: 'jan.kowalski@example.com',
      telefon: '+48 601 234 567',
      adres: 'ul. Marszałkowska 12/4, 00-001 Warszawa',
      daneFaktury: 'Kowalski IT Consulting, NIP: 5252525252'
    },
    dataZameldowania: '2026-11-17',
    dataWymeldowania: '2026-11-20',
    liczbaGosci: 2,
    kwotaCalkowita: 720,
    status: 'ZAMELDOWANA',
    uwagi: 'Późny przyjazd po godz. 20:00',
    createdAt: '2026-11-10T14:22:00Z',
    platnosc: {
      idTransakcji: 'PAY-ST-9923847',
      kwota: 720,
      waluta: 'PLN',
      metodaPlatnosci: 'BLIK',
      status: 'COMPLETED',
      dataKsiegowania: '2026-11-10T14:25:31Z'
    }
  },
  {
    id: 2,
    numerPotwierdzenia: '#BK-2026-8812',
    roomId: 102,
    roomNazwa: 'Sopocka Bryza — Pokój Deluxe z Tarasem (Pokój 102)',
    kategoria: 'Deluxe',
    miejscowosc: 'Sopot',
    klient: {
      imie: 'Magdalena',
      nazwisko: 'Zielińska',
      email: 'magda.zielinska@domain.pl',
      telefon: '+48 502 998 112',
      adres: 'ul. Floriańska 8, 31-021 Kraków',
      daneFaktury: ''
    },
    dataZameldowania: '2026-11-17',
    dataWymeldowania: '2026-11-19',
    liczbaGosci: 2,
    kwotaCalkowita: 780,
    status: 'POTWIERDZONA_OPLACONA',
    uwagi: 'Poproszę cichy pokój od strony ogrodu',
    createdAt: '2026-11-12T09:15:00Z',
    platnosc: {
      idTransakcji: 'PAY-ST-7712390',
      kwota: 780,
      waluta: 'PLN',
      metodaPlatnosci: 'Karta płatnicza',
      status: 'COMPLETED',
      dataKsiegowania: '2026-11-12T09:17:45Z'
    }
  },
  {
    id: 3,
    numerPotwierdzenia: '#BK-2026-9043',
    roomId: 201,
    roomNazwa: 'Królewski Apartament Wawelski VIP (Pokój 201)',
    kategoria: 'Apartament VIP',
    miejscowosc: 'Kraków',
    klient: {
      imie: 'Michał',
      nazwisko: 'Lewandowski',
      email: 'm.lewandowski@corp.com',
      telefon: '+48 733 112 449',
      adres: 'ul. Piotrkowska 45, 90-001 Łódź',
      daneFaktury: 'Corp Finance Sp. z o.o., NIP: 7272727272'
    },
    dataZameldowania: '2026-11-15',
    dataWymeldowania: '2026-11-17',
    liczbaGosci: 2,
    kwotaCalkowita: 1500,
    status: 'ZREALIZOWANA',
    uwagi: 'Proszę o przygotowanie faktury VAT przy wymeldowaniu',
    createdAt: '2026-11-05T18:00:00Z',
    platnosc: {
      idTransakcji: 'PAY-PU-4439182',
      kwota: 1500,
      waluta: 'PLN',
      metodaPlatnosci: 'Szybki przelew',
      status: 'COMPLETED',
      dataKsiegowania: '2026-11-05T18:02:11Z'
    }
  },
  {
    id: 4,
    numerPotwierdzenia: '#BK-2026-9102',
    roomId: 301,
    roomNazwa: 'Karkonoska Przystań VIP z Prywatną Sauną (Pokój 301)',
    kategoria: 'Apartament VIP',
    miejscowosc: 'Karpacz',
    klient: {
      imie: 'Krzysztof',
      nazwisko: 'Wójcik',
      email: 'krzysztof.wojcik@poczta.pl',
      telefon: '+48 510 334 887',
      adres: 'ul. Świdnicka 15, 50-001 Wrocław',
      daneFaktury: ''
    },
    dataZameldowania: '2026-11-18',
    dataWymeldowania: '2026-11-21',
    liczbaGosci: 2,
    kwotaCalkowita: 1860,
    status: 'OCZEKUJE_NA_PLATNOSC',
    uwagi: 'Przyjazd w godzinach wieczornych',
    createdAt: '2026-11-17T11:00:00Z',
    platnosc: {
      idTransakcji: 'PAY-PEND-10293',
      kwota: 1860,
      waluta: 'PLN',
      metodaPlatnosci: 'BLIK',
      status: 'PENDING',
      dataKsiegowania: null
    }
  },
  {
    id: 5,
    numerPotwierdzenia: '#BK-2026-5541',
    roomId: 202,
    roomNazwa: 'Gdańska Starówka — Apartament Rodzinny Deluxe (Pokój 202)',
    kategoria: 'Deluxe',
    miejscowosc: 'Gdańsk',
    klient: {
      imie: 'Ewa',
      nazwisko: 'Dąbrowska',
      email: 'ewa.dab@mail.com',
      telefon: '+48 692 884 102',
      adres: 'ul. Gdańska 30, 80-001 Gdańsk',
      daneFaktury: ''
    },
    dataZameldowania: '2026-11-14',
    dataWymeldowania: '2026-11-16',
    liczbaGosci: 3,
    kwotaCalkowita: 960,
    status: 'ANULOWANA',
    uwagi: 'Anulacja rezerwacji przez klienta — zwrot środków na kartę',
    createdAt: '2026-11-01T10:00:00Z',
    platnosc: {
      idTransakcji: 'PAY-REF-994821',
      kwota: 960,
      waluta: 'PLN',
      metodaPlatnosci: 'Karta płatnicza',
      status: 'REFUNDED',
      dataKsiegowania: '2026-11-01T10:05:00Z'
    }
  },
  {
    id: 6,
    numerPotwierdzenia: '#BK-2026-4109',
    roomId: 302,
    roomNazwa: 'Skyline Business Penthouse VIP (Pokój 302)',
    kategoria: 'Apartament VIP',
    miejscowosc: 'Warszawa',
    klient: {
      imie: 'Jan',
      nazwisko: 'Kowalski',
      email: 'jan.kowalski@example.com',
      telefon: '+48 601 234 567',
      adres: 'ul. Marszałkowska 12/4, 00-001 Warszawa',
      daneFaktury: 'Kowalski IT Consulting, NIP: 5252525252'
    },
    dataZameldowania: '2026-10-20',
    dataWymeldowania: '2026-10-22',
    liczbaGosci: 2,
    kwotaCalkowita: 1780,
    status: 'ZREALIZOWANA',
    uwagi: 'Pobyt biznesowy',
    createdAt: '2026-10-15T12:00:00Z',
    platnosc: {
      idTransakcji: 'PAY-ST-6102938',
      kwota: 1780,
      waluta: 'PLN',
      metodaPlatnosci: 'Karta płatnicza',
      status: 'COMPLETED',
      dataKsiegowania: '2026-10-15T12:01:40Z'
    }
  }
];

export const INITIAL_REGISTERED_USERS = [
  {
    id: 1,
    email: 'jan.kowalski@example.com',
    password: 'Haslo123!',
    imie: 'Jan',
    nazwisko: 'Kowalski',
    telefon: '+48 601 234 567',
    adres: 'ul. Marszałkowska 12/4, 00-001 Warszawa',
    daneFaktury: 'Kowalski IT Consulting, NIP: 5252525252',
    rola: 'Klient'
  },
  {
    id: 2,
    email: 'recepcja@polskieresorty.pl',
    password: 'Recepcja123!',
    imie: 'Anna',
    nazwisko: 'Nowak',
    telefon: '+48 12 345 67 89',
    adres: 'ul. Krupówki 42, 34-500 Zakopane',
    daneFaktury: '',
    rola: 'Recepcjonista'
  },
  {
    id: 3,
    email: 'manager@polskieresorty.pl',
    password: 'Manager123!',
    imie: 'Bartłomiej',
    nazwisko: 'Gruszczyński',
    telefon: '+48 500 100 200',
    adres: 'ul. Kanonicza 15, 31-002 Kraków',
    daneFaktury: '',
    rola: 'Manager'
  }
];
