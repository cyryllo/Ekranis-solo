[English](strony-www.md) | **Polski**

# Własna strona WWW i interfejs dotykowy

W trybie **strony WWW** Ekranis Solo pokazuje dowolną stronę na pełnym ekranie. Na ekranie dotykowym stuknięcia działają jak kliknięcia, więc można zbudować własny interfejs: kiosk informacyjny, menu, panel sterowania maszyną.

## Co potrafi przeglądarka

Strona działa w **cog** z silnikiem **WPE WebKit** (silnik Safari), w Debianie 13 w wersji 2.48:

- HTML5, CSS (grid, flexbox, zmienne, przejścia, animacje), SVG, canvas, WebGL 1
- nowoczesny JavaScript, `fetch`, WebSocket, `localStorage`
- gotowe aplikacje z Reacta, Vue, Svelte i innych, zbudowane do plików statycznych (`npm run build`)

Czego nie ma: paska adresu, kart, okienek wyskakujących i **klawiatury ekranowej** (jeśli strona potrzebuje wpisywania tekstu, narysuj własną klawiaturę). Filmy na stronie grają, ale na słabej płytce do filmów lepszy jest tryb playlisty (niżej).

## Trzy sposoby pokazania strony

| Sposób | Jak | Kiedy |
|---|---|---|
| adres w sieci | w panelu wybierz **Stronę WWW** i wpisz adres | strona działa już na serwerze w Twojej sieci albo w internecie |
| ZIP w panelu | **Twoja strona WWW** → **Wgraj ZIP** → **Pokaż na ekranie** | strona leży na urządzeniu i działa bez internetu |
| przykład | adres `http://127.0.0.1/static/przyklady/kiosk/index.html` | żeby zobaczyć, jak może wyglądać interfejs dotykowy |

### Zasady dla ZIP

- `index.html` na wierzchu ZIP albo w jednym katalogu (`mojastrona/index.html`); katalog rozpakowuje się od razu do `/strona/`
- odwołania między plikami względne (`styl.css`, `img/logo.png`), nie `/styl.css`
- najwyżej 1 GB po rozpakowaniu i 5000 plików
- nowy ZIP zastępuje całą poprzednią stronę
- strona jest publiczna w Twojej sieci pod `http://<urządzenie>.local/strona/` (bez logowania, bo otwiera ją przeglądarka kiosku), więc **nie wkładaj do niej haseł ani prywatnych danych**

## Przykład jako szablon

`panel/static/przyklady/kiosk/` w tym repozytorium: ekran startowy z kafelkami, ekrany szczegółów, przycisk wstecz, zegar, dwa języki, powrót na start po minucie bez dotyku.

| Plik | Co w nim jest |
|---|---|
| `dane.json` | wszystkie napisy, godziny otwarcia, kontakt: treść zmieniasz tutaj, bez ruszania kodu |
| `styl.css` | kolory i rozmiary (zmienne na górze) |
| `app.js` | logika: kafelki, ekrany, odliczanie bez dotyku |
| `index.html` | szkielet strony |

Skopiuj katalog, zmień `dane.json` i `styl.css`, potem `zip -r mojkiosk.zip kiosk` i wgraj w panelu.

## Pisanie pod dotyk

- **Stuknięcie to kliknięcie**: do przycisków używaj `click`; do przesuwania i przeciągania zdarzeń wskaźnika (`pointerdown`, `pointermove`, `pointerup`). Ekrany LeMaker zgłaszają do 5 palców.
- **Nie ma najechania**: nie ma myszy, więc `:hover` nigdy się nie pokaże. Reakcję na dotyk dawaj przez `:active` (np. `transform: scale(.96)`).
- **Duże pola do stukania**: co najmniej ok. 10 mm, na ekranie 7" 64 px i więcej. Zostaw odstępy między przyciskami.
- **Wyłącz to, czego kiosk nie potrzebuje**:
  ```css
  body {
    cursor: none;
    user-select: none;                    /* bez zaznaczania tekstu */
    touch-action: manipulation;           /* bez przybliżania podwójnym stuknięciem i bez opóźnienia */
    -webkit-tap-highlight-color: transparent;
  }
  ```
  ```html
  <meta name="viewport" content="width=device-width, initial-scale=1, user-scalable=no">
  ```
  ```js
  document.addEventListener("contextmenu", e => e.preventDefault()); // menu po przytrzymaniu palca
  ```
- **Sam wracaj na start**: po minucie czy dwóch bez dotyku wróć na ekran startowy, żeby kolejna osoba zaczynała od początku (zobacz `aktywnosc()` w `app.js` przykładu).
- **Projektuj pod rozmiar ekranu**: 1024x600 (7") albo 800x480 (5"). Jednostki `vmin` / `vw` skalują się z ekranem.

## Szybkość na słabych płytkach (Allwinner A20)

Na Banana Pi Pro strona pokazowa idzie z prędkością 55 do 61 klatek na sekundę przy około 18% procesora, bo przeglądarka oddaje animacje karcie graficznej. Żeby tak zostało:

- animuj tylko `transform` i `opacity`
- bez animowanego `blur`, `box-shadow`, `filter` i gradientów, rysuje je procesor przy każdej klatce
- obrazki w rozmiarze ekranu, nie zdjęcia 4000 px pomniejszane w przeglądarce
- filmy: raczej tryb playlisty (mpv) niż `<video>` na stronie; na A20 filmy dekoduje procesor w obu przypadkach, przygotuj je w rozdzielczości ekranu
- bez czcionek i skryptów z internetu, jeśli kiosk ma działać bez połączenia

## Rozmowa z własnym programem na urządzeniu

Strona może sterować sprzętem (GPIO, przekaźniki, czujniki) przez własną małą usługę na urządzeniu. Przykład w Pythonie, na porcie 8080:

```python
# /usr/local/bin/moj-serwis.py
from http.server import BaseHTTPRequestHandler, HTTPServer
import json

class Obsluga(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/temperatura":
            odpowiedz = {"temperatura": 21.5}   # tu odczytaj swój czujnik
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            # strona jest z portu 80, usługa na 8080: inne pochodzenie (origin)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(json.dumps(odpowiedz).encode())
        else:
            self.send_error(404)

HTTPServer(("127.0.0.1", 8080), Obsluga).serve_forever()
```

```js
// na Twojej stronie
fetch("http://127.0.0.1:8080/temperatura")
  .then(r => r.json())
  .then(d => { document.getElementById("t").textContent = d.temperatura + " °C"; });
```

`127.0.0.1` oznacza, że usługa jest dostępna tylko z samego urządzenia. Uruchamiaj ją usługą systemd, żeby działała po każdym starcie. Dla Banana Pro są gotowe biblioteki i pakiety GPIO w [banana-a20/gpio](https://github.com/cyryllo/banana-a20/tree/master/gpio/README.pl.md).

## Testowanie i szukanie błędów

- Pracuj na komputerze: otwórz stronę w przeglądarce i ustaw rozmiar ekranu w narzędziach deweloperskich (tryb urządzenia, 1024x600).
- Komunikaty z `console.log` na urządzeniu: dopisz `"--enable-write-console-messages-to-stdout=true"` do `www_polecenie` w `/etc/ekranis-solo/odtwarzacz.json`, uruchom ponownie `sudo systemctl restart ekranis-solo-odtwarzacz` i czytaj `journalctl -t ekranis-solo -f`.
- Gdy strona pada w kółko, Ekranis Solo pokazuje na ekranie adres panelu i po minucie próbuje ponownie; panel pokazuje problem.
