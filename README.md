**English** | [Polski](README.pl.md)

<img src="panel/static/marka/ekranis-logo.svg" alt="Ekranis" height="48"> **Solo**

# Ekranis Solo

A simple kiosk for **one screen**: the device boots straight into full screen and shows either a playlist of videos and pictures or a web page. Everything is set up in a small web panel on the device itself, at `http://<device-name>.local`.

Ekranis Solo is the single-screen little brother of **Ekranis**, a system that manages many screens from one server (playlists, weekly schedule, screen groups, live status, e-mail alerts). It grew out of Ekranis' first player (`prezentacja.py` + the Flask panel).

> **Source code:** the code of both Ekranis and Ekranis Solo is going through its final tests and will soon be published on the author's GitHub.

<table>
<tr>
<td width="50%"><img src="docs/zrzuty/panel-en.png" alt="Ekranis Solo panel"><br><sub>The panel: screen status, what to show, files in playlist order</sub></td>
<td width="50%"><img src="docs/zrzuty/logowanie-en.png" alt="Login"><br><sub>Login, with the default data shown until you change them</sub></td>
</tr>
</table>

## What it does

- **Playlist**: videos (MP4, MKV, MOV, WEBM) and pictures (JPG, PNG, GIF, WEBP) in a loop, order set in the panel, picture time, rotation (0/90/180/270), sound on or off
- **Web page**: a full-screen browser with one address
- **Web panel**: log in, upload, preview, reorder and delete files, choose what to show, restart the screen, change the password
- no desktop: mpv and the browser draw directly on the screen (DRM/KMS), the device needs no X
- when there is nothing to show, the screen shows the panel address and the IP address
- a demo page with light animations at `http://<device-name>.local/static/demo/index.html` (a good first web page and a smoothness test)

Panel languages: English and Polish, chosen from the browser language (links EN · PL at the top). More languages: add a dictionary to `panel/teksty.py`.

## Install from the package (any Debian / Armbian board)

The package is `all` (Python only), so the same `.deb` works on armhf, arm64 and amd64.

```bash
# Debian 13 / Armbian with Debian: web pages with cog (WPE WebKit)
sudo apt install ./ekranis-solo_0.1.1_all.deb cog

# Ubuntu 26.04 on armhf has no cog: web pages with Chromium in cage
sudo apt install ./ekranis-solo_0.1.1_all.deb cage chromium
```

The browser is chosen at the first installation (cog first, then cage + Chromium) and written to `/etc/ekranis-solo/odtwarzacz.json`. The services start right away; a desktop (display manager) that was running on the screen is stopped, because the kiosk takes over the screen.

| Command | What it does |
|---|---|
| `sudo apt install ./ekranis-solo_<new>_all.deb` | update, files and settings stay |
| `sudo apt remove ekranis-solo` | remove the program, files from the panel stay in `/var/lib/ekranis-solo` |
| `sudo apt purge ekranis-solo` | remove everything, including files, settings and the `ekranis` user |

Build the package: `pakiet/zbuduj-deb.sh` (needs only `dpkg-deb`), the result is in `dist/`.

Without a package, from this folder: `sudo ./instaluj.sh --start` (`--www cog`, `--www chromium` or `--www brak`).

**First login to the panel:** user `admin`, password `ekranis`. The panel asks for a new password right away.

## Ready image for the Banana Pro

**Ekranis Solo for A20**: an image for the LeMaker Banana Pro / Banana Pi Pro (Allwinner A20) with a LeMaker LCD panel, built on the official Armbian minimal (Debian 13): [banana-a20/ekranis-solo-a20](https://github.com/cyryllo/banana-a20/tree/master/ekranis-solo-a20).

## How it works

| Part | Where |
|---|---|
| `odtwarzacz.py` (player, Python standard library only) | `/opt/ekranis-solo`, service `ekranis-solo-odtwarzacz` on tty1 |
| `panel/` (Flask + waitress) | `/opt/ekranis-solo/panel`, service `ekranis-solo-panel`, port 80 |
| files and settings from the panel, panel password | `/var/lib/ekranis-solo` |
| device settings: mpv options, browser command | `/etc/ekranis-solo/odtwarzacz.json` |

Both services run as the system user `ekranis`. The player service opens its own login session on tty1 (`PAMName=login`), so mpv, cog and cage can use the screen without root. The panel writes `ustawienia.json`; the player reads it every 2 seconds and changes the picture through mpv's IPC socket, without a restart. The browser gets an empty cursor theme, so no mouse arrow sits in the middle of the screen.

Settings in `/etc/ekranis-solo/odtwarzacz.json` (restart the player after a change: `sudo systemctl restart ekranis-solo-odtwarzacz`):

| Key | Default | Example |
|---|---|---|
| `mpv_opcje` | `--vo=gpu --gpu-context=drm --hwdec=auto-safe` | `--drm-connector=HDMI-A-1` for a fixed output |
| `www_polecenie` | `cog --platform=drm {url}` | the browser command, `{url}` is replaced with the address |

## Tested

Banana Pi Pro (Allwinner A20, 1 GB RAM, LeMaker 7" LCD 1024x600):

| What | Result |
|---|---|
| pictures | about 1% CPU |
| video 1024x576, 30 fps (H.264) | smooth, 0 dropped frames, about 120% CPU (2 cores) |
| video 1280x720, 30 fps | 1 to 10% dropped frames, about 185% CPU (software decoding) |
| web page, cage + Chromium 149 (Ubuntu) | works, about 250 MB RAM in use, but drawn by the CPU |
| package install, update over the script install | works, files and settings kept |

On slow boards prepare videos at the resolution of the screen. Chromium needs OpenGL ES 3.0; the Mali-400 of the A20 has only ES 2.0, so Chromium draws everything with the CPU there. cog (WPE WebKit) works with ES 2.0. Animations on your own pages: keep to `transform` and `opacity`, they are cheap for the browser.

## License

AGPL-3.0-only, like Ekranis (`LICENSE`). mpv, cog/WPE WebKit, cage and Chromium run as separate programs. The panel footer links to the source code (set `EKRANIS_SOLO_ZRODLO` in the panel service to your own address if you change the code).
