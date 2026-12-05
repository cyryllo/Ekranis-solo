**English** | [Polski](README.pl.md)

# Ekranis Solo

A simple kiosk for **one screen**: the device boots straight into full screen and shows either a playlist of videos and pictures or a web page. Everything is set up in a small web panel on the device itself, at `http://<device-name>.local`.

Ekranis Solo is the single-screen little brother of [Ekranis](https://github.com/cyryllo), a system that manages many screens from one server. It grew out of Ekranis' first player (`prezentacja.py` + the Flask panel).

## What it does

- **Playlist**: videos (MP4, MKV, MOV, WEBM) and pictures (JPG, PNG, GIF, WEBP) in a loop, order set in the panel, picture time, rotation (0/90/180/270), sound on or off
- **Web page**: a full-screen browser with one address
- **Web panel**: log in, upload, preview, reorder and delete files, choose what to show, restart the screen, change the password; English and Polish
- no desktop: mpv and the browser draw directly on the screen (DRM/KMS), the board needs no X
- when there is nothing to show, the screen shows the panel address and the IP address

## Install

On Debian, Armbian or Ubuntu, as root, from this folder:

```bash
sudo ./instaluj.sh --start
```

| Option | Meaning |
|---|---|
| `--www cog` | web pages with `cog` (WPE WebKit), light, draws directly on the screen; in Debian 13 |
| `--www chromium` | web pages with Chromium inside the `cage` kiosk compositor (more memory) |
| `--www brak` | no web page mode |
| `--start` | start the services right away |

Without `--www` the script takes `cog` and, if it is not in the repositories (for example Ubuntu 26.04 on armhf), `cage` + Chromium. The installation also works in a chroot while building an image.

First login to the panel: user `admin`, password `ekranis`; the panel asks for a new password right away.

## How it works

| Part | Where |
|---|---|
| `odtwarzacz.py` (player, Python standard library only) | `/opt/ekranis-solo`, service `ekranis-solo-odtwarzacz` on tty1 |
| `panel/` (Flask + waitress) | `/opt/ekranis-solo/panel`, service `ekranis-solo-panel`, port 80 |
| files and settings from the panel | `/var/lib/ekranis-solo` |
| board settings (mpv options, browser command) | `/etc/ekranis-solo/odtwarzacz.json` |

Both services run as the system user `ekranis`. The player service opens its own login session on tty1 (`PAMName=login`), so mpv, cog and cage can use the screen without root. The panel writes `ustawienia.json`, the player reads it every 2 seconds and changes the picture through mpv's IPC socket, without a restart.

## Tested

Banana Pi Pro (Allwinner A20, 1 GB RAM, LeMaker 7" LCD 1024x600), Armbian 26.11.3:

| What | Result |
|---|---|
| pictures | about 1% CPU |
| video 1024x576, 30 fps (H.264) | smooth, 0 dropped frames, about 120% CPU (2 cores) |
| video 1280x720, 30 fps | 1 to 10% dropped frames, about 185% CPU (software decoding) |
| web page (cage + Chromium 149) | works, about 250 MB RAM in use |

On slow boards prepare videos at the resolution of the screen.

## License

AGPL-3.0-only, like Ekranis (`LICENSE`). mpv, cog/WPE WebKit, cage and Chromium run as separate programs.
