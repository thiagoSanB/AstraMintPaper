import os
import subprocess
import time
from gi.repository import Gdk
from astramint.core.base import AstraMintPaperEvents

IS_WAYLAND = os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland" or bool(os.environ.get("WAYLAND_DISPLAY"))

class AstraMintPaperTracker:
    def __init__(self, engines=None):
        self.engines = engines if engines is not None else []
        self.fullscreen_threshold = 0.96
        self.area_threshold_percent = 0.001
        self.last_check_time = 0
        self.check_cooldown = 1.0
        self.monitors = []
        self._detect_monitors()

    def _detect_monitors(self):
        display = Gdk.Display.get_default()
        if not display:
            return
        for i in range(display.get_n_monitors()):
            monitor = display.get_monitor(i)
            geo = monitor.get_geometry()
            self.monitors.append({
                "id": i,
                "area": max(1, geo.width * geo.height),
                "geometry": {"x": geo.x, "y": geo.y, "w": geo.width, "h": geo.height},
                "was_paused": False,
                "was_muted": False
            })

    def update(self):
        if IS_WAYLAND or not self.engines:
            return

        current_time = time.time()
        if current_time - self.last_check_time < self.check_cooldown:
            return
        self.last_check_time = current_time

        try:
            output = subprocess.check_output(["wmctrl", "-lG"], encoding="utf-8", stderr=subprocess.DEVNULL, timeout=0.25)
            window_lines = output.strip().split('\n')
        except Exception:
            return

        # Guarda por monitor se ha algo em tela cheia e o maior percentual de cobertura
        fullscreen_per_mon = {m['id']: False for m in self.monitors}
        coverage_per_mon = {m['id']: 0.0 for m in self.monitors}

        engine_wids = set()
        for e in self.engines:
            if e.window and e.window.get_window() and hasattr(e.window.get_window(), "get_xid"):
                engine_wids.add(hex(e.window.get_window().get_xid()).lower())

        for line in window_lines:
            parts = line.split()
            if len(parts) < 6:
                continue
            wid = parts[0].lower()
            if wid in engine_wids:
                continue

            try:
                wx, wy, ww, wh = int(parts[2]), int(parts[3]), int(parts[4]), int(parts[5])
            except ValueError:
                continue

            win_info = None
            for m in self.monitors:
                overlap = self._calculate_overlap(wx, wy, ww, wh, m['geometry'])
                coverage = overlap / m['area']
                if coverage <= self.area_threshold_percent:
                    continue

                if win_info is None:
                    win_info = self._inspect_window(wid)

                # Ignora janelas minimizadas, desktop ou paineis/docks
                if not win_info["valid"]:
                    continue

                coverage_per_mon[m['id']] = max(coverage_per_mon[m['id']], coverage)

                # Pausa SOMENTE se estiver em tela cheia (F11) ou maximizada cobrindo toda a tela
                if win_info["is_fullscreen"] or (win_info["is_maximized"] and coverage >= self.fullscreen_threshold):
                    fullscreen_per_mon[m['id']] = True

        self._dispatch_state_changes(fullscreen_per_mon, coverage_per_mon)

    def _calculate_overlap(self, wx, wy, ww, wh, m_geo):
        overlap_x = max(0, min(wx + ww, m_geo['x'] + m_geo['w']) - max(wx, m_geo['x']))
        overlap_y = max(0, min(wy + wh, m_geo['y'] + m_geo['h']) - max(wy, m_geo['y']))
        return overlap_x * overlap_y

    def _dispatch_state_changes(self, fullscreen_per_mon, coverage_per_mon):
        for m in self.monitors:
            mid = m['id']
            should_pause = fullscreen_per_mon[mid]
            should_mute = coverage_per_mon[mid] > self.area_threshold_percent

            if should_pause != m['was_paused']:
                m['was_paused'] = should_pause
                for engine in self.engines:
                    if engine.mon.get('id') == mid:
                        engine.handle_event(AstraMintPaperEvents.SET_PAUSED, {"should_pause": should_pause})

            if should_mute != m['was_muted']:
                m['was_muted'] = should_mute
                for engine in self.engines:
                    if engine.mon.get('id') == mid:
                        engine.handle_event(AstraMintPaperEvents.SET_MUTED, {"should_mute": should_mute})

    def _inspect_window(self, wid):
        try:
            w_type = subprocess.check_output(
                ["xprop", "-id", wid, "_NET_WM_WINDOW_TYPE"],
                encoding="utf-8", stderr=subprocess.DEVNULL, timeout=0.2
            )
            if "_NET_WM_WINDOW_TYPE_DESKTOP" in w_type or "_NET_WM_WINDOW_TYPE_DOCK" in w_type:
                return {"valid": False, "is_fullscreen": False, "is_maximized": False}

            state = subprocess.check_output(
                ["xprop", "-id", wid, "_NET_WM_STATE"],
                encoding="utf-8", stderr=subprocess.DEVNULL, timeout=0.2
            )
            # Se a janela estiver minimizada, ignora (nao pausa o papel de parede)
            if "_NET_WM_STATE_HIDDEN" in state:
                return {"valid": False, "is_fullscreen": False, "is_maximized": False}

            is_fullscreen = "_NET_WM_STATE_FULLSCREEN" in state
            is_maximized = ("_NET_WM_STATE_MAXIMIZED_HORZ" in state and "_NET_WM_STATE_MAXIMIZED_VERT" in state)
            return {"valid": True, "is_fullscreen": is_fullscreen, "is_maximized": is_maximized}
        except Exception:
            return {"valid": False, "is_fullscreen": False, "is_maximized": False}
