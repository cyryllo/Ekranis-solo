"""Ekranis Solo: logowanie do panelu (na podstawie auth.py starego panelu Ekranisa).

CO: jeden uzytkownik, haslo jako skrot (werkzeug), token CSRF w sesji, blokada
    po 5 nieudanych probach w ciagu 5 minut z jednego adresu.
DLACZEGO domyslne haslo z wymuszona zmiana: obraz ma dzialac od razu po
    nagraniu karty, a nikt nie powinien zostac przy hasle znanym z instrukcji.
"""

import json
import os
import pathlib
import secrets
import time
from functools import wraps

from flask import redirect, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

DANE = pathlib.Path(os.environ.get("EKRANIS_SOLO_DANE", "/var/lib/ekranis-solo"))
SEKRETY = DANE / "panel.json"
DOMYSLNY_LOGIN = "admin"
DOMYSLNE_HASLO = "ekranis"
MAX_PROB = 5
OKNO_PROB = 300

_nieudane: dict[str, list[float]] = {}


def _zapisz(dane):
    tmp = SEKRETY.with_suffix(".tmp")
    # DLACZEGO 0600: w pliku jest skrot hasla i klucz sesji.
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(dane, f, indent=1)
    os.replace(tmp, SEKRETY)


def wczytaj_sekrety():
    if not SEKRETY.exists():
        # CO: pierwszy start: domyslny login i haslo, zmiana wymuszona.
        DANE.mkdir(parents=True, exist_ok=True)
        _zapisz({
            "username": DOMYSLNY_LOGIN,
            "password_hash": generate_password_hash(DOMYSLNE_HASLO),
            "secret_key": secrets.token_hex(32),
            "zmien_haslo": True,
        })
    return json.loads(SEKRETY.read_text(encoding="utf-8"))


def uzytkownik():
    return wczytaj_sekrety().get("username", DOMYSLNY_LOGIN)


def sprawdz_haslo(login, haslo):
    dane = wczytaj_sekrety()
    return login == dane.get("username") and check_password_hash(dane.get("password_hash", ""), haslo)


def trzeba_zmienic_haslo():
    return bool(wczytaj_sekrety().get("zmien_haslo"))


def zmien_haslo(nowe):
    dane = wczytaj_sekrety()
    dane["password_hash"] = generate_password_hash(nowe)
    dane["zmien_haslo"] = False
    _zapisz(dane)


def wymaga_logowania(pozwol_bez_zmiany_hasla=False):
    def dekorator(widok):
        @wraps(widok)
        def opakowanie(*args, **kwargs):
            if not session.get("zalogowany"):
                return redirect(url_for("login"))
            if not pozwol_bez_zmiany_hasla and trzeba_zmienic_haslo():
                return redirect(url_for("haslo"))
            return widok(*args, **kwargs)
        return opakowanie
    return dekorator


def token_csrf():
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_hex(16)
        session["csrf_token"] = token
    return token


def sprawdz_csrf(przyslany):
    return secrets.compare_digest(session.get("csrf_token", ""), przyslany or "")


def _przytnij(ip):
    granica = time.time() - OKNO_PROB
    proby = [c for c in _nieudane.get(ip, []) if c >= granica]
    if proby:
        _nieudane[ip] = proby
    else:
        _nieudane.pop(ip, None)


def zablokowany(ip):
    _przytnij(ip)
    return len(_nieudane.get(ip, [])) >= MAX_PROB


def nieudane_logowanie(ip):
    _przytnij(ip)
    _nieudane.setdefault(ip, []).append(time.time())


def udane_logowanie(ip):
    _nieudane.pop(ip, None)
