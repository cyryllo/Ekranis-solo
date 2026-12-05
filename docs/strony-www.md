**English** | [Polski](strony-www.pl.md)

# Your own web page and touch interface

In the **web page** mode Ekranis Solo shows any page full screen. On a touchscreen, taps work as clicks, so you can build your own interface: an information kiosk, a menu, a control panel for a machine.

## What the browser can do

The page runs in **cog** with **WPE WebKit** (the engine of Safari), version 2.48 in Debian 13:

- HTML5, CSS (grid, flexbox, variables, transitions, animations), SVG, canvas, WebGL 1
- modern JavaScript, `fetch`, WebSocket, `localStorage`
- ready apps from React, Vue, Svelte and others, built to static files (`npm run build`)

What it does not have: an address bar, tabs, pop-up windows and an **on-screen keyboard** (if your page needs text input, draw your own keypad). Videos inside a page play, but on a slow board the playlist mode is better for videos (see below).

## Three ways to show your page

| Way | How | When |
|---|---|---|
| address in the network | in the panel choose **A web page** and enter the address | the page already runs on a server in your network or on the internet |
| ZIP in the panel | **Your own web page** → **Upload ZIP** → **Show it on the screen** | the page lives on the device and works without the internet |
| the example | address `http://127.0.0.1/static/przyklady/kiosk/index.html` | to see how a touch interface can look |

### Rules for the ZIP

- `index.html` at the top of the ZIP, or inside one folder (`mypage/index.html`); the folder is unpacked straight into `/strona/`
- links between files relative (`styl.css`, `img/logo.png`), not `/styl.css`
- at most 1 GB after unpacking and 5000 files
- a new ZIP replaces the whole previous page
- the page is public in your network at `http://<device>.local/strona/` (without login, because the kiosk browser opens it), so **do not put passwords or private data into it**

## The example as a template

`panel/static/przyklady/kiosk/` in this repository: a home screen with tiles, detail screens, a back button, a clock, two languages, return to the home screen after a minute without touch.

| File | What is in it |
|---|---|
| `dane.json` | all texts, opening hours, contact: change the content here, without touching the code |
| `styl.css` | colours and sizes (variables at the top) |
| `app.js` | logic: tiles, screens, idle timer |
| `index.html` | the frame of the page |

Copy the folder, change `dane.json` and `styl.css`, then `zip -r mykiosk.zip kiosk` and upload it in the panel.

## Writing for touch

- **A tap is a click**: use `click` for buttons; for swipes and dragging use pointer events (`pointerdown`, `pointermove`, `pointerup`). The LeMaker panels report up to 5 fingers.
- **No hover**: there is no mouse, so `:hover` never shows. Give feedback with `:active` (for example `transform: scale(.96)`).
- **Big targets**: at least about 10 mm, on the 7" panel 64 px and more. Leave space between buttons.
- **Turn off what a kiosk does not need**:
  ```css
  body {
    cursor: none;
    user-select: none;                    /* no text selection */
    touch-action: manipulation;           /* no double-tap zoom, no tap delay */
    -webkit-tap-highlight-color: transparent;
  }
  ```
  ```html
  <meta name="viewport" content="width=device-width, initial-scale=1, user-scalable=no">
  ```
  ```js
  document.addEventListener("contextmenu", e => e.preventDefault()); // long press menu
  ```
- **Go back home by itself**: after a minute or two without touch return to the home screen, so the next person starts from the beginning (see `aktywnosc()` in the example's `app.js`).
- **Design for the screen size**: 1024x600 (7") or 800x480 (5"). Units `vmin` / `vw` scale with the screen.

## Speed on slow boards (Allwinner A20)

On the Banana Pi Pro the demo page runs at 55 to 61 frames per second with about 18% CPU, because the browser hands animations to the graphics chip. To keep it that way:

- animate only `transform` and `opacity`
- no animated `blur`, `box-shadow`, `filter` or gradients, they are drawn by the CPU for every frame
- pictures at the screen size, not 4000 px photos scaled down
- videos: rather the playlist mode (mpv) than `<video>` in a page; on the A20 videos are decoded by the CPU in both cases, prepare them at the screen resolution
- no web fonts and scripts from the internet, if the kiosk should work without a connection

## Talking to your own program on the device

A page can control hardware (GPIO, relays, sensors) through your own small service on the device. Example in Python, on port 8080:

```python
# /usr/local/bin/moj-serwis.py
from http.server import BaseHTTPRequestHandler, HTTPServer
import json

class Obsluga(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/temperatura":
            odpowiedz = {"temperatura": 21.5}   # here read your sensor
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            # the page comes from port 80, the service is on 8080: different origin
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(json.dumps(odpowiedz).encode())
        else:
            self.send_error(404)

HTTPServer(("127.0.0.1", 8080), Obsluga).serve_forever()
```

```js
// in your page
fetch("http://127.0.0.1:8080/temperatura")
  .then(r => r.json())
  .then(d => { document.getElementById("t").textContent = d.temperatura + " °C"; });
```

`127.0.0.1` means the service is reachable only from the device itself. Start it with a systemd service, so it runs after every boot. For the Banana Pro there are ready GPIO libraries and packages in [banana-a20/gpio](https://github.com/cyryllo/banana-a20/tree/master/gpio).

## Testing and debugging

- Work on a computer: open the page in a browser and set the size of the screen in the developer tools (device mode, 1024x600).
- Messages from `console.log` on the device: add `"--enable-write-console-messages-to-stdout=true"` to `www_polecenie` in `/etc/ekranis-solo/odtwarzacz.json`, restart `sudo systemctl restart ekranis-solo-odtwarzacz` and read `journalctl -t ekranis-solo -f`.
- When the page crashes over and over, Ekranis Solo shows the panel address on the screen and tries again a minute later; the panel shows the problem.
