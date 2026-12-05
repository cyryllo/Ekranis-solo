#!/bin/bash
# Buduje pakiet ekranis-solo_<WERSJA>_all.deb w katalogu dist/.
# CO: pliki programu do /opt/ekranis-solo, uslugi do /usr/lib/systemd/system,
#     skrypty pakietu z pakiet/DEBIAN. Potrzebny tylko dpkg-deb.
# DLACZEGO _all: sam Python i pliki panelu, ta sama paczka na kazda plytke
#     (armhf, arm64, amd64).
set -euo pipefail
REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
WERSJA=$(cat "${REPO}/WERSJA")
# DLACZEGO z gita: opiekun pakietu to autor repozytorium (jak w pakietach banana-a20).
IMIE=${DEBFULLNAME:-$(git -C "${REPO}" config user.name 2> /dev/null || true)}
EMAIL=${DEBEMAIL:-$(git -C "${REPO}" config user.email 2> /dev/null || true)}
[[ -n "${IMIE}" && -n "${EMAIL}" ]] || { echo "BLAD: ustaw DEBFULLNAME i DEBEMAIL albo git user.name/user.email" >&2; exit 1; }
TMP=$(mktemp -d)
trap 'rm -rf "${TMP}"' EXIT
P="${TMP}/ekranis-solo"

install -d "${P}/DEBIAN" "${P}/opt/ekranis-solo" "${P}/usr/lib/systemd/system" "${P}/usr/lib/tmpfiles.d" \
	"${P}/usr/share/doc/ekranis-solo"
install -m 0755 "${REPO}/odtwarzacz.py" "${P}/opt/ekranis-solo/"
install -m 0644 "${REPO}/WERSJA" "${P}/opt/ekranis-solo/"
tar -C "${REPO}" --exclude=__pycache__ -cf - panel | tar -C "${P}/opt/ekranis-solo" -xf -
install -m 0644 "${REPO}"/systemd/ekranis-solo-{odtwarzacz,panel}.service "${P}/usr/lib/systemd/system/"
install -m 0644 "${REPO}/systemd/ekranis-solo.tmpfiles" "${P}/usr/lib/tmpfiles.d/ekranis-solo.conf"
install -m 0644 "${REPO}/LICENSE" "${P}/usr/share/doc/ekranis-solo/copyright"
install -m 0644 "${REPO}/README.md" "${P}/usr/share/doc/ekranis-solo/"
install -m 0755 "${REPO}"/pakiet/DEBIAN/{postinst,prerm,postrm} "${P}/DEBIAN/"
find "${P}/opt" -type d -exec chmod 0755 {} + && find "${P}/opt/ekranis-solo/panel" -type f -exec chmod 0644 {} +

ROZMIAR=$(du -sk --exclude=DEBIAN "${P}" | cut -f1)
cat > "${P}/DEBIAN/control" <<- CONTROL
	Package: ekranis-solo
	Version: ${WERSJA}
	Architecture: all
	Maintainer: ${IMIE} <${EMAIL}>
	Installed-Size: ${ROZMIAR}
	Depends: python3 (>= 3.11), python3-flask, python3-waitress, mpv, libgles2, libegl1, libgl1-mesa-dri, avahi-daemon, libnss-mdns, adduser, passwd
	Recommends: cog
	Suggests: cage, chromium
	Section: video
	Priority: optional
	Homepage: https://git.cyryllo.pl/cyryl/Ekranis-solo
	Description: kiosk for one screen: video and picture playlist or a web page
	 Ekranis Solo shows a playlist of videos and pictures (mpv) or a web page
	 (cog / WPE WebKit, or Chromium in cage) full screen, without a desktop.
	 It is set up in a small web panel on the device itself (port 80).
	 Many screens from one server: Ekranis.
CONTROL

mkdir -p "${REPO}/dist"
dpkg-deb --root-owner-group -Zxz --build "${P}" "${REPO}/dist/ekranis-solo_${WERSJA}_all.deb" > /dev/null
echo "${REPO}/dist/ekranis-solo_${WERSJA}_all.deb"
