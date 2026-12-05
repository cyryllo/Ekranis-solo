#!/usr/bin/env python3
"""Ekranis Solo: odtwarzacz na ekranie urzadzenia.

CO: pokazuje na pelnym ekranie albo playliste filmow i zdjec (mpv), albo strone
    WWW (cog, WPE WebKit). Co 2 s czyta ustawienia zapisane przez panel WWW
    i zmienia to, co jest na ekranie, bez restartu uslugi.
DLACZEGO mpv i cog bez pulpitu: oba rysuja bezposrednio przez DRM/KMS, wiec
    plytka nie potrzebuje X ani menedzera okien (mniej pamieci, szybszy start).

Pochodzi z Ekranisa (prezentacja.py, sterowanie mpv przez IPC z agenta,
pomysl z cog z docs/todo.md), licencja AGPL-3.0-only.
Tylko biblioteka standardowa Pythona.
"""

import collections
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time

DANE = os.environ.get("EKRANIS_SOLO_DANE", "/var/lib/ekranis-solo")
RUN = os.environ.get("EKRANIS_SOLO_RUN", "/run/ekranis-solo")
KONFIG = os.environ.get("EKRANIS_SOLO_KONFIG", "/etc/ekranis-solo/odtwarzacz.json")
MEDIA = os.path.join(DANE, "media")
USTAWIENIA = os.path.join(DANE, "ustawienia.json")
PLAYLISTA = os.path.join(RUN, "playlista.m3u")
STAN = os.path.join(RUN, "stan.json")
GNIAZDO = os.path.join(RUN, "mpv.sock")
ODSWIEZ = os.path.join(RUN, "odswiez")
NAZWA_SIECI = socket.gethostname()

OBRAZY = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
FILMY = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v"}

DOMYSLNE_USTAWIENIA = {
    "tryb": "media",  # media albo www
    "url": "",
    "czas_obrazu": 10,
    "obrot": 0,
    "dzwiek": False,
    "kolejnosc": [],
}

# CO: opcje mpv, wspolne dla wszystkich plytek; reszta (sterownik obrazu,
# dekodowanie sprzetowe, wybor zlacza) w /etc/ekranis-solo/odtwarzacz.json.
# DLACZEGO te wartosci: z prezentacja.py Ekranisa (pamiec podreczna, wczytywanie
# nastepnego pliku w tle), dzialaja od miesiecy na ekranach z mpv.
MPV_OPCJE = [
    "--fs",
    "--idle=yes",
    "--force-window=yes",  # czarny ekran z napisem, gdy nie ma czego grac
    "--loop-playlist=inf",
    "--no-osc",
    "--osd-bar=no",
    "--osd-level=1",
    "--osd-font-size=40",
    "--no-input-default-bindings",
    "--input-terminal=no",
    "--msg-level=all=warn",
    "--keep-open=no",
    "--cache=yes",
    "--demuxer-max-bytes=32MiB",
    "--demuxer-max-back-bytes=4MiB",
    "--demuxer-readahead-secs=5",
    "--prefetch-playlist=yes",
]

# CO: ustawienia dla konkretnej plytki, do zmiany bez ruszania kodu.
# DLACZEGO vo=gpu + drm + hwdec=auto-safe: rysowanie przez OpenGL ES (lima na
# A20, v3d na RPi), dekodowanie sprzetowe tam, gdzie mpv uzna je za pewne.
DOMYSLNY_KONFIG = {
    "mpv_opcje": ["--vo=gpu", "--gpu-context=drm", "--hwdec=auto-safe"],
    "www_polecenie": ["cog", "--platform=drm", "--platform-params=renderer=gles", "{url}"],
}


def log(*tekst):
    print(*tekst, flush=True)


def czytaj_json(sciezka, domyslne):
    try:
        with open(sciezka, encoding="utf-8") as f:
            dane = json.load(f)
        if isinstance(dane, dict):
            return {**domyslne, **dane}
    except (OSError, ValueError):
        pass
    return dict(domyslne)


def zapisz_json(sciezka, dane):
    # DLACZEGO przez plik tymczasowy: panel czyta stan w dowolnej chwili,
    # nie moze trafic na polowe pliku.
    tmp = f"{sciezka}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dane, f, ensure_ascii=False, indent=1)
    os.replace(tmp, sciezka)


def adres_ip():
    # DLACZEGO UDP connect: niczego nie wysyla, a system wybiera adres
    # interfejsu, ktorym wychodzi ruch (Wi-Fi albo kabel).
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
    except OSError:
        return None


