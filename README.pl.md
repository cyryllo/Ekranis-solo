[English](README.md) | **Polski**

# Ekranis Solo

Prosty kiosk na **jeden ekran**: urządzenie startuje od razu na pełnym ekranie i pokazuje albo playlistę filmów i zdjęć, albo stronę WWW. Wszystko ustawia się w małym panelu WWW na samym urządzeniu, pod adresem `http://<nazwa-urządzenia>.local`.

Ekranis Solo to wersja na jeden ekran systemu [Ekranis](https://github.com/cyryllo), który zarządza wieloma ekranami z jednego serwera. Wyrosła z pierwszego odtwarzacza Ekranisa (`prezentacja.py` + panel we Flasku).

## Co potrafi

- **Playlista**: filmy (MP4, MKV, MOV, WEBM) i zdjęcia (JPG, PNG, GIF, WEBP) w pętli, kolejność ustawiana w panelu, czas zdjęcia, obrót (0/90/180/270), dźwięk włączony albo wyłączony
- **Strona WWW**: przeglądarka na pełnym ekranie z jednym adresem
- **Panel WWW**: logowanie, wgrywanie, podgląd, kolejność i usuwanie plików, wybór, co wyświetlać, ponowne uruchomienie ekranu, zmiana hasła; po angielsku i po polsku
- bez pulpitu: mpv i przeglądarka rysują prosto na ekranie (DRM/KMS), płytka nie potrzebuje X
- gdy nie ma czego wyświetlać, na ekranie jest adres panelu i adres IP

## Instalacja

Na Debianie, Armbianie albo Ubuntu, jako root, z tego katalogu:

```bash
sudo ./instaluj.sh --start
```

| Opcja | Znaczenie |
|---|---|
| `--www cog` | strony przez `cog` (WPE WebKit), lekki, rysuje prosto na ekranie; jest w Debianie 13 |
| `--www chromium` | strony przez Chromium w kompozytorze kiosku `cage` (więcej pamięci) |
| `--www brak` | bez trybu strony WWW |
| `--start` | od razu uruchom usługi |

Bez `--www` skrypt bierze `cog`, a gdy go nie ma w repozytoriach (np. Ubuntu 26.04 na armhf), `cage` + Chromium. Instalacja działa też w chroocie przy budowaniu obrazu.

Pierwsze logowanie do panelu: użytkownik `admin`, hasło `ekranis`; panel od razu prosi o nowe hasło.

## Jak to działa

| Część | Gdzie |
|---|---|
| `odtwarzacz.py` (odtwarzacz, tylko biblioteka standardowa Pythona) | `/opt/ekranis-solo`, usługa `ekranis-solo-odtwarzacz` na tty1 |
| `panel/` (Flask + waitress) | `/opt/ekranis-solo/panel`, usługa `ekranis-solo-panel`, port 80 |
| pliki i ustawienia z panelu | `/var/lib/ekranis-solo` |
| ustawienia płytki (opcje mpv, polecenie przeglądarki) | `/etc/ekranis-solo/odtwarzacz.json` |

Obie usługi działają jako użytkownik systemowy `ekranis`. Usługa odtwarzacza otwiera własną sesję logowania na tty1 (`PAMName=login`), więc mpv, cog i cage mogą używać ekranu bez roota. Panel zapisuje `ustawienia.json`, odtwarzacz czyta go co 2 sekundy i zmienia obraz przez gniazdo IPC mpv, bez restartu.

## Sprawdzone

Banana Pi Pro (Allwinner A20, 1 GB RAM, ekran LeMaker 7" 1024x600), Armbian 26.11.3:

| Co | Wynik |
|---|---|
| zdjęcia | około 1% procesora |
| film 1024x576, 30 kl/s (H.264) | płynnie, 0 zgubionych klatek, około 120% procesora (2 rdzenie) |
| film 1280x720, 30 kl/s | 1 do 10% zgubionych klatek, około 185% procesora (dekodowanie programowe) |
| strona WWW (cage + Chromium 149) | działa, zajęte około 250 MB RAM |

Na słabszych płytkach przygotuj filmy w rozdzielczości ekranu.

## Licencja

AGPL-3.0-only, tak jak Ekranis (`LICENSE`). mpv, cog/WPE WebKit, cage i Chromium działają jako osobne programy.
