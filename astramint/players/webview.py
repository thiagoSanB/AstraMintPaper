import gi
gi.require_version('Gtk', '3.0')
gi.require_version('WebKit2', '4.1')
from gi.repository import Gtk, GLib, Gdk, WebKit2
from pathlib import Path
import json

from astramint.core.base import AstraMintPaperPlugin, AstraMintPaperEvents

class WebviewPlugin(AstraMintPaperPlugin):
    
    @staticmethod
    def get_plugin_info():
        return {
            'display_name': 'Webview',
            'description': 'Display a local HTML page with JavaScript interactivity'
        }

    @staticmethod
    def get_plugin_settings_info():
        # Definicao dos controles de audio do player HTML
        return [
            {
                'property': ['muted', 'volume'],
                'default': [True, 50],
                'control_type': 'CHECKBOX_AND_SLIDER',
                'checkbox_settings': {'label': 'Mute'},
                'slider_settings': {'lower': 0, 'upper': 100},
                'category': 'Audio'
            },
            {
                'property': 'fps_limit',
                'default': 60,
                'control_type': 'SLIDER',
                'settings': {'lower': 15, 'upper': 144},
                'label': 'FPS Limit'
            }
        ]

    def __init__(self, engine, settings):
        super().__init__(engine, settings)
        self.webview = None

    def setup(self):
        # Carrega as configuracoes isoladas desta instancia
        html_path = self.settings.get('html_path', '')
        if not html_path:
            print("AstraMintPaper: Falha no WebviewPlugin - Nenhum html_path informado.")
            return False

        file_path = Path(html_path).absolute()
        if not file_path.is_file():
            print(f"AstraMintPaper: Falha no WebviewPlugin - Arquivo nao encontrado: {file_path}")
            return False

        self.webview = WebKit2.WebView()
        self.webview.set_background_color(Gdk.RGBA(0, 0, 0, 0))
        
        webview_settings = self.webview.get_settings()
        webview_settings.set_allow_file_access_from_file_urls(True)
        webview_settings.set_enable_2d_canvas_acceleration(True)
        webview_settings.set_media_playback_allows_inline(True)
        webview_settings.set_media_playback_requires_user_gesture(False)
        
        self.engine.container.pack_start(self.webview, True, True, 0)
        self.engine.window.show_all()

        # Aplica estado inicial de audio
        self.webview.set_is_muted(self.settings.get('muted', True))
        
        # Carrega o arquivo HTML local
        self.webview.load_uri(file_path.as_uri())

        # Aplica parametros iniciais de JS apos carregar
        fps_limit = self.settings.get('fps_limit', 60)
        volume = self.settings.get('volume', 50)
        init_script = f"if(window.setFPS) {{ setFPS({fps_limit}); if(window.updateVolume) {{ updateVolume({volume}); }}}}"
        GLib.timeout_add(1000, lambda: self.webview.run_javascript(init_script, None, None, None))

        return True

    def teardown(self):
        if self.webview:
            self.webview.destroy()
            self.webview = None

    def handle_event(self, event_type, data):
        # Roteador central de eventos do motor
        if not self.webview:
            return

        if event_type == AstraMintPaperEvents.SET_PAUSED:
            self._set_paused(data.get('should_pause', False))
        elif event_type == AstraMintPaperEvents.SET_MUTED:
            self._set_muted(data.get('should_mute', True))
        elif event_type == "SET_VOLUME":
            self._set_volume(data.get('volume', 0))
        elif event_type == "MOUSE_MOVE":
            self._on_mouse_move(data)
        elif event_type == "MOUSE_CLICK":
            self._on_mouse_click(data)
        elif event_type == "SYS_STATS":
            self._update_system_stats(data)

    # --- Manipuladores Internos de Eventos ---

    def _set_paused(self, should_pause):
        # 1. Pausa nativa de renderizacao do WebKit (quando suportado)

        self.is_paused = should_pause

        if hasattr(self.webview, 'set_is_paused'):
            self.webview.set_is_paused(should_pause)

        # 2. Suspensao de animacoes e timers JS durante a pausa
        val = "true" if should_pause else "false"
        script = f"""
        (function() {{
            // Wrap requestAnimationFrame on first run to capture callbacks while paused
            if (window._mp_controlled === undefined) {{
                window._mp_raf = window.requestAnimationFrame;
                window._mp_is_paused = false;
                window._mp_pending_callbacks = new Set();
                window._mp_controlled = true;

                window.requestAnimationFrame = function(callback) {{
                    if (window._mp_is_paused) {{
                        window._mp_pending_callbacks.add(callback);
                        return 0;
                    }}
                    return window._mp_raf(callback);
                }};
            }}

            window._mp_is_paused = {val};

            if ({val}) {{
                // PAUSE: Pause CSS animations and media elements
                document.body.style.animationPlayState = 'paused';
                document.querySelectorAll('video, audio').forEach(m => m.pause());
            }} else {{
                // RESUME: Resume CSS animations and media elements
                document.body.style.animationPlayState = 'running';
                document.querySelectorAll('video, audio').forEach(m => m.play());

                // Restart any animation loops captured during the pause state
                const pending = Array.from(window._mp_pending_callbacks);
                window._mp_pending_callbacks.clear();
                pending.forEach(cb => window._mp_raf(cb));
            }}
            
            // Dispatch standard event for custom wallpaper hooks
            window.dispatchEvent(new CustomEvent('wallpaperPause', {{ detail: {val} }}));
        }})();
        """
        self.webview.run_javascript(script, None, None, None)

    def _set_muted(self, should_mute):
        self.webview.set_is_muted(should_mute)

    def _set_volume(self, volume):
        script = f"if(window.updateVolume) {{ updateVolume({volume}); }}"
        GLib.idle_add(self.webview.run_javascript, script, None, None, None)

    def _on_mouse_move(self, data):

        if getattr(self, 'is_paused', False):
            return

        local_x = data.get('local_x', 0)
        local_y = data.get('local_y', 0)
        script = f"if(window.updateMouse) {{ window.updateMouse({local_x}, {local_y}); }}"
        GLib.idle_add(self.webview.run_javascript, script, None, None, None)

    def _on_mouse_click(self, data):

        if getattr(self, 'is_paused', False):
            return

        val = "true" if data.get('clicked') else "false"
        script = f"if(window.updateClick) {{ window.updateClick({val}); }}"
        GLib.idle_add(self.webview.run_javascript, script, None, None, None)

    def _update_system_stats(self, data):
        if getattr(self,'is_paused', False):
            return

        payload = json.dumps(data)
        script = f"if(window.updateStats) {{ window.updateStats({payload}); }}"
        GLib.idle_add(self.webview.run_javascript, script, None, None, None)