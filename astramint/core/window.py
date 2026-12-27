import os
import subprocess
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GLib
from astramint.core.clock_window import ClockWindow

IS_WAYLAND = os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland" or bool(os.environ.get("WAYLAND_DISPLAY"))

try:
    if IS_WAYLAND:
        gi.require_version('GtkLayerShell', '0.1')
        from gi.repository import GtkLayerShell
        HAS_LAYER_SHELL = GtkLayerShell.is_supported()
    else:
        HAS_LAYER_SHELL = False
except Exception:
    HAS_LAYER_SHELL = False

DESKTOP_WINDOW_CLASSES = (
    "nemo-desktop",
    "caja",
    "xfdesktop",
    "pcmanfm",
    "nautilus",
)

class AstraMintPaperEngine:
    def __init__(self, mon_data):
        self.mon = mon_data
        self.is_wayland = IS_WAYLAND
        self.window = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
        
        screen = self.window.get_screen()
        visual = screen.get_rgba_visual()
        if visual and not self.is_wayland:
            self.window.set_visual(visual)

        self.window.set_title("AstraMintPaper-Canvas")
        self.window.set_decorated(False)
        self.window.set_accept_focus(False)
        self.window.set_skip_taskbar_hint(True)
        self.window.set_skip_pager_hint(True)

        geo = mon_data.get('geometry', mon_data)

        if self.is_wayland and HAS_LAYER_SHELL:
            GtkLayerShell.init_for_window(self.window)
            GtkLayerShell.set_layer(self.window, GtkLayerShell.Layer.BACKGROUND)
            GtkLayerShell.set_namespace(self.window, "astramintpaper")
            GtkLayerShell.set_exclusive_zone(self.window, -1)
            for edge in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
                GtkLayerShell.set_anchor(self.window, edge, True)
            display = Gdk.Display.get_default()
            mon_idx = mon_data.get('id', 0)
            if display and mon_idx < display.get_n_monitors():
                GtkLayerShell.set_monitor(self.window, display.get_monitor(mon_idx))
        else:
            self.window.set_type_hint(Gdk.WindowTypeHint.DESKTOP)
            self.window.set_keep_below(True)
            self.window.stick()
            self.window.move(geo['x'], geo['y'])
            self.window.resize(geo['w'], geo['h'])
            # Ancora apenas uma vez apos o MPV iniciar (sem loop continuo que faz os icones piscarem)
            GLib.timeout_add(1200, self._anchor_once)
        
        self.container = Gtk.Box()
        self.window.add(self.container)
        self.plugin = None
        self.clock_window = ClockWindow(self)
        GLib.timeout_add(1800, self.clock_window.refresh)

    def _anchor_once(self):
        """Posiciona o video atras dos icones da area de trabalho sem causar flickering."""
        if self.is_wayland or not self.window.get_window():
            return False

        gdk_win = self.window.get_window()
        gdk_win.lower()

        if hasattr(gdk_win, "get_xid"):
            my_xid = hex(gdk_win.get_xid())
            self._place_below_desktop_icons(my_xid)

        return False  # Executa apenas uma vez por carga de video

    def _place_below_desktop_icons(self, my_xid):
        try:
            subprocess.run(
                ["wmctrl", "-i", "-r", my_xid, "-b", "add,below"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=0.2
            )
            out = subprocess.check_output(
                ["wmctrl", "-lx"],
                encoding="utf-8", stderr=subprocess.DEVNULL, timeout=0.2
            )
            for line in out.splitlines():
                parts = line.split()
                if len(parts) >= 3:
                    wid, wclass = parts[0], parts[2].lower()
                    if any(dc in wclass for dc in DESKTOP_WINDOW_CLASSES):
                        # Traz a camada transparente de icones para cima do video
                        subprocess.run(
                            ["wmctrl", "-i", "-a", wid],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=0.2
                        )
        except Exception:
            pass

    def load_plugin(self, plugin_class, settings):
        if self.plugin:
            self.plugin.teardown()
            for child in self.container.get_children():
                self.container.remove(child)

        self.plugin = plugin_class(self, settings)
        if not self.plugin.setup():
            print(f"AstraMintPaper: Falha ao carregar player {plugin_class.__name__}")
            self.plugin = None
            self.window.show_all()
        
        if not self.is_wayland:
            GLib.timeout_add(600, self._anchor_once)

    def handle_event(self, event_type, data):
        if self.plugin:
            self.plugin.handle_event(event_type, data)
