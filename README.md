**English** | [Polski](README.pl.md)

<img src="panel/static/marka/ekranis-logo.svg" alt="Ekranis" height="48"> **Solo**

# Ekranis Solo

A simple kiosk for **one screen**: the device boots straight into full screen and shows either a playlist of videos and pictures or a web page. Everything is set up in a small web panel on the device itself, at `http://<device-name>.local`.

Ekranis Solo is the single-screen little brother of **Ekranis**, a system that manages many screens from one server (playlists, weekly schedule, screen groups, live status, e-mail alerts). It grew out of Ekranis' first player (`prezentacja.py` + the Flask panel).

> **Ekranis Solo is open source** (AGPL-3.0): [github.com/cyryllo/Ekranis-solo](https://github.com/cyryllo/Ekranis-solo). The code of the full Ekranis is going through its final tests and will soon be published on the author's GitHub too.

<table>
<tr>
<td width="50%"><img src="docs/zrzuty/panel-en.png" alt="Ekranis Solo panel"><br><sub>The panel: screen status, what to show, files in playlist order</sub></td>
<td width="50%"><img src="docs/zrzuty/logowanie-en.png" alt="Login"><br><sub>Login, with the default data shown until you change them</sub></td>
</tr>
</table>

## What it does

- **Playlist**: videos (MP4, MKV, MOV, WEBM) and pictures (JPG, PNG, GIF, WEBP) in a loop, order set in the panel, picture time, rotation (0/90/180/270), sound on or off
- **Web page**: a full-screen browser with one address: any page in your network, or **your own page uploaded as a ZIP** in the panel (works without the internet)
- **touchscreen**: on a screen with touch (like the LeMaker panels) web pages react to taps like on a phone, so you can build your own interface in HTML (buttons, menus, an information kiosk); in the playlist mode touch does nothing; an example touch interface is included, see **[Your own web page and touch interface](docs/strony-www.md)**
- **Web panel**: log in, upload, preview, reorder and delete files, choose what to show, restart the screen, change the password
- no desktop: mpv and the browser draw directly on the screen (DRM/KMS), the device needs no X
- when there is nothing to show, the screen shows the panel address and the IP address
- a demo page with light animations at `http://<device-name>.local/static/demo/index.html` (a good first web page and a smoothness test)

Panel languages: English and Polish, chosen from the browser language (links EN · PL at the top). More languages: add a dictionary to `panel/teksty.py`.

## Install from the package (any Debian / Armbian board)

The package is `all` (Python only), so the same `.deb` works on armhf, arm64 and amd64.

The ready package is in [`dist/`](dist/):

```bash
wget https://github.com/cyryllo/Ekranis-solo/raw/main/dist/ekranis-solo_0.1.3_all.deb

# Debian 13 / Armbian with Debian: web pages with cog (WPE WebKit)
sudo apt install ./ekranis-solo_0.1.3_all.deb cog

# Ubuntu 26.04 on armhf has no cog: web pages with Chromium in cage
sudo apt install ./ekranis-solo_0.1.3_all.deb cage chromium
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

**When something fails:** the player service restarts by itself (`Restart=always`), the player restarts mpv or the browser when they stop, and when a web page crashes over and over (4 times in a minute), the screen shows the panel address instead of a frozen picture and tries again a minute later; the panel shows the problem. Log: `journalctl -t ekranis-solo` (player, mpv, browser) and `journalctl -t ekranis-solo-panel`.

Settings in `/etc/ekranis-solo/odtwarzacz.json` (restart the player after a change: `sudo systemctl restart ekranis-solo-odtwarzacz`):

| Key | Default | Example |
|---|---|---|
| `mpv_opcje` | `--vo=gpu --gpu-context=drm --hwdec=auto-safe` | `--drm-connector=HDMI-A-1` for a fixed output |
| `www_polecenie` | `cog --platform=drm --platform-params=renderer=gles {url}` | the browser command, `{url}` is replaced with the address |

`renderer=gles` matters: with cog's default renderer the A20 kept showing the console instead of the page.

## Tested

Banana Pi Pro (Allwinner A20, 2 cores, 1 GB RAM, LeMaker 7" LCD 1024x600), Armbian 26.11.3 minimal (Debian 13), CPU load of the whole system:

| What | Result |
|---|---|
| pictures | 1 to 2% CPU |
| video 1024x576, 30 fps (H.264) | smooth, 0 dropped frames, about 66% CPU |
| video 1280x720, 30 fps | about 6% dropped frames, 97 to 99% CPU |
| web page, demo page, cog 0.18 (WPE WebKit 2.48) | 55 to 61 frames per second, about 18% CPU, about 200 MB RAM in use |
| touch on a web page (LeMaker 7" panel) | taps work as clicks |
| own page uploaded as a ZIP, example touch interface | works: tiles, detail screens, back button, language switch |
| package install and update | works, files and settings kept |

What uses the graphics chip (Mali-400, Mesa `lima`): mpv draws, scales and rotates the picture on it; cog draws web pages with OpenGL ES 2.0. Video **decoding** is done by the CPU: the A20 has a hardware decoder (Cedrus), but mpv and ffmpeg in Debian do not support it (`v4l2-request`). So prepare videos at the resolution of the screen. On boards with older graphics (OpenGL ES 2.0, like the Mali-400) use cog. Animations on your own pages: keep to `transform` and `opacity`, the graphics chip does those.

## License

AGPL-3.0-only, like Ekranis (`LICENSE`). mpv, cog/WPE WebKit, cage and Chromium run as separate programs. The panel footer links to the source code (set `EKRANIS_SOLO_ZRODLO` in the panel service to your own address if you change the code).
