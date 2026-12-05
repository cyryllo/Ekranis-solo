"""Ekranis Solo: panel WWW do zarzadzania jednym ekranem.

CO: logowanie, wybor trybu (playlista filmow i zdjec albo strona WWW), adres
    strony, wgrywanie, kolejnosc, podglad i usuwanie plikow, czas zdjecia,
    obrot, dzwiek, odswiezenie ekranu, zmiana hasla.
DLACZEGO bez bazy danych: jeden ekran, kilka ustawien; wszystko w jednym pliku
    JSON, ktory co 2 s czyta odtwarzacz (odtwarzacz.py).

Na podstawie starego panelu Ekranisa (Flask + waitress), AGPL-3.0-only.
Wiele ekranow naraz obsluguje pelny Ekranis.
"""

import json
import os
import pathlib
import shutil
import uuid
import zipfile
from datetime import datetime, timedelta

from flask import (
    Flask,
    abort,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from werkzeug.utils import secure_filename

import auth
from teksty import TEKSTY

DANE = pathlib.Path(os.environ.get("EKRANIS_SOLO_DANE", "/var/lib/ekranis-solo"))
RUN = pathlib.Path(os.environ.get("EKRANIS_SOLO_RUN", "/run/ekranis-solo"))
MEDIA = DANE / "media"
WGRYWANE = DANE / ".wgrywane"  # ten sam system plikow co MEDIA, wiec os.replace jest atomowe
USTAWIENIA = DANE / "ustawienia.json"
STRONA = DANE / "strona"  # wlasna strona WWW z pliku ZIP, pod adresem /strona/
STRONA_URL = "http://127.0.0.1/strona/index.html"
MAX_STRONA_PLIKOW = 5000
MAX_STRONA_ROZMIAR = 1024 ** 3  # 1 GiB po rozpakowaniu
STAN = RUN / "stan.json"
ODSWIEZ = RUN / "odswiez"
ZRODLO = os.environ.get("EKRANIS_SOLO_ZRODLO", "https://github.com/cyryllo/Ekranis-solo")

OBRAZY = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
FILMY = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v"}
MAX_WGRANIE = 2 * 1024 ** 3  # 2 GiB na jedno wgranie

DOMYSLNE_USTAWIENIA = {"tryb": "media", "url": "", "czas_obrazu": 10, "obrot": 0, "dzwiek": False, "kolejnosc": []}

sekrety = auth.wczytaj_sekrety()
app = Flask(__name__)
app.secret_key = sekrety["secret_key"]
app.config["MAX_CONTENT_LENGTH"] = MAX_WGRANIE
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
# DLACZEGO bez Secure: panel dziala po HTTP w sieci lokalnej, ciasteczko z
# Secure nie zostaloby wyslane.
app.config["SESSION_COOKIE_SECURE"] = False
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=8)


# --- jezyk -------------------------------------------------------------------

@app.before_request
def wybierz_jezyk():
    # CO: polski, gdy przegladarka woli polski, w innym razie angielski.
    jezyk = request.args.get("lang") or session.get("lang")
    if jezyk not in TEKSTY:
        jezyk = request.accept_languages.best_match(["en", "pl"], default="en")
    if request.args.get("lang") in TEKSTY:
        session["lang"] = jezyk
    g.lang = jezyk


@app.context_processor
def dodaj_teksty():
    def t(klucz, **kw):
        tekst = TEKSTY[g.lang].get(klucz) or TEKSTY["en"].get(klucz, klucz)
        return tekst.format(**kw) if kw else tekst
    return {"t": t, "lang": g.lang, "zrodlo": ZRODLO}


def t(klucz, **kw):
    tekst = TEKSTY[g.lang].get(klucz) or TEKSTY["en"].get(klucz, klucz)
    return tekst.format(**kw) if kw else tekst


# --- pliki i ustawienia ------------------------------------------------------

def przygotuj_katalogi():
    MEDIA.mkdir(parents=True, exist_ok=True)
    WGRYWANE.mkdir(exist_ok=True)
    # DLACZEGO: to, co zostalo w .wgrywane, to resztki przerwanych wgran.
    for wpis in WGRYWANE.iterdir():
        if wpis.is_file():
            wpis.unlink(missing_ok=True)


przygotuj_katalogi()


@app.after_request
def naglowki_bezpieczenstwa(odp):
    odp.headers["X-Content-Type-Options"] = "nosniff"
    odp.headers["X-Frame-Options"] = "DENY"
    odp.headers["Referrer-Policy"] = "same-origin"
    return odp


@app.errorhandler(413)
def za_duzy(_e):
    flash(t("za_duzy"), "error")
    return redirect(url_for("index" if session.get("zalogowany") else "login"))


