[English](README.md) | **Polski**

<img src="panel/static/marka/ekranis-logo.svg" alt="Ekranis" height="48"> **Solo**

# Ekranis Solo

Prosty kiosk na **jeden ekran**: urządzenie startuje od razu na pełnym ekranie i pokazuje albo playlistę filmów i zdjęć, albo stronę WWW. Wszystko ustawia się w małym panelu WWW na samym urządzeniu, pod adresem `http://<nazwa-urządzenia>.local`.

Ekranis Solo to mały brat **Ekranisa**, systemu, który zarządza wieloma ekranami z jednego serwera (playlisty, harmonogram tygodnia, grupy ekranów, podgląd stanu na żywo, powiadomienia e-mail). Wyrósł z pierwszego odtwarzacza Ekranisa (`prezentacja.py` + panel we Flasku).

> **Kod źródłowy:** kod Ekranisa i Ekranis Solo przechodzi ostatnie testy i niedługo zostanie opublikowany na GitHubie autora.

<table>
<tr>
<td width="50%"><img src="docs/zrzuty/panel-pl.png" alt="Panel Ekranis Solo"><br><sub>Panel: stan ekranu, co wyświetlać, pliki w kolejności playlisty</sub></td>
<td width="50%"><img src="docs/zrzuty/logowanie-pl.png" alt="Logowanie"><br><sub>Logowanie z podpowiedzią domyślnych danych</sub></td>
</tr>
</table>

## Co potrafi

- **Playlista**: filmy (MP4, MKV, MOV, WEBM) i zdjęcia (JPG, PNG, GIF, WEBP) w pętli, kolejność ustawiana w panelu, czas zdjęcia, obrót (0/90/180/270), dźwięk włączony albo wyłączony
- **Strona WWW**: przeglądarka na pełnym ekranie z jednym adresem
- **Panel WWW**: logowanie, wgrywanie, podgląd, kolejność i usuwanie plików, wybór, co wyświetlać, ponowne uruchomienie ekranu, zmiana hasła
- bez pulpitu: mpv i przeglądarka rysują prosto na ekranie (DRM/KMS), urządzenie nie potrzebuje X
- gdy nie ma czego wyświetlać, na ekranie jest adres panelu i adres IP
- strona pokazowa z lekkimi animacjami pod `http://<nazwa-urządzenia>.local/static/demo/index.html` (dobra na pierwszą stronę WWW i test płynności)

Języki panelu: angielski i polski, wybierane według języka przeglądarki (u góry linki EN · PL). Kolejne języki: nowy słownik w `panel/teksty.py`.

## Instalacja z pakietu (każda płytka z Debianem / Armbianem)

Pakiet jest `all` (sam Python), więc ten sam `.deb` działa na armhf, arm64 i amd64.

```bash
# Debian 13 / Armbian z Debianem: strony WWW przez cog (WPE WebKit)
sudo apt install ./ekranis-solo_0.1.1_all.deb cog

# Ubuntu 26.04 na armhf nie ma cog: strony WWW przez Chromium w cage
sudo apt install ./ekranis-solo_0.1.1_all.deb cage chromium
```

Przeglądarka jest wybierana przy pierwszej instalacji (najpierw cog, potem cage + Chromium) i zapisywana w `/etc/ekranis-solo/odtwarzacz.json`. Usługi startują od razu; pulpit (menedżer logowania) działający na ekranie zostaje zatrzymany, bo kiosk przejmuje ekran.

| Polecenie | Co robi |
|---|---|
| `sudo apt install ./ekranis-solo_<nowa>_all.deb` | aktualizacja, pliki i ustawienia zostają |
| `sudo apt remove ekranis-solo` | usuwa program, pliki z panelu zostają w `/var/lib/ekranis-solo` |
| `sudo apt purge ekranis-solo` | usuwa wszystko, także pliki, ustawienia i użytkownika `ekranis` |

