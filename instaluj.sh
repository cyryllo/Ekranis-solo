#!/bin/bash
# Ekranis Solo: instalacja na Debianie / Armbianie / Ubuntu (dziala tez w chroot
# przy budowaniu obrazu).
#
# CO: pakiety (mpv, Flask, waitress, przegladarka), uzytkownik ekranis, pliki w
#     /opt/ekranis-solo, ustawienia w /etc/ekranis-solo, dane w /var/lib/ekranis-solo,
#     uslugi systemd (odtwarzacz na tty1 i panel WWW na porcie 80).
#
# Uzycie (jako root, z katalogu repozytorium):
#   ./instaluj.sh                 # przegladarka: cog, a gdy go nie ma, cage + Chromium
#   ./instaluj.sh --www cog       # tylko cog (WPE WebKit)
#   ./instaluj.sh --www chromium  # cage + Chromium (wiecej pamieci)
#   ./instaluj.sh --www brak      # bez trybu strony WWW
#   ./instaluj.sh --start         # od razu uruchom uslugi (nie w chroot)

set -euo pipefail

ZRODLO=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
CEL=/opt/ekranis-solo
KONF=/etc/ekranis-solo
DANE=/var/lib/ekranis-solo
WWW=auto
START=no

blad() {
	echo "BLAD: $*" >&2
	exit 1
}

while [[ $# -gt 0 ]]; do
	case "$1" in
		--www) WWW="${2:-}"; shift 2 ;;
		--start) START=yes; shift ;;
		-h | --pomoc) sed -n '2,14p' "$0"; exit 0 ;;
		*) blad "nieznana opcja: $1" ;;
	esac
done
[[ ${EUID} -eq 0 ]] || blad "uruchom jako root (sudo)"
case "${WWW}" in auto | cog | chromium | brak) ;; *) blad "--www: auto, cog, chromium albo brak" ;; esac

export DEBIAN_FRONTEND=noninteractive
apt-get update -qq

jest_pakiet() {
	apt-cache show "$1" > /dev/null 2>&1
}

# CO: wybor przegladarki dla trybu strony WWW.
# DLACZEGO cog najpierw: WPE WebKit jest robiony do kioskow na slabszym sprzecie
# i rysuje prosto przez DRM. Chromium potrzebuje kompozytora (cage) i wiecej
# pamieci; Ubuntu 26.04 nie ma WPE dla armhf, wtedy zostaje Chromium.
if [[ "${WWW}" == "auto" ]]; then
	if jest_pakiet cog; then
		WWW=cog
	elif jest_pakiet chromium || command -v chromium > /dev/null; then
		WWW=chromium
	else
		WWW=brak
		echo "UWAGA: brak cog i Chromium w repozytoriach, tryb strony WWW bedzie niedostepny" >&2
	fi
fi
# DLACZEGO libgles2, libegl1, libgl1-mesa-dri: OpenGL ES i sterowniki karty graficznej
# dla przegladarki (WPE WebKit bez libGLESv2.so.2 przerywa start: "Could not create
# WPE EGL display") i dla mpv; Armbian minimal ich nie ma, a cog ich nie wymaga wprost.
PAKIETY=(mpv python3 python3-flask python3-waitress libgles2 libegl1 libgl1-mesa-dri avahi-daemon libnss-mdns)
case "${WWW}" in
	cog)
		PAKIETY+=(cog)
		POLECENIE='["cog", "--platform=drm", "--platform-params=renderer=gles", "{url}"]'
		;;
	chromium)
		PAKIETY+=(cage)
		command -v chromium > /dev/null || PAKIETY+=(chromium)
		POLECENIE='["cage", "--", "chromium", "--kiosk", "--noerrdialogs", "--disable-infobars", "--no-first-run", "--disable-session-crashed-bubble", "--ozone-platform=wayland", "--user-data-dir=/var/lib/ekranis-solo/chromium", "{url}"]'
		;;
	brak) POLECENIE='["true"]' ;;
esac
# DLACZEGO --no-install-recommends: tak instaluje Armbian; wszystko potrzebne
# jest na liscie wyzej.
apt-get install -y -q --no-install-recommends "${PAKIETY[@]}"

# CO: uzytkownik systemowy bez hasla i bez powloki; dostep do ekranu, dzwieku i wejsc.
if ! id ekranis > /dev/null 2>&1; then
	useradd --system --home-dir "${DANE}" --shell /usr/sbin/nologin --user-group ekranis
fi
for grupa in video render audio input tty; do
	getent group "${grupa}" > /dev/null && usermod -aG "${grupa}" ekranis
done

# CO: program. DLACZEGO kopia calego katalogu panel/: aktualizacja nadpisuje
# stare pliki, a usuniete z repozytorium nie zostaja.
install -d "${CEL}"
install -m 0755 "${ZRODLO}/odtwarzacz.py" "${CEL}/odtwarzacz.py"
rm -rf "${CEL:?}/panel"
cp -r "${ZRODLO}/panel" "${CEL}/panel"
find "${CEL}/panel" -name __pycache__ -prune -exec rm -rf {} +
install -m 0644 "${ZRODLO}/WERSJA" "${CEL}/WERSJA"

# CO: ustawienia plytki (opcje mpv, polecenie przegladarki). Istniejacy plik
# zostaje, zeby aktualizacja nie kasowala recznych zmian.
install -d "${KONF}"
if [[ ! -f "${KONF}/odtwarzacz.json" ]]; then
	cat > "${KONF}/odtwarzacz.json" <<- EOF
		{
		 "mpv_opcje": ["--vo=gpu", "--gpu-context=drm", "--hwdec=auto-safe"],
		 "www_polecenie": ${POLECENIE}
		}
	EOF
fi

# CO: dane (pliki z panelu, ustawienia, haslo panelu) tylko dla ekranis.
install -d -o ekranis -g ekranis -m 0750 "${DANE}" "${DANE}/media" "${DANE}/.wgrywane"

install -m 0644 "${ZRODLO}/systemd/ekranis-solo.tmpfiles" /usr/lib/tmpfiles.d/ekranis-solo.conf
install -m 0644 "${ZRODLO}/systemd/ekranis-solo-odtwarzacz.service" "${ZRODLO}/systemd/ekranis-solo-panel.service" /etc/systemd/system/
systemd-tmpfiles --create /usr/lib/tmpfiles.d/ekranis-solo.conf 2> /dev/null || true
systemctl enable ekranis-solo-odtwarzacz.service ekranis-solo-panel.service avahi-daemon.service

if [[ "${START}" == "yes" ]]; then
	if systemd-detect-virt --chroot > /dev/null 2>&1; then
		echo "W chroot: uslugi wystartuja przy pierwszym uruchomieniu plytki"
	else
		systemctl daemon-reload
		systemctl restart ekranis-solo-panel.service ekranis-solo-odtwarzacz.service
	fi
fi

echo "Ekranis Solo $(cat "${CEL}/WERSJA") zainstalowany, przegladarka: ${WWW}"
echo "Panel: http://$(hostname).local (uzytkownik admin, haslo ekranis, zmiana przy pierwszym logowaniu)"
