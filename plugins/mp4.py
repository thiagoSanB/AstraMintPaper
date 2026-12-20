import os
import json
import shutil
import socket
import subprocess
import tempfile
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk
from pathlib import Path

from engine.base import AstraMintPaperPlugin, AstraMintPaperEvents

IS_WAYLAND = os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland" or bool(os.environ.get("WAYLAND_DISPLAY"))

FILTER_MAP = {
    "none": "",
    "warm": "lavfi=[colorbalance=rs=0.42:gs=0.10:bs=-0.36:rm=0.26:bm=-0.24:rh=0.16:bh=-0.18]",
    "cold": "lavfi=[colorbalance=rs=-0.45:gs=0.08:bs=0.55:rm=-0.32:bm=0.40:rh=-0.24:bh=0.32]",
    "bw": "lavfi=[eq=saturation=0]",
    "invert": "lavfi=[negate]",
}

class Mp4Plugin(AstraMintPaperPlugin):
    @staticmethod
    def get_plugin_info():
        return {
            'display_name': 'MP4 Player',
            'description': 'Adaptive MPV/mpvpaper wallpaper player (X11 & Wayland)'
        }

    @staticmethod
    def get_plugin_settings_info():
        return [
            {
                'property': ['muted', 'volume'],
                'default': [True, 50],
                'control_type': 'CHECKBOX_AND_SLIDER',
                'checkbox_settings': {'label': 'Mute'},
                'slider_settings': {'lower': 0, 'upper': 100},
                'category': 'Audio'
            },
        ]

    def __init__(self, engine, settings):
        super().__init__(engine, settings)
        self.proc = None
        self.video_widget = None
        self.ipc_path = None

    def setup(self):
        video_path = self.settings.get('video_path', '')
        if not video_path:
            return False

        file_path = Path(video_path).absolute()
        if not file_path.is_file():
            print(f"AstraMintPaper: File not found: {file_path}")
            return False

        self.video_widget = Gtk.DrawingArea()
        self.video_widget.connect("realize", self._on_realize)
        self.engine.container.pack_start(self.video_widget, True, True, 0)
        self.engine.window.show_all()
        return True

    def _get_wayland_output_name(self):
        try:
            display = Gdk.Display.get_default()
            mon_idx = self.engine.mon.get('id', 0)
            if display and mon_idx < display.get_n_monitors():
                mon = display.get_monitor(mon_idx)
                if hasattr(mon, "get_model") and mon.get_model():
                    return mon.get_model()
        except Exception:
            pass
        return "*"

    def _on_realize(self, widget):
        file_path = str(Path(self.settings.get('video_path', '')).absolute())
        muted = "yes" if self.settings.get('muted', True) else "no"
        volume = str(self.settings.get('volume', 50))
        color_filter = self.settings.get('color_filter', 'none')
        vf_value = FILTER_MAP.get(color_filter, "")
        self.ipc_path = tempfile.mktemp(prefix="astrampv_", suffix=".sock")

        geo = self.engine.mon.get('geometry', {})
        mon_width = geo.get('w', 1920)

        mpv_opts = [
            "--loop=inf",
            "--no-osc",
            "--no-osd-bar",
            "--no-input-default-bindings",
            "--no-config",
            "--hwdec=auto-copy", "--framedrop=vo", "--cache=no", "--stop-screensaver=no", "--demuxer-max-bytes=32M",
            "--vo=gpu",
            "--profile=fast",
            "--vd-lavc-threads=4",
            f"--mute={muted}",
            f"--volume={volume}",
            f"--input-ipc-server={self.ipc_path}",
        ]

        if vf_value:
            mpv_opts.append(f"--vf={vf_value}")

        if mon_width >= 2560:
            mpv_opts.extend(["--scale=spline36", "--dscale=mitchell"])
        else:
            mpv_opts.extend(["--scale=bilinear", "--dscale=bilinear", "--cscale=bilinear"])

        if IS_WAYLAND and shutil.which("mpvpaper"):
            output_name = self._get_wayland_output_name()
            cmd = ["mpvpaper", "-o", " ".join(mpv_opts), output_name, file_path]
        else:
            cmd = ["mpv"] + mpv_opts
            if not IS_WAYLAND and hasattr(widget.get_window(), "get_xid"):
                xid = widget.get_window().get_xid()
                cmd.append(f"--wid={xid}")
            cmd.append(file_path)

        self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _send_ipc(self, command_list):
        if not self.ipc_path or not os.path.exists(self.ipc_path):
            return
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.settimeout(0.2)
                s.connect(self.ipc_path)
                payload = json.dumps({"command": command_list}) + "\n"
                s.sendall(payload.encode("utf-8"))
        except Exception:
            pass

    def teardown(self):
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=1)
            except Exception:
                self.proc.kill()
            self.proc = None
        if self.ipc_path and os.path.exists(self.ipc_path):
            try:
                os.remove(self.ipc_path)
            except Exception:
                pass
        if self.video_widget:
            self.video_widget.destroy()
            self.video_widget = None

    def handle_event(self, event_type, data):
        if not self.proc:
            return
        if event_type == AstraMintPaperEvents.SET_PAUSED:
            self._send_ipc(["set_property", "pause", bool(data.get('should_pause', False))])
        elif event_type == AstraMintPaperEvents.SET_MUTED:
            self._send_ipc(["set_property", "mute", bool(data.get('should_mute', True))])
        elif event_type == "SET_VOLUME":
            self._send_ipc(["set_property", "volume", int(data.get('volume', 50))])
        elif event_type == "SET_FILTER":
            filter_key = data.get("filter", "none")
            self.settings["color_filter"] = filter_key
            vf_value = FILTER_MAP.get(filter_key, "")
            self._send_ipc(["set_property", "vf", vf_value])