Budowanie pakietu: `pakiet/zbuduj-deb.sh` (potrzebny tylko `dpkg-deb`), wynik w `dist/`.

Bez pakietu, z tego katalogu: `sudo ./instaluj.sh --start` (`--www cog`, `--www chromium` albo `--www brak`).

**Pierwsze logowanie do panelu:** użytkownik `admin`, hasło `ekranis`. Panel od razu prosi o nowe hasło.

## Gotowy obraz dla Banana Pro

**Ekranis Solo for A20**: obraz dla LeMaker Banana Pro / Banana Pi Pro (Allwinner A20) z ekranem LeMaker, na bazie oficjalnego Armbiana minimal (Debian 13): [banana-a20/ekranis-solo-a20](https://github.com/cyryllo/banana-a20/tree/master/ekranis-solo-a20/README.pl.md).

## Jak to działa

| Część | Gdzie |
|---|---|
| `odtwarzacz.py` (odtwarzacz, tylko biblioteka standardowa Pythona) | `/opt/ekranis-solo`, usługa `ekranis-solo-odtwarzacz` na tty1 |
| `panel/` (Flask + waitress) | `/opt/ekranis-solo/panel`, usługa `ekranis-solo-panel`, port 80 |
| pliki i ustawienia z panelu, hasło panelu | `/var/lib/ekranis-solo` |
| ustawienia urządzenia: opcje mpv, polecenie przeglądarki | `/etc/ekranis-solo/odtwarzacz.json` |

Obie usługi działają jako użytkownik systemowy `ekranis`. Usługa odtwarzacza otwiera własną sesję logowania na tty1 (`PAMName=login`), więc mpv, cog i cage mogą używać ekranu bez roota. Panel zapisuje `ustawienia.json`; odtwarzacz czyta go co 2 sekundy i zmienia obraz przez gniazdo IPC mpv, bez restartu. Przeglądarka dostaje pusty motyw kursora, więc strzałka myszy nie wisi na środku ekranu.

Ustawienia w `/etc/ekranis-solo/odtwarzacz.json` (po zmianie: `sudo systemctl restart ekranis-solo-odtwarzacz`):

| Klucz | Domyślnie | Przykład |
|---|---|---|
| `mpv_opcje` | `--vo=gpu --gpu-context=drm --hwdec=auto-safe` | `--drm-connector=HDMI-A-1` dla stałego wyjścia |
| `www_polecenie` | `cog --platform=drm {url}` | polecenie przeglądarki, `{url}` zamienia się na adres |

## Sprawdzone

Banana Pi Pro (Allwinner A20, 1 GB RAM, ekran LeMaker 7" 1024x600):

| Co | Wynik |
|---|---|
| zdjęcia | około 1% procesora |
| film 1024x576, 30 kl/s (H.264) | płynnie, 0 zgubionych klatek, około 120% procesora (2 rdzenie) |
| film 1280x720, 30 kl/s | 1 do 10% zgubionych klatek, około 185% procesora (dekodowanie programowe) |
| strona WWW, cage + Chromium 149 (Ubuntu) | działa, zajęte około 250 MB RAM, ale rysuje procesor |
| instalacja z pakietu, aktualizacja instalacji ze skryptu | działa, pliki i ustawienia zostają |

Na słabszych płytkach przygotuj filmy w rozdzielczości ekranu. Chromium wymaga OpenGL ES 3.0, a Mali-400 w A20 ma tylko ES 2.0, więc tam Chromium rysuje wszystko procesorem. cog (WPE WebKit) działa z ES 2.0. Animacje na własnych stronach: tylko `transform` i `opacity`, są tanie dla przeglądarki.

## Licencja

AGPL-3.0-only, tak jak Ekranis (`LICENSE`). mpv, cog/WPE WebKit, cage i Chromium działają jako osobne programy. Stopka panelu prowadzi do kodu źródłowego (ustaw `EKRANIS_SOLO_ZRODLO` w usłudze panelu na własny adres, jeśli zmieniasz kod).
