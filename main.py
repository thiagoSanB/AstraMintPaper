import os
import tempfile
import fcntl
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)

import glob
TEMP_DIR = tempfile.gettempdir()
for _old_sock in glob.glob(os.path.join(TEMP_DIR, "astrampv_*.sock")):
    try:
        os.remove(_old_sock)
    except Exception:
        pass

_LOCK_FILE = open(os.path.join(TEMP_DIR, "astramintpaper.lock"), "w")
try:
    fcntl.flock(_LOCK_FILE, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    print("AstraMintPaper já está em execução!")
    raise SystemExit(0)

if (os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland"
        and "cinnamon" in os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
        and os.environ.get("DISPLAY")):
    os.environ.pop("WAYLAND_DISPLAY", None)
    os.environ["GDK_BACKEND"] = "x11"
    os.environ["XDG_SESSION_TYPE"] = "x11"
    os.environ["ASTRAMINT_XWAYLAND"] = "1"

import gi
import json
gi.require_version('Gtk', '3.0')
gi.require_version('AyatanaAppIndicator3', '0.1')
from gi.repository import Gtk, GLib, Gdk
GLib.set_prgname("AstraMintPaper")
GLib.set_application_name("AstraMintPaper")
from gi.repository import AyatanaAppIndicator3 as AppIndicator
try:
    gi.require_version('XApp', '1.0')
    from gi.repository import XApp
except (ValueError, ImportError):
    XApp = None
import signal
import sys
import psutil

from astramint.core.window import AstraMintPaperEngine
from astramint.core.display import sync_config, CONFIG_FILE
from astramint.core.tracker import AstraMintPaperTracker
from astramint.players.webview import WebviewPlugin
from astramint.players.image import ImagePlugin
from astramint.players.mp4 import Mp4Plugin
from astramint.ui.editor import AstraMintPaperEditor


class AstraMintPaperApp:
    def __init__(self):
        self.config = sync_config()
        self.engines = []
        
        for mon_data in self.config.get('monitors', []):
            engine = AstraMintPaperEngine(mon_data)
            self.engines.append(engine)
        from astramint.ui.effects_overlay import EffectsManager
        EffectsManager.apply(self.config, self.engines)

        GLib.timeout_add(1000, self._deferred_load_plugins)

        self.tracker = AstraMintPaperTracker(self.engines)

        GLib.timeout_add(1500, self.run_tracker)
        
        # Polling seguro de mouse via Gdk (compativel com X11 e Wayland sem threads extras)
        self._last_mouse_pos = (-1, -1)
        self._last_mouse_pressed = False
        GLib.timeout_add(150, self._poll_mouse_gdk)

        # Monitoramento de CPU
        psutil.cpu_percent(interval=None)
        GLib.timeout_add_seconds(2, self.broadcast_stats)
        
        # Inicializa a janela do editor
        self.ui = AstraMintPaperEditor(self)
        self.setup_tray()
        GLib.idle_add(self._verify_app_integrity)


    def _deferred_load_plugins(self):
        for idx, mon_data in enumerate(self.config.get('monitors', [])):
            file_path = mon_data.get("active_preset_path", "")
            if file_path and idx < len(self.engines):
                self.load_preset_to_monitor(idx, file_path)
        return False

    def _deferred_load_plugins(self):
        for idx, mon_data in enumerate(self.config.get('monitors', [])):
            file_path = mon_data.get("active_preset_path", "")
            if file_path and idx < len(self.engines):
                self.load_preset_to_monitor(idx, file_path)
        return False

    def save_config(self):
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.config, f, indent=4)

    def load_preset_to_monitor(self, mon_idx, file_path, save=True):
        print(f"AstraMintPaper: Carregando {file_path} para o Monitor {mon_idx} (save={save})")

        self.config['monitors'][mon_idx]['active_preset_path'] = file_path
        if save:
            self.save_config()

        ext = file_path.lower().split('.')[-1]

        if ext == 'mp4':
            settings = {
                "video_path": file_path,
                "muted": self.config['monitors'][mon_idx].get("is_muted", True),
                "volume": self.config['monitors'][mon_idx].get("volume", 50),
                "fps_limit": self.config.get("global_fps", 60),
                "filter": self.config.get("global_filter", "none"),
                "color_filter": self.config.get("global_filter", "none")
            }
            self.engines[mon_idx].load_plugin(Mp4Plugin, settings)
        elif ext == 'html':
            settings = {
                "html_path": file_path,
                "muted": self.config['monitors'][mon_idx].get("is_muted", True),
                "volume": self.config['monitors'][mon_idx].get("volume", 50),
                "fps_limit": self.config.get("global_fps", 60),
                "filter": self.config.get("global_filter", "none"),
                "color_filter": self.config.get("global_filter", "none")
            }
            self.engines[mon_idx].load_plugin(WebviewPlugin, settings)
        elif ext in ('png', 'jpg', 'jpeg', 'webp', 'bmp', 'gif'):
            settings = {
                "image_path": file_path,
                "muted": True,
                "volume": 0,
                "fps_limit": self.config.get("global_fps", 60),
                "filter": self.config.get("global_filter", "none"),
                "color_filter": self.config.get("global_filter", "none"),
            }
            self.engines[mon_idx].load_plugin(ImagePlugin, settings)
        elif ext in ('png', 'jpg', 'jpeg', 'webp', 'bmp', 'gif'):
            settings = {
                "image_path": file_path,
                "muted": True,
                "volume": 0,
                "fps_limit": self.config.get("global_fps", 60),
                "filter": self.config.get("global_filter", "none"),
                "color_filter": self.config.get("global_filter", "none")
            }
            self.engines[mon_idx].load_plugin(ImagePlugin, settings)

        filtro_atual = self.config.get("global_filter", "none")
        def _reaplicar_filtro(idx=mon_idx, fk=filtro_atual):
            if idx < len(self.engines):
                self.engines[idx].handle_event("SET_FILTER", {"filter": fk})
            return False
        GLib.timeout_add(350, _reaplicar_filtro)

    def setup_tray(self):
        if XApp and XApp.StatusIcon.any_monitors():
            self.status_icon = XApp.StatusIcon()
            self.status_icon.set_name("astramintpaper")
            self.status_icon.set_icon_name(os.path.join(BASE_DIR, "assets", "astramintpaper.png"))
            self.status_icon.set_tooltip_text("AstraMintPaper")
            self.status_icon.set_secondary_menu(self.build_tray_menu(show_toggle=False))
            self.status_icon.connect("activate", self._on_tray_activate)
            self.status_icon.set_visible(True)
            return


        icon_path = os.path.join(BASE_DIR, "assets", "astramintpaper.png")
        self.indicator= AppIndicator.Indicator.new(
            "astramintpaper",
            icon_path,
            AppIndicator.IndicatorCategory.APPLICATION_STATUS
        )
        self.indicator.set_status(AppIndicator.IndicatorStatus.ACTIVE)
        if hasattr(self.indicator, "set_title"):
            self.indicator.set_title("AstraMintPaper")
        self.indicator.set_menu(self.build_tray_menu())

    def _get_autostart_path(self):
        autostart_dir = os.path.join(os.path.expanduser("~"), ".config", "autostart")
        os.makedirs(autostart_dir, exist_ok=True)
        return os.path.join(autostart_dir, "astramintpaper.desktop")

    def _is_autostart_enabled(self):
        return os.path.isfile(self._get_autostart_path())

    def _toggle_autostart(self, widget):
        desktop_file = self._get_autostart_path()
        if widget.get_active():
            py_exec = sys.executable
            main_script = os.path.abspath(__file__)
            icon_file = os.path.join(BASE_DIR, "assets", "astramintpaper.png")
            content = (
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=AstraMintPaper\n"
                "Comment=Live Wallpaper Engine (X11 & Wayland)\n"
                f"Exec=\"{py_exec}\" \"{main_script}\"\n"
                f"Icon={icon_file}\n"
                "X-GNOME-Autostart-Delay=3\n"
                "Terminal=false\n"
                "StartupNotify=false\n"
            )
            with open(desktop_file, "w", encoding="utf-8") as f:
                f.write(content)
        else:
            if os.path.isfile(desktop_file):
                os.remove(desktop_file)

    def _get_tray_labels(self):
        lang = (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or "en").lower()
        if lang.startswith("pt"):
            return {
                "editor": "Abrir o editor",
                "autostart": "Iniciar com o sistema",
                "restart": "Reiniciar",
                "quit": "Sair"
            }
        elif lang.startswith("es"):
            return {
                "editor": "Abrir el editor",
                "autostart": "Iniciar con el sistema",
                "restart": "Reiniciar",
                "quit": "Salir"
            }
        return {
            "editor": "Open Editor",
            "autostart": "Start with system",
            "restart": "Restart",
                "quit": "Quit"
        }

    def build_tray_menu(self, show_toggle=True):
        labels = self._get_tray_labels()
        menu = Gtk.Menu()

        if show_toggle:
            item_editor = Gtk.MenuItem(label=labels["editor"])
            item_editor.connect("activate", self.show_editor)
            menu.append(item_editor)

        self.item_autostart = Gtk.CheckMenuItem(label=labels["autostart"])
        self.item_autostart.set_active(self._is_autostart_enabled())
        self.item_autostart.connect("toggled", self._toggle_autostart)
        menu.append(self.item_autostart)

        item_restart = Gtk.MenuItem(label=labels["restart"])
        item_restart.connect("activate", self.restart)
        menu.append(item_restart)

        menu.append(Gtk.SeparatorMenuItem())

        item_quit = Gtk.MenuItem(label=labels["quit"])
        item_quit.connect("activate", self.quit)
        menu.append(item_quit)

        menu.show_all()
        return menu

    def _toggle_manual_pause(self, widget):
        self._manual_paused = not getattr(self, "_manual_paused", False)
        self.item_pause.set_label(TEXTS["resume_all"] if self._manual_paused else TEXTS["pause_all"])
        if self._manual_paused:
            for eng in self.engines:
                eng.handle_event("SET_PAUSED", {"should_pause": True})
        else:
            for m in self.tracker.monitors:
                m["was_paused"] = None
            self.tracker.last_check_time = 0
            self.tracker.update()

    def _on_tray_activate(self, icon, button, time):
        if button == Gdk.BUTTON_PRIMARY:
            self.toggle_editor(time)

    def toggle_editor(self, time=0):
        if not self.ui.get_visible():
            self.show_editor(None)
        self.ui.deiconify()
        self.ui.present_with_time(time)

    def restart(self, *args):
        if hasattr(self, "mouse_listener"):
            self.mouse_listener.stop()
        for engine in self.engines:
            if engine.plugin:
                engine.plugin.teardown()
            engine.window.destroy()
        os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)] + sys.argv[1:])

    def show_editor(self, source):
        if hasattr(self.ui, "prepare_session"):
            self.ui.prepare_session()
        self.ui.show_all()
        self.ui.present()

    def _poll_mouse_gdk(self):
        display = Gdk.Display.get_default()
        if not display:
            return True
        seat = display.get_default_seat()
        if not seat:
            return True
        pointer = seat.get_pointer()
        if not pointer:
            return True
        _, x, y = pointer.get_position()
        if (x, y) != self._last_mouse_pos:
            self._last_mouse_pos = (x, y)
            self._dispatch_mouse_events(x, y)

        return True

    def _dispatch_mouse_click(self, x, y, pressed):
        for engine in self.engines:
            geo = engine.mon.get('geometry')

            if (geo['x'] <= x <= geo['x'] + geo['w'] and geo['y'] <= y <= geo['y'] + geo['h']):
                engine.handle_event("MOUSE_CLICK", {"clicked": pressed})

            return False

    # Converte coordenadas e envia para os motores de cada monitor
    def _dispatch_mouse_events(self, x, y):
        for engine in self.engines:
            geo = engine.mon.get('geometry')
            
            # Converte coordenadas globais da tela para coordenadas locais do monitor
            local_x = x - geo['x']
            local_y = y - geo['y']
            
            engine.handle_event("MOUSE_MOVE", {"local_x": local_x, "local_y": local_y})
        
        # Retorna False para o GLib.idle_add executar apenas uma vez por evento
        return False 

    def _is_screen_locked(self):
        try:
            out = subprocess.check_output(
                ["loginctl", "show-session", os.environ.get("XDG_SESSION_ID", "auto"), "-p", "LockedHint"],
                encoding="utf-8", stderr=subprocess.DEVNULL, timeout=0.3
            )
            return "LockedHint=yes" in out
        except Exception:
            return False

    def broadcast_stats(self):
        cpu = psutil.cpu_percent(interval=None)
        ram = psutil.virtual_memory().percent

        locked = self._is_screen_locked()
        if locked != getattr(self, "_was_screen_locked", False):
            self._was_screen_locked = locked
            if locked:
                for engine in self.engines:
                    engine.handle_event("SET_PAUSED", {"should_pause": True})
            else:
                for m in self.tracker.monitors:
                    m["was_paused"] = None
                self.tracker.last_check_time = 0
                self.tracker.update()

        # Protecao contra vazamento de memoria em sessoes longas: reinicia player se passar de 650MB
        for idx, engine in enumerate(self.engines):
            plugin = getattr(engine, "plugin", None)
            proc = getattr(plugin, "proc", None)
            if proc and proc.poll() is None:
                try:
                    mem_mb = psutil.Process(proc.pid).memory_info().rss / (1024 * 1024)
                    if mem_mb > 650:
                        path = self.config["monitors"][idx].get("active_preset_path", "")
                        if path:
                            print(f"AstraMintPaper [MEM-GUARD]: Reiniciando player da Tela {idx+1} ({mem_mb:.0f}MB)")
                            self.load_preset_to_monitor(idx, path, save=False)
                except Exception:
                    pass
            engine.handle_event("SYS_STATS", {"cpu": cpu, "ram": ram})
        return True

    def run_tracker(self):
        if not getattr(self, "_manual_paused", False):
            self.tracker.update()
        return True

    def _safety_watchdog(self):
        # 1. Verifica se algum plugin MPV travou ou caiu
        for engine in self.engines:
            if engine.plugin and hasattr(engine.plugin, "is_healthy"):
                if not engine.plugin.is_healthy():
                    print("AstraMintPaper [FAIL-SAFE]: Encerrando app para proteger o servidor grafico!")
                    self.quit()
                    return False
        # 2. Verifica se o uso de CPU do processo passou de 90% (sinal de loop travado)
        if psutil.Process(os.getpid()).cpu_percent(interval=None) > 90.0:
            print("AstraMintPaper [FAIL-SAFE]: Uso critico de CPU detectado. Encerrando por seguranca!")
            self.quit()
            return False
        return True

    def _verify_app_integrity(self):
        try:
            from astramint.security.integrity import verify_integrity
            tampered = verify_integrity()
            if tampered:
                dlg = Gtk.MessageDialog(
                    transient_for=None, flags=0,
                    message_type=Gtk.MessageType.WARNING,
                    buttons=Gtk.ButtonsType.YES_NO,
                    text="Aviso de Integridade — AstraMintPaper",
                )
                dlg.format_secondary_text(
                    "Arquivos modificados fora da versão oficial:\n\n"
                    + "\n".join(f"• {f}" for f in tampered)
                    + "\n\nDeseja continuar mesmo assim?"
                )
                resp = dlg.run()
                dlg.destroy()
                if resp != Gtk.ResponseType.YES:
                    self.quit()
        except Exception:
            pass
        return False

    def quit(self, *args):
        # Encerra limpo ao fechar o aplicativo
        if hasattr(self, 'mouse_listener'):
            self.mouse_listener.stop()

        from astramint.ui.effects_overlay import EffectsManager
        EffectsManager.teardown()
            
        for engine in self.engines:
            if engine.plugin:
                engine.plugin.teardown()
            engine.window.destroy()
        Gtk.main_quit()
        sys.exit(0)

    def run(self):
        GLib.timeout_add_seconds(1, self._safety_watchdog)
        if "--test" in sys.argv:
            try:
                idx = sys.argv.index("--test")
                secs = int(sys.argv[idx + 1])
                print(f"AstraMintPaper [MODO TESTE]: Encerramento automatico agendado para {secs}s.")
                GLib.timeout_add_seconds(secs, self.quit)
            except Exception:
                GLib.timeout_add_seconds(60, self.quit)
        signal.signal(signal.SIGINT, self.quit)
        signal.signal(signal.SIGTERM, self.quit)
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, self.quit)
        Gtk.main()

if __name__ == "__main__":
    if os.environ.get("ASTRAMINT_XWAYLAND") == "1":
        # No XWayland o menu dos seletores fecha ao soltar o clique: usa lista
        from gi.repository import Gdk
        css = Gtk.CssProvider()
        css.load_from_data(b"combobox {-GtkComboBox-appears-as-list: 1; }")
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
    app = AstraMintPaperApp()
    app.run()