def czytaj_ustawienia():
    try:
        dane = json.loads(USTAWIENIA.read_text(encoding="utf-8"))
        if isinstance(dane, dict):
            return {**DOMYSLNE_USTAWIENIA, **dane}
    except (OSError, ValueError):
        pass
    return dict(DOMYSLNE_USTAWIENIA)


def zapisz_ustawienia(ust):
    tmp = USTAWIENIA.with_suffix(".tmp")
    tmp.write_text(json.dumps(ust, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, USTAWIENIA)


def czytaj_stan():
    try:
        return json.loads(STAN.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def ludzki_rozmiar(bajty):
    rozmiar = float(bajty)
    for jedn in ("B", "KB", "MB", "GB"):
        if rozmiar < 1024 or jedn == "GB":
            return f"{int(rozmiar)} {jedn}" if jedn == "B" else f"{rozmiar:.1f} {jedn}"
        rozmiar /= 1024
    return f"{rozmiar:.1f} GB"


def rodzaj(nazwa):
    k = pathlib.Path(nazwa).suffix.lower()
    return "image" if k in OBRAZY else "video" if k in FILMY else "other"


def pliki_w_kolejnosci(kolejnosc):
    """Ta sama kolejnosc co w odtwarzaczu: wg listy z panelu, nowe pliki na koncu."""
    nazwy = sorted(
        w.name for w in MEDIA.iterdir()
        if w.is_file() and not w.name.startswith(".") and rodzaj(w.name) != "other"
    )
    pozycja = {n: i for i, n in enumerate(kolejnosc)}
    return sorted(nazwy, key=lambda n: (pozycja.get(n, len(pozycja)), n))


def bezpieczna_sciezka(nazwa):
    if not nazwa or secure_filename(nazwa) != nazwa:
        return None
    sciezka = (MEDIA / nazwa).resolve()
    if sciezka.parent != MEDIA.resolve() or not sciezka.is_file():
        return None
    return sciezka


def sprawdz_csrf():
    if not auth.sprawdz_csrf(request.form.get("csrf_token")):
        abort(400)


# --- logowanie -----------------------------------------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("zalogowany"):
        return redirect(url_for("index"))
    if request.method == "POST":
        ip = request.remote_addr or "?"
        if auth.zablokowany(ip):
            flash(t("za_duzo_prob"), "error")
            return render_template("login.html", csrf_token=auth.token_csrf()), 429
        sprawdz_csrf()
        if auth.sprawdz_haslo(request.form.get("username", ""), request.form.get("password", "")):
            jezyk = session.get("lang")
            session.clear()
            if jezyk:
                session["lang"] = jezyk
            session["zalogowany"] = True
            session.permanent = True
            auth.udane_logowanie(ip)
            return redirect(url_for("index"))
        auth.nieudane_logowanie(ip)
        flash(t("zle_haslo"), "error")
    return render_template("login.html", csrf_token=auth.token_csrf())


@app.route("/logout")
def logout():
    jezyk = session.get("lang")
    session.clear()
    if jezyk:
        session["lang"] = jezyk
    return redirect(url_for("login"))


@app.route("/haslo", methods=["GET", "POST"])
@auth.wymaga_logowania(pozwol_bez_zmiany_hasla=True)
def haslo():
    if request.method == "POST":
        sprawdz_csrf()
        nowe = request.form.get("nowe", "")
        if not auth.sprawdz_haslo(auth.uzytkownik(), request.form.get("obecne", "")):
            flash(t("zle_obecne_haslo"), "error")
        elif len(nowe) < 8:
            flash(t("haslo_za_krotkie"), "error")
        elif nowe != request.form.get("powtorz", ""):
            flash(t("hasla_rozne"), "error")
        else:
            auth.zmien_haslo(nowe)
            flash(t("haslo_zmienione"), "success")
            return redirect(url_for("index"))
    return render_template("haslo.html", csrf_token=auth.token_csrf(), wymuszona=auth.trzeba_zmienic_haslo())


# --- glowna strona i akcje ---------------------------------------------------------

@app.route("/")
@auth.wymaga_logowania()
def index():
    ust = czytaj_ustawienia()
    pliki = []
    razem = 0
    for nazwa in pliki_w_kolejnosci(ust["kolejnosc"]):
        st = (MEDIA / nazwa).stat()
        razem += st.st_size
        pliki.append({
            "nazwa": nazwa,
            "rozmiar": ludzki_rozmiar(st.st_size),
            "data": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
            "rodzaj": rodzaj(nazwa),
        })
    wolne = os.statvfs(DANE)
    return render_template(
        "index.html",
        ust=ust,
        pliki=pliki,
        razem=ludzki_rozmiar(razem),
        wolne=ludzki_rozmiar(wolne.f_bavail * wolne.f_frsize),
        stan=czytaj_stan(),
        strona=info_strony(),
        strona_url=STRONA_URL,
        csrf_token=auth.token_csrf(),
    )


@app.route("/stan")
@auth.wymaga_logowania()
def stan():
    return jsonify(czytaj_stan())


@app.route("/ustawienia", methods=["POST"])
@auth.wymaga_logowania()
def ustawienia():
    sprawdz_csrf()
    ust = czytaj_ustawienia()
    tryb = request.form.get("tryb", "media")
    url = request.form.get("url", "").strip()
    if tryb == "www" and not url.lower().startswith(("http://", "https://")):
        flash(t("zly_adres"), "error")
        return redirect(url_for("index"))
    try:
        czas = min(3600, max(1, int(request.form.get("czas_obrazu", "10"))))
        obrot = int(request.form.get("obrot", "0"))
    except ValueError:
        abort(400)
    if obrot not in (0, 90, 180, 270):
        abort(400)
    ust.update(tryb="www" if tryb == "www" else "media", url=url, czas_obrazu=czas, obrot=obrot,
               dzwiek=request.form.get("dzwiek") == "1")
    zapisz_ustawienia(ust)
    flash(t("zapisano"), "success")
    return redirect(url_for("index"))


@app.route("/wgraj", methods=["POST"])
@auth.wymaga_logowania()
def wgraj():
    sprawdz_csrf()
    udane, odrzucone = [], []
    for plik in request.files.getlist("plik"):
        if not plik or not plik.filename:
            continue
        nazwa = secure_filename(plik.filename)
        if not nazwa or rodzaj(nazwa) == "other":
            odrzucone.append(f"{plik.filename} ({t('zly_typ')})")
            continue
        cel = MEDIA / nazwa
        if cel.exists():
            odrzucone.append(f"{nazwa} ({t('juz_jest')})")
            continue
        # DLACZEGO przez katalog tymczasowy: odtwarzacz nie moze zobaczyc
        # polowy pliku w trakcie wgrywania.
        tmp = WGRYWANE / f"{uuid.uuid4().hex}_{nazwa}"
        try:
            plik.save(tmp)
            os.replace(tmp, cel)
            udane.append(nazwa)
        except OSError:
            tmp.unlink(missing_ok=True)
            odrzucone.append(f"{nazwa} ({t('blad_zapisu')})")
    if udane:
        flash(t("wgrano", pliki=", ".join(udane)), "success")
    if odrzucone:
        flash(t("odrzucono", pliki=", ".join(odrzucone)), "error")
    if not udane and not odrzucone:
        flash(t("nie_wybrano"), "error")
    return redirect(url_for("index"))


@app.route("/usun", methods=["POST"])
@auth.wymaga_logowania()
def usun():
    sprawdz_csrf()
    nazwa = request.form.get("nazwa", "")
    sciezka = bezpieczna_sciezka(nazwa)
    if sciezka is None:
        flash(t("brak_pliku"), "error")
    else:
        sciezka.unlink(missing_ok=True)
        flash(t("usunieto", plik=nazwa), "success")
    return redirect(url_for("index"))


@app.route("/przesun", methods=["POST"])
@auth.wymaga_logowania()
def przesun():
    sprawdz_csrf()
    ust = czytaj_ustawienia()
    kolejnosc = pliki_w_kolejnosci(ust["kolejnosc"])
    nazwa = request.form.get("nazwa", "")
    if nazwa in kolejnosc:
        i = kolejnosc.index(nazwa)
        j = i - 1 if request.form.get("kierunek") == "gora" else i + 1
        if 0 <= j < len(kolejnosc):
            kolejnosc[i], kolejnosc[j] = kolejnosc[j], kolejnosc[i]
            ust["kolejnosc"] = kolejnosc
            zapisz_ustawienia(ust)
    return redirect(url_for("index") + "#pliki")


@app.route("/odswiez", methods=["POST"])
@auth.wymaga_logowania()
def odswiez():
    sprawdz_csrf()
    try:
        ODSWIEZ.touch()
        flash(t("odswiezono"), "success")
    except OSError:
        flash(t("brak_odtwarzacza"), "error")
    return redirect(url_for("index"))


# --- wlasna strona WWW (ZIP) -----------------------------------------------------

def info_strony():
    if not (STRONA / "index.html").is_file():
        return None
    pliki = [p for p in STRONA.rglob("*") if p.is_file()]
    return {"pliki": len(pliki), "rozmiar": ludzki_rozmiar(sum(p.stat().st_size for p in pliki))}


def rozpakuj_strone(plik_zip, cel):
    """Rozpakowuje ZIP do katalogu cel; zwraca klucz bledu albo None.

    DLACZEGO tak ostroznie: ZIP moze zawierac sciezki typu ../../etc albo
    dowiazania (wyjscie poza katalog strony) i "bomby" (male archiwum, ogromna
    zawartosc), wiec sprawdzamy kazda pozycje przed zapisem.
    """
    try:
        archiwum = zipfile.ZipFile(plik_zip)
    except zipfile.BadZipFile:
        return "zly_zip"
    with archiwum:
        pozycje = [i for i in archiwum.infolist() if not i.is_dir()]
        if not pozycje or len(pozycje) > MAX_STRONA_PLIKOW:
            return "zly_zip"
        if sum(i.file_size for i in pozycje) > MAX_STRONA_ROZMIAR:
            return "zip_za_duzy"
        # CO: jesli wszystko lezy w jednym katalogu (typowy ZIP "mojastrona/..."),
        # jego zawartosc trafia od razu do /strona/.
        nazwy = [i.filename for i in pozycje]
        pierwsze = {n.split("/", 1)[0] for n in nazwy}
        przedrostek = ""
        if len(pierwsze) == 1 and all("/" in n for n in nazwy):
            przedrostek = next(iter(pierwsze)) + "/"
        if (przedrostek + "index.html") not in nazwy:
            return "brak_index"
        baza = cel.resolve()
        for i in pozycje:
            wzgledna = i.filename[len(przedrostek):]
            sciezka = (cel / wzgledna).resolve()
            dowiazanie = (i.external_attr >> 16) & 0o170000 == 0o120000
            if dowiazanie or not str(sciezka).startswith(str(baza) + os.sep):
                return "zly_zip"
            sciezka.parent.mkdir(parents=True, exist_ok=True)
            with archiwum.open(i) as zrodlo, open(sciezka, "wb") as wyjscie:
                shutil.copyfileobj(zrodlo, wyjscie)
    return None


@app.route("/strona-zip", methods=["POST"])
@auth.wymaga_logowania()
def strona_zip():
    sprawdz_csrf()
    plik = request.files.get("zip")
    if not plik or not plik.filename.lower().endswith(".zip"):
        flash(t("zly_zip"), "error")
        return redirect(url_for("index") + "#strona")
    tmp_zip = WGRYWANE / f"{uuid.uuid4().hex}.zip"
    tmp_dir = WGRYWANE / f"strona-{uuid.uuid4().hex}"
    try:
        plik.save(tmp_zip)
        tmp_dir.mkdir()
        blad = rozpakuj_strone(tmp_zip, tmp_dir)
        if blad:
            flash(t(blad), "error")
            return redirect(url_for("index") + "#strona")
        # CO: podmiana calej strony naraz (stara usuwana dopiero po podmianie).
        stara = WGRYWANE / f"stara-{uuid.uuid4().hex}"
        if STRONA.exists():
            os.replace(STRONA, stara)
        os.replace(tmp_dir, STRONA)
        shutil.rmtree(stara, ignore_errors=True)
        flash(t("strona_wgrana"), "success")
    finally:
        tmp_zip.unlink(missing_ok=True)
        shutil.rmtree(tmp_dir, ignore_errors=True)
    return redirect(url_for("index") + "#strona")


@app.route("/strona-pokaz", methods=["POST"])
@auth.wymaga_logowania()
def strona_pokaz():
    sprawdz_csrf()
    if not info_strony():
        flash(t("brak_strony"), "error")
    else:
        ust = czytaj_ustawienia()
        ust.update(tryb="www", url=STRONA_URL)
        zapisz_ustawienia(ust)
        # DLACZEGO odswiezenie: przy tym samym adresie przegladarka nie wczytalaby
        # nowo wgranej wersji strony.
        try:
            ODSWIEZ.touch()
        except OSError:
            pass
        flash(t("zapisano"), "success")
    return redirect(url_for("index"))


@app.route("/strona/")
@app.route("/strona/<path:sciezka>")
def strona(sciezka="index.html"):
    # DLACZEGO bez logowania: strone otwiera przegladarka kiosku na samym
    # urzadzeniu, ktora nie ma sesji panelu. Sa tu tylko pliki wgrane jako strona.
    if not STRONA.is_dir():
        abort(404)
    return send_from_directory(STRONA, sciezka)


@app.route("/media/<nazwa>")
@auth.wymaga_logowania()
def media(nazwa):
    sciezka = bezpieczna_sciezka(nazwa)
    if sciezka is None or rodzaj(nazwa) == "other":
        abort(404)
    # DLACZEGO conditional: obsluga Range, wiec podglad wideo da sie przewijac.
    return send_from_directory(MEDIA, sciezka.name, conditional=True)


if __name__ == "__main__":
    # Tylko do testow; na plytce panel uruchamia waitress (usluga systemd).
    app.run(host="127.0.0.1", port=8000, debug=False)
