#!/usr/bin/env python3
"""
Siri-Style Bilingual Voice Assistant (English + Urdu) — "Hey Laptop"
Features:
  - Low-CPU always-on wake-word listener using PipeWire/PulseAudio (`parecord`) + numpy energy VAD
  - Responds automatically when you say "Hey Laptop" / "Laptop" / "Hey Kali" / "Assalam o Alaikum"
    (or via manual trigger / Win+C / Taskbar Voice Orb)
  - Supports BOTH English and Urdu (Roman Urdu & Urdu script) commands & natural replies
  - Animated Dark Green Siri-style glowing waveform Orb UI
"""
import datetime
import io
import json
import math
import os
import re
import shlex
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import wave

import cairo
import gi
import numpy as np
import requests

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk

from win11_theme import get_theme, theme_css

SAMPLE_RATE = 16000
CHUNK_FRAMES = 800  # 50ms chunks
BYTES_PER_CHUNK = CHUNK_FRAMES * 2  # s16le mono
RUNTIME_DIR = os.environ.get("XDG_RUNTIME_DIR", f"/tmp/win11-{os.getuid()}")
os.makedirs(RUNTIME_DIR, exist_ok=True)
VOICE_SOCK = os.path.join(RUNTIME_DIR, "win11_voice.sock")
SHELL_SOCK = os.path.join(RUNTIME_DIR, "win11_shell.sock")
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHELL_PY = os.path.join(REPO_ROOT, "shell", "win11_shell.py")

WAKE_PATTERNS = [
    "hey laptop", "hi laptop", "hello laptop", "ok laptop", "okay laptop", "laptop",
    "hey kali", "hey siri", "suno laptop", "assalam", "salam",
    "اے لیپ ٹاپ", "ہیلو لیپ ٹاپ", "لیپ ٹاپ", "ہیلو", "السلام",
]

ORB_CSS = b"""
* {
    font-family: "Inter", "Segoe UI", sans-serif;
    outline: none;
}
window.voice-orb-win {
    background-color: transparent;
}
.voice-card {
    background-color: rgba(12, 22, 17, 0.96);
    border: 1px solid rgba(52, 211, 153, 0.42);
    border-radius: 20px;
    color: #ECFDF5;
}
.voice-entry {
    background-color: rgba(22, 36, 29, 0.96);
    border: 1px solid rgba(52, 211, 153, 0.30);
    border-bottom: 2px solid #10B981;
    border-radius: 14px;
    padding: 6px 14px;
    color: #ECFDF5;
    font-size: 10.5pt;
}
.voice-btn {
    background-color: #059669;
    border: 1px solid #34D399;
    border-radius: 12px;
    padding: 6px 14px;
    color: #FFFFFF;
    font-weight: 700;
}
.voice-btn:hover {
    background-color: #10B981;
}
.voice-muted {
    color: #9EB3A8;
    font-size: 9.5pt;
}
"""