KURSORY = os.path.join(DANE, "kursory")
NAZWY_KURSOROW = ["default", "left_ptr", "arrow", "top_left_arrow", "pointer", "hand1", "hand2",
                  "text", "xterm", "ibeam", "wait", "watch", "progress", "left_ptr_watch", "crosshair",
                  "move", "grab", "grabbing", "not-allowed", "help", "context-menu"]


def pusty_kursor():
    """Tworzy motyw kursora z przezroczystym obrazkiem 1x1 i zwraca zmienne srodowiska.

    DLACZEGO: kompozytor cage (i Chromium) rysuje strzalke myszy na srodku ekranu,
    nawet gdy myszy nie ma (wystarczy ekran dotykowy). cage nie ma opcji ukrycia
    kursora, ale czyta motyw kursora z XCURSOR_THEME/XCURSOR_PATH.
    """
    import struct
    katalog = os.path.join(KURSORY, "ekranis-pusty", "cursors")
    os.makedirs(katalog, exist_ok=True)
    # CO: plik Xcursor: naglowek, jeden wpis spisu tresci, obraz 1x1 (piksel ARGB = 0).
    obraz = struct.pack("<9I", 36, 0xFFFD0002, 1, 1, 1, 1, 0, 0, 0) + struct.pack("<I", 0)
    dane = b"Xcur" + struct.pack("<3I", 16, 0x10000, 1) + struct.pack("<3I", 0xFFFD0002, 1, 28) + obraz
    for nazwa in NAZWY_KURSOROW:
        sciezka = os.path.join(katalog, nazwa)
        if not os.path.exists(sciezka):
            with open(sciezka, "wb") as f:
                f.write(dane)
    with open(os.path.join(KURSORY, "ekranis-pusty", "index.theme"), "w") as f:
        f.write("[Icon Theme]\nName=ekranis-pusty\n")
    return {"XCURSOR_PATH": KURSORY, "XCURSOR_THEME": "ekranis-pusty", "XCURSOR_SIZE": "1"}


def pliki_w_kolejnosci(kolejnosc):
    """Pliki z katalogu media: najpierw wg kolejnosci z panelu, nowe na koncu (wg nazwy)."""
    try:
        nazwy = sorted(
            n for n in os.listdir(MEDIA)
            if not n.startswith(".") and os.path.splitext(n)[1].lower() in OBRAZY | FILMY
            and os.path.isfile(os.path.join(MEDIA, n))
        )
    except OSError:
        return []
    pozycja = {n: i for i, n in enumerate(kolejnosc)}
    return sorted(nazwy, key=lambda n: (pozycja.get(n, len(pozycja)), n))


class MpvIPC:
    """Klient gniazda IPC mpv (JSON), jak w agencie Ekranisa."""

    def __init__(self, sciezka, timeout=5.0):
        self.sciezka = sciezka
        self.timeout = timeout
        self._id = 0

    def call(self, *args):
        self._id += 1
        rid = self._id
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(self.timeout)
            sock.connect(self.sciezka)
            sock.sendall((json.dumps({"command": list(args), "request_id": rid}) + "\n").encode())
            bufor = b""
            while True:
                kawalek = sock.recv(65536)
                if not kawalek:
                    raise OSError("mpv zamknal polaczenie")
                bufor += kawalek
                while b"\n" in bufor:
                    linia, bufor = bufor.split(b"\n", 1)
                    if not linia.strip():
                        continue
                    odp = json.loads(linia)
                    if odp.get("request_id") != rid:
                        continue  # zdarzenia mpv
                    if odp.get("error") != "success":
                        raise OSError(f"{args[0]}: {odp.get('error')}")
                    return odp.get("data")

    def ustaw(self, nazwa, wartosc):
        return self.call("set_property", nazwa, wartosc)

    def pobierz(self, nazwa):
        try:
            return self.call("get_property", nazwa)
        except OSError:
            return None


