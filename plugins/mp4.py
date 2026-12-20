import os, json, shutil, socket, subprocess, tempfile, gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk
from pathlib import Path
from engine.base import AstraMintPaperPlugin, AstraMintPaperEvents

IS_WAYLAND = os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland" or bool(os.environ.get("WAYLAND_DISPLAY"))

FILTER_BASE = {
    "none": "",
    "warm": "colorbalance=rs=0.42:gs=0.10:bs=-0.36:rm=0.26:bm=-0.24:rh=0.16:bh=-0.18",
    "cold": "colorbalance=rs=-0.45:gs=0.08:bs=0.55:rm=-0.32:bm=0.40:rh=-0.24:bh=0.32",
    "bw": "eq=saturation=0",
    "invert": "negate",
}

def build_vf_string(filter_key="none", brightness=0, fps_limit=60):
    parts = []
    base = FILTER_BASE.get(filter_key, "")
    if base:
        parts.append(base)
    if brightness != 0:
        b_val = max(-0.5, min(0.5, brightness / 100.0))
        parts.append(f"eq=brightness={b_val:.2f}")
    if int(fps_limit) < 60:
        parts.append(f"fps={int(fps_limit)}")
    return f"lavfi=[{','.join(parts)}]" if parts else ""

class Mp4Plugin(AstraMintPaperPlugin):
    @staticmethod
    def get_plugin_info():
        return {'display_name': 'MP4 Player', 'description': 'Adaptive MPV wallpaper player'}

    @staticmethod
    def get_plugin_settings_info():
        return [{'property': ['muted', 'volume'], 'default': [True, 50], 'control_type': 'CHECKBOX_AND_SLIDER', 'checkbox_settings': {'label': 'Mute'}, 'slider_settings': {'lower': 0, 'upper': 100}, 'category': 'Audio'}]

    def __init__(self, engine, settings):
        super().__init__(engine, settings)
        self.proc = None
        self.video_widget = None
        self.ipc_path = None
        self._ipc_dir = None

    def setup(self):
        file_path = Path(self.settings.get('video_path', '')).absolute()
        if not self.settings.get('video_path') or not file_path.is_file():
            return False
        if IS_WAYLAND and shutil.which("mpvpaper"):
            self._start_wayland_mpvpaper(str(file_path))
            return True
        self.video_widget = Gtk.DrawingArea()
        self.video_widget.connect("realize", self._on_realize)
        self.engine.container.pack_start(self.video_widget, True, True, 0)
        self.engine.window.show_all()
        return True

    def _build_mpv_options(self):
        muted = "yes" if self.settings.get('muted', True) else "no"
        volume = str(self.settings.get('volume', 50))
        vf = build_vf_string(
            self.settings.get('color_filter', 'none'),
            self.settings.get('brightness', 0),
            self.settings.get('fps_limit', 60)
        )
        self._ipc_dir = tempfile.mkdtemp(prefix="astrampv_")
        self.ipc_path = os.path.join(self._ipc_dir, "mpv.sock")
        mon_width = self.engine.mon.get('geometry', {}).get('w', 1920)

        opts = [
            "--loop=inf", "--no-osc", "--no-osd-bar", "--no-input-default-bindings",
            "--no-config", "--hwdec=auto-copy", "--vo=gpu", "--profile=fast",
            "--vd-lavc-threads=0", "--cache=no", "--stop-screensaver=no",
            "--demuxer-max-bytes=32M", f"--mute={muted}", f"--volume={volume}",
            f"--brightness={brightness}",
            f"--input-ipc-server={self.ipc_path}",
        ]
        if vf:
            opts.append(f"--vf={vf}")
        opts.extend(["--scale=spline36", "--dscale=mitchell"] if mon_width >= 2560 else ["--scale=bilinear", "--dscale=bilinear", "--cscale=bilinear"])
        return opts

    def _start_wayland_mpvpaper(self, file_path):
        opts = self._build_mpv_options()
        mon_idx = self.engine.mon.get('id', 0)
        out_name = "*"
        try:
            disp = Gdk.Display.get_default()
            if disp and mon_idx < disp.get_n_monitors() and disp.get_monitor(mon_idx).get_model():
                out_name = disp.get_monitor(mon_idx).get_model()
        except Exception:
            pass
        self.proc = subprocess.Popen(["mpvpaper", "-o", " ".join(opts), out_name, file_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _on_realize(self, widget):
        file_path = str(Path(self.settings.get('video_path', '')).absolute())
        cmd = ["mpv"] + self._build_mpv_options()
        if not IS_WAYLAND and hasattr(widget.get_window(), "get_xid"):
            cmd.append(f"--wid={widget.get_window().get_xid()}")
        cmd.append(file_path)
        self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _send_ipc(self, command_list):
        if not self.ipc_path or not os.path.exists(self.ipc_path):
            return
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.settimeout(0.2)
                s.connect(self.ipc_path)
                s.sendall((json.dumps({"command": command_list}) + "\n").encode("utf-8"))
        except Exception:
            pass

    def _refresh_vf(self):
        vf = build_vf_string(
            self.settings.get('color_filter', 'none'),
            self.settings.get('brightness', 0),
            self.settings.get('fps_limit', 60)
        )
        self._send_ipc(["set_property", "vf", vf])

    def teardown(self):
        if self.proc:
            self.proc.terminate()
            try: self.proc.wait(timeout=1)
            except Exception: self.proc.kill()
            self.proc = None
        if self._ipc_dir and os.path.isdir(self._ipc_dir):
            shutil.rmtree(self._ipc_dir, ignore_errors=True)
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
            self.settings["color_filter"] = data.get("filter", "none")
            self._refresh_vf()
        elif event_type == "SET_BRIGHTNESS":
            self.settings["brightness"] = int(data.get("brightness", 0))
            self._refresh_vf()
        elif event_type == "SET_FPS":
            self.settings["fps_limit"] = int(data.get("fps", 60))
            self._refresh_vf()