def spawn(cmd):
    try:
        subprocess.Popen(
            cmd,
            shell=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except Exception:
        pass


def trigger_shell(mode):
    if os.path.exists(SHELL_SOCK):
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.settimeout(0.4)
                s.connect(SHELL_SOCK)
                s.sendall(mode.encode("utf-8"))
            return
        except Exception:
            pass
    spawn(f"python3 '{SHELL_PY}' {mode}")


def run_cmd(cmd, timeout=2.5):
    try:
        return subprocess.run(
            cmd, shell=True, capture_output=True, text=True, timeout=timeout
        ).stdout.strip()
    except Exception:
        return ""


def speak_async(text, lang="en"):
    """Natural Google TTS via ffplay with instant offline spd-say fallback."""
    def _w():
        try:
            tl = "ur" if lang == "ur" else "en"
            url = (
                "https://translate.googleapis.com/translate_tts"
                f"?ie=UTF-8&client=tw-ob&tl={tl}&q={urllib.parse.quote(text[:220])}"
            )
            r = requests.get(url, timeout=3.5, headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code == 200 and len(r.content) > 400:
                with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tf:
                    tf.write(r.content)
                    mp3 = tf.name
                subprocess.run(
                    ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", mp3],
                    timeout=12,
                )
                os.remove(mp3)
                return
        except Exception:
            pass
        subprocess.run(["spd-say", "-r", "8", text], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    threading.Thread(target=_w, daemon=True).start()


def pcm_to_flac_bytes(pcm_bytes):
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as wf:
        wav_path = wf.name
    flac_path = wav_path.replace(".wav", ".flac")
    try:
        with wave.open(wav_path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SAMPLE_RATE)
            w.writeframes(pcm_bytes)
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "quiet", "-i", wav_path, flac_path],
            timeout=4,
            check=True,
        )
        with open(flac_path, "rb") as f:
            return f.read()
    finally:
        for p in (wav_path, flac_path):
            if os.path.exists(p):
                os.remove(p)


def recognize_speech_bilingual(pcm_bytes):
    """Recognize speech trying English + Urdu (Pakistan) cleanly."""
    try:
        flac = pcm_to_flac_bytes(pcm_bytes)
    except Exception:
        return "", "en"

    results = {}

    def _call(lang_code):
        try:
            url = f"https://www.google.com/speech-api/v2/recognize?output=json&lang={lang_code}&key="
            r = requests.post(
                url,
                data=flac,
                headers={"Content-Type": "audio/x-flac; rate=16000"},
                timeout=4.5,
            )
            for line in r.text.splitlines():
                if not line.strip():
                    continue
                obj = json.loads(line)
                alts = obj.get("result", [])
                if alts and alts[0].get("alternative"):
                    alt = alts[0]["alternative"][0]
                    results[lang_code] = (
                        alt.get("transcript", "").strip(),
                        float(alt.get("confidence", 0.75)),
                    )
                    return
        except Exception:
            pass

    t_en = threading.Thread(target=_call, args=("en-US",))
    t_ur = threading.Thread(target=_call, args=("ur-PK",))
    t_en.start()
    t_ur.start()
    t_en.join(timeout=4.8)
    t_ur.join(timeout=4.8)

    en_txt, en_conf = results.get("en-US", ("", 0.0))
    ur_txt, ur_conf = results.get("ur-PK", ("", 0.0))

    # Prefer wake-word match if found in English, or higher confidence Urdu/English
    if any(w in en_txt.lower() for w in WAKE_PATTERNS):
        return en_txt, "en"
    if ur_txt and ur_conf >= en_conf and any("\u0600" <= c <= "\u06FF" for c in ur_txt):
        # If English also returned Roman words cleanly while Urdu didn't match well
        if en_txt and en_conf > 0.82:
            return en_txt, "en"
        return ur_txt, "ur"
    if en_txt:
        return en_txt, "en"
    if ur_txt:
        return ur_txt, "ur"
    return "", "en"


def strip_wake_word(text):
    low = text.lower().strip()
    for wp in sorted(WAKE_PATTERNS, key=len, reverse=True):
        if low.startswith(wp):
            rest = text[len(wp):].strip(" ,.!?")
            return rest
    return text.strip()


def execute_bilingual_command(raw_text, lang="en"):
    """Execute English, Roman Urdu, or Urdu script voice commands and return (reply_text, reply_lang)."""
    t = raw_text.strip()
    tl = t.lower()
    is_ur = lang == "ur" or any("\u0600" <= c <= "\u06FF" for c in t) or any(
        w in tl for w in ("kholo", "band", "karo", "chalu", "batao", "chalao", "awaz", "roshni", "waqt")
    )

    # 1. Greetings / Identity
    if any(w in tl for w in ("assalam", "salam", "السلام")):
        return ("Wa Alaikum Assalam! Main sun rahi hoon, bataiye kya karoon?", "ur")
    if tl in ("hello", "hi", "hey", "how are you"):
        return ("Hello! I am listening. How can I help you?", "en")
    if "who are you" in tl or "tum kaun" in tl or "kon ho" in tl:
        return ("I am your Windows 11 voice assistant for Kali Linux, supporting English and Urdu.", "en")

    # 2. Time & Date
    if any(w in tl for w in ("time", "waqt", "baje", "وقت", "ٹائم")):
        now = datetime.datetime.now().strftime("%I:%M %p").lstrip("0")
        if is_ur:
            return (f"Abhi waqt {now} hai.", "ur")
        return (f"The current time is {now}.", "en")
    if any(w in tl for w in ("date", "tareekh", "today", "تاریخ")):
        d = datetime.datetime.now().strftime("%A, %B %d, %Y")
        return (f"Today is {d}.", "en")

    # 3. Battery & System Stats
    if "battery" in tl or "بیٹری" in tl:
        out = run_cmd("cat /sys/class/power_supply/BAT*/capacity 2>/dev/null | head -n1") or "100"
        return (f"Battery {out} percent hai." if is_ur else f"Your battery is at {out} percent.", "ur" if is_ur else "en")

    # 4. YouTube / Play Music / Search Web
    if "youtube" in tl or "یوٹیوب" in tl:
        m = re.search(r"(?:search|play|for|pe|par)\s+(.+)", tl)
        if m and not any(x in m.group(1) for x in ("kholo", "open")):
            q = urllib.parse.quote_plus(m.group(1).replace("chalao", "").strip())
            spawn(f"xdg-open 'https://www.youtube.com/results?search_query={q}'")
            return (f"YouTube par search kar rahi hoon.", "ur" if is_ur else "en")
        spawn("xdg-open 'https://www.youtube.com'")
        return ("YouTube khol rahi hoon." if is_ur else "Opening YouTube.", "ur" if is_ur else "en")

    if any(w in tl for w in ("google", "search ", "تلاش", "سرچ")):
        q = re.sub(r"^(google|search for|search|find)\s+", "", tl).replace("search karo", "").strip()
        if q:
            spawn(f"xdg-open 'https://www.google.com/search?q={urllib.parse.quote_plus(q)}'")
            return (f"Searching Google for {q}.", "en")

    # 5. Wi-Fi & Bluetooth
    if "wifi" in tl or "wi-fi" in tl or "وائی فائی" in tl:
        if any(w in tl for w in ("off", "band", "disable", "بند")):
            run_cmd("nmcli radio wifi off")
            return ("Wi-Fi band kar diya hai." if is_ur else "Turned Wi-Fi off.", "ur" if is_ur else "en")
        if any(w in tl for w in ("on", "chalu", "enable", "آن", "کھول")):
            run_cmd("nmcli radio wifi on")
            return ("Wi-Fi on kar diya hai." if is_ur else "Turned Wi-Fi on.", "ur" if is_ur else "en")
        trigger_shell("control")
        return ("Wi-Fi settings khol rahi hoon." if is_ur else "Opening Wi-Fi quick settings.", "ur" if is_ur else "en")

    if "bluetooth" in tl or "بلوٹوتھ" in tl:
        if any(w in tl for w in ("off", "band", "بند")):
            run_cmd("rfkill block bluetooth; bluetoothctl power off")
            return ("Bluetooth band kar diya hai." if is_ur else "Turned Bluetooth off.", "ur" if is_ur else "en")
        if any(w in tl for w in ("on", "chalu", "آن")):
            run_cmd("rfkill unblock bluetooth; bluetoothctl power on")
            return ("Bluetooth on kar diya hai." if is_ur else "Turned Bluetooth on.", "ur" if is_ur else "en")
        trigger_shell("control")
        return ("Opening Bluetooth settings.", "en")

    # 6. Volume / Awaz
    if any(w in tl for w in ("volume", "sound", "awaz", "آواز", "والیوم", "mute", "unmute")):
        num = re.search(r"(\d+)", tl)
        if "mute" in tl or "band" in tl or "بند" in tl:
            run_cmd("pactl set-sink-mute @DEFAULT_SINK@ 1")
            return ("Awaz mute kar di hai." if is_ur else "Muted audio.", "ur" if is_ur else "en")
        if "unmute" in tl:
            run_cmd("pactl set-sink-mute @DEFAULT_SINK@ 0")
            return ("Audio unmuted.", "en")
        if num:
            val = max(0, min(100, int(num.group(1))))
            run_cmd(f"pactl set-sink-volume @DEFAULT_SINK@ {val}%")
            return (f"Volume {val}% set kar diya." if is_ur else f"Set volume to {val} percent.", "ur" if is_ur else "en")
        if any(w in tl for w in ("up", "increase", "tez", "barhao", "zyada", "بڑھا")):
            run_cmd("pactl set-sink-volume @DEFAULT_SINK@ +12%")
            return ("Awaz barha di hai." if is_ur else "Volume increased.", "ur" if is_ur else "en")
        if any(w in tl for w in ("down", "decrease", "kam", "low", "کم")):
            run_cmd("pactl set-sink-volume @DEFAULT_SINK@ -12%")
            return ("Awaz kam kar di hai." if is_ur else "Volume decreased.", "ur" if is_ur else "en")

    # 7. Brightness / Roshni
    if any(w in tl for w in ("brightness", "roshni", "روشنی")):
        out = run_cmd("xrandr --current | awk '/ connected/{print $1; exit}'") or "eDP-1"
        if any(w in tl for w in ("down", "kam", "dim", "کم")):
            run_cmd(f"xrandr --output {out} --brightness 0.65")
            return ("Brightness kam kar di hai." if is_ur else "Lowered screen brightness.", "ur" if is_ur else "en")
        run_cmd(f"xrandr --output {out} --brightness 1.0")
        return ("Brightness full kar di hai." if is_ur else "Screen brightness set to full.", "ur" if is_ur else "en")

    # 8. Screenshots
    if any(w in tl for w in ("screenshot", "snip", "capture", "اسکرین شاٹ")):
        trigger_shell("snip")
        return ("Snipping tool khol rahi hoon." if is_ur else "Opening Snipping Tool.", "ur" if is_ur else "en")

    # 9. Desktop / Lock / Power
    if "show desktop" in tl or "minimize all" in tl or "desktop dikhao" in tl:
        spawn("xdotool key Super_L+d")
        return ("Showing desktop.", "en")
    if "lock" in tl or "لاک" in tl:
        spawn("xflock4")
        return ("Locking screen.", "en")
    if "shut down" in tl or "shutdown" in tl or "power off" in tl or "بند کرو" in tl:
        spawn("systemctl poweroff")
        return ("Shutting down.", "en")
    if "restart" in tl or "reboot" in tl:
        spawn("systemctl reboot")
        return ("Restarting laptop.", "en")

    # 10. Open Apps (English + Urdu)
    app_map = [
        (("install app", "app install", "store", "انسٹال"), lambda: trigger_shell("installapp"), "Opening App Installer."),
        (("task manager", "ٹاسک مینیجر"), lambda: trigger_shell("taskmgr"), "Opening Task Manager."),
        (("task view", "desktops"), lambda: trigger_shell("taskview"), "Opening Task View."),
        (("control panel", "کنٹرول پینل"), lambda: trigger_shell("controlpanel"), "Opening Control Panel."),
        (("settings", "setting", "سیٹنگ"), lambda: trigger_shell("settings"), "Opening Settings."),
        (("terminal", "cmd", "command", "ٹرمینل"), lambda: spawn("qterminal || xfce4-terminal"), "Opening Terminal."),
        (("explorer", "files", "folder", "فائل"), lambda: spawn("thunar"), "Opening File Explorer."),
        (("browser", "brave", "chrome", "firefox", "انٹرنیٹ", "براؤزر"), lambda: spawn("brave-browser || firefox"), "Opening Web Browser."),
        (("code", "vs code", "vscode", "editor"), lambda: spawn("code || mousepad"), "Opening VS Code."),
        (("whatsapp", "واٹس ایپ"), lambda: spawn("xdg-open 'https://web.whatsapp.com'"), "Opening WhatsApp Web."),
        (("notification", "calendar", "نوٹیفکیشن"), lambda: trigger_shell("notifications"), "Opening Notification Center."),
    ]
    for keys, action, msg in app_map:
        if any(k in tl for k in keys):
            action()
            return (msg, "en")

    # Fallback: launch matching desktop app by name
    cleaned = re.sub(r"^(open|launch|start|run|kholo|chalao)\s+", "", tl).replace("kholo", "").strip()
    if cleaned and len(cleaned) >= 2:
        from gi.repository import Gio
        for app in Gio.AppInfo.get_all():
            nm = (app.get_display_name() or "").lower()
            if cleaned in nm:
                app.launch([], None)
                return (f"Opening {app.get_display_name()}.", "en")

    return (
        ("Maaf kijiye, main samajh nahi saki — dobara bolein." if is_ur else "Sorry, I didn't catch a command. Try 'Open browser', 'Wi-Fi off', or 'Time batao'."),
        "ur" if is_ur else "en",
    )


class SiriOrbWindow(Gtk.Window):
    def __init__(self, daemon_ref=None):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.daemon_ref = daemon_ref
        self.get_style_context().add_class("voice-orb-win")
        self.set_title("Voice Assistant")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_keep_above(True)
        self.set_app_paintable(True)
        self.set_size_request(440, 230)
        self.set_default_size(440, 230)

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual and screen.is_composited():
            self.set_visual(visual)

        self.phase = 0.0
        self.level = 0.25
        self.state = "idle"  # idle | listening | thinking | replied

        self.connect("draw", self._transparent_bg)
        self.connect("key-press-event", self._on_key)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.get_style_context().add_class("voice-card")
        self.add(card)

        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        inner.set_margin_top(14)
        inner.set_margin_bottom(14)
        inner.set_margin_start(18)
        inner.set_margin_end(18)
        card.pack_start(inner, True, True, 0)

        # Header
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        tl = Gtk.Label(xalign=0)
        tl.set_markup("<span weight='700' color='#34D399'>Voice Assistant  •  English &amp; Urdu</span>")
        hdr.pack_start(tl, True, True, 0)
        xb = Gtk.Button(label="✕")
        xb.get_style_context().add_class("voice-btn")
        xb.connect("clicked", lambda *_: self.hide_orb())
        hdr.pack_end(xb, False, False, 0)
        inner.pack_start(hdr, False, False, 0)

        # Animated Siri-Style Waveform Orb Canvas
        self.orb_canvas = Gtk.DrawingArea()
        self.orb_canvas.set_size_request(-1, 68)
        self.orb_canvas.connect("draw", self._draw_orb)
        inner.pack_start(self.orb_canvas, False, False, 0)

        self.status_lbl = Gtk.Label(label='Say "Hey Laptop" or click Listen...')
        self.status_lbl.set_line_wrap(True)
        self.status_lbl.set_max_width_chars(46)
        inner.pack_start(self.status_lbl, False, False, 0)

        # Type / Listen Bar
        brow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.cmd_entry = Gtk.Entry()
        self.cmd_entry.set_placeholder_text("Speak or type command (English / Roman Urdu)...")
        self.cmd_entry.get_style_context().add_class("voice-entry")
        self.cmd_entry.connect("activate", self._on_typed_submit)
        brow.pack_start(self.cmd_entry, True, True, 0)

        self.mic_btn = Gtk.Button(label="🎙️ Listen")
        self.mic_btn.get_style_context().add_class("voice-btn")
        self.mic_btn.connect("clicked", lambda *_: self.trigger_manual_listen())
        brow.pack_end(self.mic_btn, False, False, 0)
        inner.pack_end(brow, False, False, 0)

        GLib.timeout_add(45, self._tick_anim)

    def _transparent_bg(self, _, ctx):
        ctx.set_source_rgba(0, 0, 0, 0)
        ctx.set_operator(cairo.OPERATOR_SOURCE)
        ctx.paint()
        ctx.set_operator(cairo.OPERATOR_OVER)
        return False

    def _on_key(self, _, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.hide_orb()
            return True
        return False

    def _tick_anim(self):
        if self.get_visible():
            self.phase += 0.20 if self.state == "listening" else 0.08
            self.orb_canvas.queue_draw()
        return True

    def _draw_orb(self, widget, ctx):
        alloc = widget.get_allocation()
        w, h = alloc.width, alloc.height
        cx, cy = w / 2.0, h / 2.0
        amp = 22.0 if self.state == "listening" else (14.0 if self.state == "thinking" else 5.0)
        amp *= max(0.35, min(1.5, self.level * 2.2))

        # Siri-style glowing radial orb core (matches active Green / Blue / Red / Black theme!)
        ar, ag, ab = get_theme()["accent_f"]
        r_glow = 24.0 + amp * 0.45
        pat = cairo.RadialGradient(cx, cy, 4, cx, cy, r_glow)
        pat.add_color_stop_rgba(0.0, min(1.0, ar + 0.25), min(1.0, ag + 0.25), min(1.0, ab + 0.25), 0.95)
        pat.add_color_stop_rgba(0.55, ar, ag, ab, 0.55)
        pat.add_color_stop_rgba(1.0, ar * 0.4, ag * 0.4, ab * 0.4, 0.0)
        ctx.set_source(pat)
        ctx.arc(cx, cy, r_glow, 0, 2 * math.pi)
        ctx.fill()

        # Layered harmonic waveforms
        waves = [
            ((ar, ag, ab, 0.92), 1.0, 0.0, 2.2),
            ((min(1.0, ar + 0.20), min(1.0, ag + 0.20), min(1.0, ab + 0.20), 0.72), 1.45, 1.3, 1.8),
            ((ar * 0.75, ag * 0.75, ab * 0.75, 0.65), 0.78, 2.5, 1.6),
        ]
        for col, freq, shift, lw in waves:
            ctx.set_source_rgba(*col)
            ctx.set_line_width(lw)
            ctx.new_sub_path()
            for x in range(16, int(w) - 16, 3):
                nx = (x - cx) / (w * 0.42)
                env = max(0.0, 1.0 - nx * nx)
                y = cy + math.sin(nx * 5.0 * freq + self.phase + shift) * amp * env
                if x == 16:
                    ctx.move_to(x, y)
                else:
                    ctx.line_to(x, y)
            ctx.stroke()
        return False

    def position_bottom_center(self):
        disp = Gdk.Display.get_default()
        mon = disp.get_primary_monitor() or disp.get_monitor(0)
        g = mon.get_geometry()
        x = g.x + (g.width - 440) // 2
        y = g.y + g.height - 66 - 246
        self.move(x, y)

    def show_orb(self, status_text='Listening... Speak in English or Urdu'):
        self.position_bottom_center()
        self.status_lbl.set_text(status_text)
        self.show_all()
        self.position_bottom_center()
        self.present_with_time(Gdk.CURRENT_TIME)

    def hide_orb(self):
        self.state = "idle"
        self.hide()

    def _on_typed_submit(self, entry):
        txt = entry.get_text().strip()
        if not txt:
            return
        entry.set_text("")
        self.handle_user_utterance(txt, "en")

    def trigger_manual_listen(self):
        self.show_orb("Listening... Speak your command now")
        self.state = "listening"
        if self.daemon_ref:
            self.daemon_ref.request_command_capture()
        else:
            threading.Thread(target=self._oneshot_listen, daemon=True).start()

    def _oneshot_listen(self):
        pcm = record_utterance(max_seconds=5.5, level_cb=lambda lv: setattr(self, "level", lv))
        GLib.idle_add(self._set_thinking)
        txt, lang = recognize_speech_bilingual(pcm) if pcm else ("", "en")
        GLib.idle_add(self.handle_user_utterance, txt, lang)

    def _set_thinking(self):
        self.state = "thinking"
        self.status_lbl.set_text("Processing...")
        return False

    def handle_user_utterance(self, txt, lang):
        if not txt:
            self.state = "replied"
            self.status_lbl.set_text("Didn't hear clearly. Click Listen or type below.")
            return False
        cmd_txt = strip_wake_word(txt) or txt
        reply, rlang = execute_bilingual_command(cmd_txt, lang)
        self.state = "replied"
        t = get_theme()
        self.status_lbl.set_markup(
            f"<span color='{t['muted']}'>You: \"{GLib.markup_escape_text(txt)}\"</span>\n"
            f"<span weight='700' color='{t['bright']}'>{GLib.markup_escape_text(reply)}</span>"
        )
        speak_async(reply, rlang)
        GLib.timeout_add(4800, self._auto_hide_if_replied)
        return False

    def _auto_hide_if_replied(self):
        if self.state == "replied" and not self.cmd_entry.has_focus():
            self.hide_orb()
        return False


def record_utterance(max_seconds=5.0, level_cb=None):
    """Capture one spoken utterance using parecord + energy VAD."""
    proc = subprocess.Popen(
        ["parecord", "--raw", f"--rate={SAMPLE_RATE}", "--channels=1", "--format=s16le"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    buf = bytearray()
    started = False
    silent_chunks = 0
    max_chunks = int(max_seconds / 0.05)
    try:
        for _ in range(max_chunks):
            chunk = proc.stdout.read(BYTES_PER_CHUNK)
            if not chunk or len(chunk) < BYTES_PER_CHUNK:
                break
            samples = np.frombuffer(chunk, dtype=np.int16).astype(np.float32)
            rms = float(np.sqrt(np.mean(samples * samples)))
            if level_cb:
                level_cb(min(1.5, rms / 2200.0))
            if rms > 420.0:
                started = True
                silent_chunks = 0
                buf.extend(chunk)
            elif started:
                buf.extend(chunk)
                silent_chunks += 1
                if silent_chunks >= 14:  # 0.7s trailing silence
                    break
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=1)
        except Exception:
            proc.kill()
    return bytes(buf) if len(buf) > SAMPLE_RATE * 0.4 else b""


class VoiceDaemon:
    """Always-listening 'Hey Laptop' wake-word daemon + Siri Orb UI."""

    def __init__(self):
        self.orb = SiriOrbWindow(daemon_ref=self)
        self._capture_cmd_flag = False
        self._busy = False
        threading.Thread(target=self._wake_loop, daemon=True).start()

    def request_command_capture(self):
        self._capture_cmd_flag = True

    def open_and_listen(self):
        self.orb.trigger_manual_listen()

    def _wake_loop(self):
        """Low-CPU streaming VAD loop via single persistent parecord pipe."""
        while True:
            proc = None
            try:
                proc = subprocess.Popen(
                    ["parecord", "--raw", f"--rate={SAMPLE_RATE}", "--channels=1", "--format=s16le"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                )
                ring = bytearray()
                speech_buf = bytearray()
                speaking = False
                silent_cnt = 0
                noise_floor = 280.0

                while True:
                    chunk = proc.stdout.read(BYTES_PER_CHUNK)
                    if not chunk or len(chunk) < BYTES_PER_CHUNK:
                        break
                    samples = np.frombuffer(chunk, dtype=np.int16).astype(np.float32)
                    rms = float(np.sqrt(np.mean(samples * samples)))

                    # Adapt noise floor slowly during silence
                    if not speaking:
                        noise_floor = 0.96 * noise_floor + 0.04 * min(rms, 900.0)
                        ring.extend(chunk)
                        if len(ring) > BYTES_PER_CHUNK * 6:
                            del ring[:BYTES_PER_CHUNK]

                    thresh = max(480.0, noise_floor * 2.4)

                    # Manual listen trigger from Orb button / hotkey
                    if self._capture_cmd_flag:
                        self._capture_cmd_flag = False
                        speaking = True
                        speech_buf = bytearray(ring)
                        silent_cnt = 0
                        self._busy = True

                    if rms > thresh:
                        if not speaking:
                            speaking = True
                            speech_buf = bytearray(ring)
                        speech_buf.extend(chunk)
                        silent_cnt = 0
                        self.orb.level = min(1.5, rms / 2200.0)
                    elif speaking:
                        speech_buf.extend(chunk)
                        silent_cnt += 1
                        if silent_cnt >= 14 or len(speech_buf) > SAMPLE_RATE * 2 * 6:
                            audio_copy = bytes(speech_buf)
                            speaking = False
                            speech_buf.clear()
                            if len(audio_copy) > SAMPLE_RATE * 2 * 0.45:
                                self._process_audio(audio_copy)
            except Exception:
                time.sleep(2.0)
            finally:
                if proc:
                    proc.terminate()
                    try:
                        proc.wait(timeout=1)
                    except Exception:
                        proc.kill()
                time.sleep(1.0)

    def _process_audio(self, pcm_bytes):
        if self._busy:
            # Manual listen capture directly executes as command!
            self._busy = False
            GLib.idle_add(self.orb._set_thinking)
            txt, lang = recognize_speech_bilingual(pcm_bytes)
            GLib.idle_add(self.orb.handle_user_utterance, txt, lang)
            return

        txt, lang = recognize_speech_bilingual(pcm_bytes)
        if not txt:
            return
        tl = txt.lower()
        if any(wp in tl for wp in WAKE_PATTERNS):
            rest = strip_wake_word(txt)
            if rest and len(rest) >= 3:
                GLib.idle_add(self.orb.show_orb, f'Heard: "{txt}"')
                GLib.idle_add(self.orb.handle_user_utterance, rest, lang)
            else:
                # Wake word only: pop Siri Orb & capture follow-up command!
                GLib.idle_add(self.orb.show_orb, 'Yes? Listening... (English / Urdu)')
                GLib.idle_add(setattr, self.orb, "state", "listening")
                speak_async("Yes?", "en")
                self._busy = True
                self._capture_cmd_flag = True


def try_send_voice(cmd):
    if not os.path.exists(VOICE_SOCK):
        return False
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(0.4)
            s.connect(VOICE_SOCK)
            s.sendall(cmd.encode("utf-8"))
        return True
    except Exception:
        return False


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "listen"

    provider = Gtk.CssProvider()
    provider.load_from_data(theme_css(ORB_CSS))
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )

    if mode in ("--daemon", "daemon"):
        try:
            if os.path.exists(VOICE_SOCK):
                os.remove(VOICE_SOCK)
        except OSError:
            pass
        vd = VoiceDaemon()
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(VOICE_SOCK)
        srv.listen(8)

        def _acc():
            while True:
                try:
                    c, _ = srv.accept()
                    msg = c.recv(512).decode("utf-8", errors="ignore").strip()
                    c.close()
                    if msg == "listen":
                        GLib.idle_add(vd.open_and_listen)
                    elif msg == "toggle":
                        GLib.idle_add(lambda: vd.orb.hide_orb() if vd.orb.get_visible() else vd.open_and_listen())
                    elif msg.startswith("ask:"):
                        qtxt = msg[4:].strip()
                        if qtxt:
                            GLib.idle_add(lambda q=qtxt: (vd.orb.show_orb("Running command..."), vd.orb.handle_user_utterance(q, "en")))
                except Exception:
                    break

        threading.Thread(target=_acc, daemon=True).start()
        signal.signal(signal.SIGTERM, lambda *_: Gtk.main_quit())
        Gtk.main()
        return

    if mode == "ask" and len(sys.argv) > 2:
        q = " ".join(sys.argv[2:]).strip()
        if try_send_voice(f"ask:{q}"):
            return
    elif try_send_voice("toggle" if mode == "toggle" else "listen"):
        return

    orb = SiriOrbWindow()
    orb.connect("destroy", lambda *_: Gtk.main_quit())
    if mode == "ask" and len(sys.argv) > 2:
        orb.show_orb("Running command...")
        orb.handle_user_utterance(" ".join(sys.argv[2:]), "en")
    else:
        orb.trigger_manual_listen()
    Gtk.main()


if __name__ == "__main__":
    main()