class Odtwarzacz:
    def __init__(self):
        self.konfig = czytaj_json(KONFIG, DOMYSLNY_KONFIG)
        self.mpv = None
        self.www = None
        self.www_url = None
        self.ipc = MpvIPC(GNIAZDO)
        self.sygnatura = None
        self.blad = ""
        # CO: chwile startow i upadkow przegladarki z ostatniej minuty.
        self.upadki = collections.deque()
        self.wstrzymane_do = 0.0

    # --- procesy -----------------------------------------------------------

    def _zatrzymaj(self, proc):
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()

    def zatrzymaj_wszystko(self):
        self._zatrzymaj(self.www)
        self._zatrzymaj(self.mpv)
        self.www = self.mpv = None

    def uruchom_mpv(self):
        if self.mpv and self.mpv.poll() is None:
            return True
        # DLACZEGO najpierw zamkniecie przegladarki: tylko jeden program moze
        # rysowac przez DRM naraz (jest "wlascicielem" ekranu).
        self._zatrzymaj(self.www)
        self.www = None
        try:
            os.unlink(GNIAZDO)
        except FileNotFoundError:
            pass
        polecenie = ["mpv", *MPV_OPCJE, *self.konfig["mpv_opcje"], f"--input-ipc-server={GNIAZDO}"]
        log("start mpv:", " ".join(polecenie))
        self.mpv = subprocess.Popen(polecenie, stdin=subprocess.DEVNULL)
        self.sygnatura = None
        for _ in range(50):
            if os.path.exists(GNIAZDO):
                return True
            if self.mpv.poll() is not None:
                break
            time.sleep(0.1)
        self.blad = "mpv nie wystartowal (szczegoly: journalctl -t ekranis-solo)"
        log(self.blad)
        return False

    def uruchom_www(self, url):
        if self.www and self.www.poll() is None and self.www_url == url:
            return
        self._zatrzymaj(self.www)
        self._zatrzymaj(self.mpv)
        self.mpv = None
        self.sygnatura = None
        polecenie = [url if a == "{url}" else a for a in self.konfig["www_polecenie"]]
        log("start przegladarki:", " ".join(polecenie))
        try:
            srodowisko = dict(os.environ)
            try:
                srodowisko.update(pusty_kursor())
            except OSError as exc:
                log("bez ukrycia kursora:", exc)
            # DLACZEGO wyjscie przez potok: cog pisze "renderer process crashed",
            # gdy pada proces rysujacy strone, a sam dziala dalej i w kolko ja
            # wczytuje; tylko z jego komunikatow da sie to zauwazyc.
            self.www = subprocess.Popen(polecenie, stdin=subprocess.DEVNULL, env=srodowisko,
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
            threading.Thread(target=self._czytaj_przegladarke, args=(self.www,), daemon=True).start()
            self.www_url = url
            self.upadki.append(time.time())  # kazdy start tez sie liczy (przegladarka, ktora sama pada)
        except OSError as exc:
            self.www = None
            self.blad = f"nie da sie uruchomic przegladarki: {exc}"
            log(self.blad)

    def _czytaj_przegladarke(self, proc):
        # CO: przekazuje komunikaty przegladarki do dziennika i liczy upadki strony.
        for linia in proc.stdout:
            linia = linia.rstrip()
            if "a11y bus" in linia:
                continue  # bez znaczenia, WebKit pisze to przy kazdym starcie
            log("www:", linia)
            if "renderer process crashed" in linia or "web process crashed" in linia.lower():
                self.upadki.append(time.time())

    def przegladarka_sie_wysypuje(self):
        """True, gdy w ostatniej minucie bylo co najmniej 4 starty albo upadki strony."""
        granica = time.time() - 60
        while self.upadki and self.upadki[0] < granica:
            self.upadki.popleft()
        return len(self.upadki) >= 4

    # --- tryby -------------------------------------------------------------

    def napis_powitalny(self, powod):
        ip = adres_ip()
        linie = ["Ekranis Solo", "", powod, "", f"Panel: http://{NAZWA_SIECI}.local"]
        linie.append(f"http://{ip}" if ip else "Brak sieci: podlacz kabel albo ustaw Wi-Fi (nmtui)")
        try:
            # DLACZEGO dlugi czas: napis ma wisiec, dopoki nie pojawi sie tresc;
            # petla i tak odswieza go co 2 s (np. po zmianie adresu IP).
            self.ipc.call("show-text", "\n".join(linie), 600000)
        except OSError:
            pass

    def tryb_media(self, ust, wymus):
        if not self.uruchom_mpv():
            return
        pliki = pliki_w_kolejnosci(ust["kolejnosc"])
        stan_plikow = []
        for n in pliki:
            try:
                st = os.stat(os.path.join(MEDIA, n))
                stan_plikow.append((n, st.st_size, int(st.st_mtime)))
            except OSError:
                pass
        sygnatura = (tuple(stan_plikow), int(ust["czas_obrazu"]), int(ust["obrot"]), bool(ust["dzwiek"]))
        if sygnatura == self.sygnatura and not wymus:
            if not pliki:
                self.napis_powitalny("Brak plikow do wyswietlenia.")
            return
        try:
            self.ipc.ustaw("image-display-duration", max(1, int(ust["czas_obrazu"])))
            self.ipc.ustaw("video-rotate", int(ust["obrot"]) % 360)
            self.ipc.ustaw("mute", not ust["dzwiek"])
            if pliki:
                # DLACZEGO lista w pliku m3u: jedno polecenie podmienia cala
                # playliste, mpv nie miga miedzy kolejnymi loadfile.
                with open(PLAYLISTA, "w", encoding="utf-8") as f:
                    f.write("\n".join(os.path.join(MEDIA, n) for n in pliki) + "\n")
                self.ipc.call("loadlist", PLAYLISTA, "replace")
                self.ipc.call("show-text", "", 1)
            else:
                self.ipc.call("stop")
                self.napis_powitalny("Brak plikow do wyswietlenia.")
            self.sygnatura = sygnatura
            self.blad = ""
            log(f"playlista: {len(pliki)} plikow, obraz {ust['czas_obrazu']} s, obrot {ust['obrot']}")
        except OSError as exc:
            self.blad = f"sterowanie mpv: {exc}"
            log(self.blad)

    def tryb_www(self, ust):
        url = ust["url"].strip()
        if not url.lower().startswith(("http://", "https://")):
            # DLACZEGO: bez poprawnego adresu lepszy jest napis z adresem panelu
            # niz pusta przegladarka.
            if self.uruchom_mpv():
                try:
                    self.ipc.call("stop")
                except OSError:
                    pass
                # DLACZEGO: po powrocie do trybu playlisty trzeba ja wczytac od nowa.
                self.sygnatura = None
                self.napis_powitalny("Tryb strony WWW: ustaw adres strony w panelu.")
            return
        if time.time() < self.wstrzymane_do:
            self.napis_powitalny("Strona WWW nie dziala, ponowna proba za chwile.")
            return
        if self.przegladarka_sie_wysypuje():
            # CO: przegladarka albo strona pada w kolko: zamiast starego obrazu na
            # ekranie napis z adresem panelu, nowa proba po minucie.
            # DLACZEGO: cog sam w nieskonczonosc wczytuje strone od nowa, a ekran
            # pokazuje wtedy to, co bylo na nim wczesniej.
            self.blad = "przegladarka albo strona WWW sie wysypuje (szczegoly: journalctl -t ekranis-solo)"
            log(self.blad)
            self._zatrzymaj(self.www)
            self.www = None
            self.www_url = None
            self.upadki.clear()
            self.wstrzymane_do = time.time() + 60
            if self.uruchom_mpv():
                try:
                    self.ipc.call("stop")
                except OSError:
                    pass
                self.sygnatura = None
                self.napis_powitalny("Strona WWW nie dziala, ponowna proba za chwile.")
            return
        if self.www and self.www.poll() is None and self.www_url == url and self.blad.startswith("przegladarka"):
            self.blad = ""
        self.uruchom_www(url)

    # --- glowna petla ------------------------------------------------------

    def zapisz_stan(self, ust):
        teraz = None
        if self.mpv and self.mpv.poll() is None and ust["tryb"] == "media":
            teraz = self.ipc.pobierz("filename")
        zapisz_json(STAN, {
            "czas": int(time.time()),
            "tryb": ust["tryb"],
            "mpv": bool(self.mpv and self.mpv.poll() is None),
            "przegladarka": bool(self.www and self.www.poll() is None),
            "teraz": teraz or (self.www_url if self.www and self.www.poll() is None else None),
            "ip": adres_ip(),
            "blad": self.blad,
        })

    def krok(self):
        ust = czytaj_json(USTAWIENIA, DOMYSLNE_USTAWIENIA)
        wymus = False
        if os.path.exists(ODSWIEZ):
            # CO: przycisk "Odswiez ekran" w panelu: nowy start mpv albo przegladarki.
            os.unlink(ODSWIEZ)
            self.zatrzymaj_wszystko()
            wymus = True
            log("odswiezenie z panelu")
        if ust["tryb"] == "www":
            self.tryb_www(ust)
        else:
            self.tryb_media(ust, wymus)
        self.zapisz_stan(ust)


def main():
    os.makedirs(MEDIA, exist_ok=True)
    os.makedirs(RUN, exist_ok=True)
    if not os.path.exists(USTAWIENIA):
        zapisz_json(USTAWIENIA, DOMYSLNE_USTAWIENIA)
    odtwarzacz = Odtwarzacz()

    def koniec(*_):
        odtwarzacz.zatrzymaj_wszystko()
        sys.exit(0)

    signal.signal(signal.SIGTERM, koniec)
    signal.signal(signal.SIGINT, koniec)
    while True:
        try:
            odtwarzacz.krok()
        except Exception as exc:  # noqa: BLE001 - odtwarzacz ma dzialac dalej
            log("blad:", repr(exc))
        time.sleep(2)


if __name__ == "__main__":
    main()
