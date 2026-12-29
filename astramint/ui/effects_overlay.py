import math, random, time

import gi
import cairo
from astramint.core.window import HAS_LAYER_SHELL
if HAS_LAYER_SHELL:
    from gi.repository import GtkLayerShell
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, GLib, Gdk, GdkPixbuf


EFFECT_KEYS = ("none", "emitter", "wave", "fire", "snow", "snow_reverse")
WAVE_ESCALA = 1.0
EXTS_EFEITO = (".png", ".jpg", ".jpeg", ".webp", ".bmp")


def _rand(a, b):
    return a + random.random() * (b - a)


class _Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "size", "hue", "kind")

    def __init__(self, kind, x, y, vx, vy, life, size, hue=0.0):
        self.kind = kind
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.life = life
        self.max_life = life
        self.size = size
        self.hue = hue


class _System:
    """Sistema de particulas local a um monitor. Todas as coordenadas sao locais."""

    def __init__(self, effect, w, h, emitter_point=None):
        self.effect = effect
        self.w, self.h = w, h
        self.particles = []
        self.t = 0.0
        self.intensity = 1.0
        # Ponto do emissor: (x, y) local. Padrao: centro do monitor.
        self.emitter_point = list(emitter_point) if emitter_point else [w / 2.0, h / 2.0]
        self.spawn_accum = 0.0

    def _spawn_rate(self):
        return {
            "emitter": 90.0,
            "fire": 140.0,
            "snow": 60.0,
            "snow_reverse": 60.0,
        }.get(self.effect, 0.0) * self.intensity

    def _spawn(self):
        effect, w, h = self.effect, self.w, self.h
        if effect == "emitter":
            ex, ey = self.emitter_point
            ang = _rand(0.0, 2.0 * math.pi)
            spd = _rand(150.0, 500.0)
            self.particles.append(_Particle(
                "emitter", ex, ey,
                math.cos(ang) * spd, math.sin(ang) * spd,
                life=_rand(1.5, 3.5), size=_rand(2.0, 5.0),
                hue=_rand(0.5, 0.75),
            ))
        elif effect == "fire":
            self.particles.append(_Particle(
                "fire", _rand(0.0, w), h + _rand(0.0, 8.0),
                _rand(-15.0, 15.0), _rand(-140.0, -60.0),
                life=_rand(1.2, 2.4), size=_rand(3.0, 7.0),
                hue=_rand(0.02, 0.12),
            ))
        elif effect == "snow":
            self.particles.append(_Particle(
                "snow", _rand(-10.0, 0.0), _rand(0.0, h),
                _rand(40.0, 110.0), _rand(-18.0, 18.0),
                life=_rand(4.0, 9.0), size=_rand(1.5, 4.0),
            ))
        elif effect == "snow_reverse":
            self.particles.append(_Particle(
                "snow_reverse", w + _rand(0.0, 10.0), _rand(0.0, h),
                _rand(-110.0, -40.0), _rand(-18.0, 18.0),
                life=_rand(4.0, 9.0), size=_rand(1.5, 4.0),
            ))

    def step(self, dt):
        self.t += dt
        rate = self._spawn_rate()
        if rate:
            self.spawn_accum += rate * dt
            while self.spawn_accum >= 1.0:
                self.spawn_accum -= 1.0
                if len(self.particles) < 900:
                    self._spawn()

        vivos = []
        for p in self.particles:
            p.life -= dt
            if p.life <= 0.0:
                continue
            if p.kind == "snow" or p.kind == "snow_reverse":
                # Deriva vertical suave em onda
                p.x += p.vx * dt
                p.y += p.vy * dt + math.sin(self.t * 2.0 + p.x * 0.02) * 12.0 * dt
            elif p.kind == "fire":
                p.x += p.vx * dt + math.sin(self.t * 3.0 + p.y * 0.03) * 10.0 * dt
                p.y += p.vy * dt
                p.vx *= (1.0 - 0.4 * dt)
            else:  # emitter
                p.x += p.vx * dt
                p.y += p.vy * dt
                p.vx *= (1.0 - 0.3 * dt)
                p.vy *= (1.0 - 0.3 * dt)
            if -20.0 <= p.x <= self.w + 20.0 and -20.0 <= p.y <= self.h + 20.0:
                vivos.append(p)
        self.particles = vivos

    def draw(self, cr):
        for p in self.particles:  # noqa: SIM110
            frac = p.life / p.max_life
            alpha = max(0.0, min(1.0, frac))
            if p.kind == "snow" or p.kind == "snow_reverse":
                cr.set_source_rgba(1.0, 1.0, 1.0, 0.85 * alpha)
            elif p.kind == "fire":
                # Amarelo -> laranja -> vermelho conforme envelhece
                r, g = 1.0, 0.35 + 0.6 * frac
                b = 0.05
                cr.set_source_rgba(r, g, b, 0.8 * alpha)
            else:
                cr.set_source_rgba(0.45, 0.75, 1.0, 0.9 * alpha)
            cr.arc(p.x, p.y, max(0.5, p.size * (0.4 + 0.6 * frac)), 0.0, 2.0 * math.pi)
            cr.fill()

class EffectsOverlay(Gtk.Window):
    """Janela transparente por monitor que desenha o efeito escolhido.

    Em modo 'emitter' ela aceita clique para escolher o ponto de origem;
    nos demais modos o clique atravessa a janela (input region vazia). """

    instances = []
    editor_aberto = False

    @classmethod
    def set_editor_aberto(cls, aberto):
        cls.editor_aberto = aberto
        for ov in cls.instances:
            ov._aplicar_input_mode()
            ov.darea.queue_draw()

    def __init__(self, mon):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.mon_id = mon.get("id")
        geo = mon.get("geometry", {})
        self.gx = int(geo.get("x", 0))
        self.gy = int(geo.get("y", 0))
        self.w = max(1, int(geo.get("w", 800)))
        self.h = max(1, int(geo.get("h", 600)))
        self._wave_pixbuf = None        # captura do fundo para o efeito "wave"
        self._wave_surf = None          # fundo reduzido
        self._wave_buf = None           # quadro distorcido, reutilizado
        self._wave_base = None
        self.filtro, self.brilho, self.arquivo = "none", 0, ""
        self.on_point_selected = None   # callback(x_local, y_local)

        self.set_title("AstraMintPaperFX")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_accept_focus(False)
        self.set_keep_below(True)
        self.set_type_hint(Gdk.WindowTypeHint.DOCK)
        self.set_default_size(self.w, self.h)
        try:
            self.stick()
        except Exception:
            pass

        if HAS_LAYER_SHELL:
            GtkLayerShell.init_for_window(self)
            GtkLayerShell.set_layer(self, GtkLayerShell.Layer.BOTTOM)
            GtkLayerShell.set_exclusive_zone(self, -1)
            for edge in (
                GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM,
                GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT
            ):
                GtkLayerShell.set_anchor(self, edge, True)
            display = Gdk.Display.get_default()
            if self.mon_id < display.get_n_monitors():
                GtkLayerShell.set_monitor(self, display.get_monitor(self.mon_id))

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual:
            self.set_visual(visual)
        self.set_app_paintable(True)

        self.darea = Gtk.DrawingArea()
        self.add(self.darea)
        self.darea.connect("draw", self._on_draw)

        self.effect = "none"
        self.system = _System("none", self.w, self.h)
        self._last_ts = None
        self._tick_id = None
        self.fps = 30

        self.connect("button-press-event", self._on_click)
        self.darea.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        EffectsOverlay.instances.append(self)

    # ---------- geometria / posicionamento ----------

    def move_to(self, mon):
        geo = mon.get("geometry", {})
        self.move(int(geo.get("x", 0)), int(geo.get("y", 0)))

    # ---------- entrada ----------

    def _set_input_mode(self, clickable):
        window = self.get_window()
        if not window:
            return
        if clickable:
            region = cairo.Region(
                cairo.RectangleInt(0, 0, self.w, self.h)
            ) 
            window.input_shape_combine_region(region, 0, 0)
        else:
            window.input_shape_combine_region(cairo.Region(), 0, 0)

    def _on_click(self, _w, ev):
        if self.effect != "emitter":
            return False
        self.system.emitter_point = [ev.x, ev.y]
        if self.on_point_selected:
            self.on_point_selected(self.mon_id, int(ev.x), int(ev.y))
        return True

    # ---------- efeito ----------

    def set_effect(self, effect, emitter_point=None, fps=30):
        self.effect = effect if effect in EFFECT_KEYS else "none"
        self.fps = max(10, min(60, int(fps)))
        self.system = _System(self.effect, self.w, self.h, emitter_point)
        if self.get_window():
            self._aplicar_input_mode()
        if self.effect == "none":
            self.hide()
            self._stop_tick()
            return
        self._wave_pixbuf = None
        self._wave_surf = None
        self._wave_buf = None
        if self.effect == "wave":
            if self.get_visible():
                self._stop_tick()
                self.hide()
                Gdk.Display.get_default().sync()
                while Gtk.events_pending():
                    Gtk.main_iteration()
                time.sleep(0.1)
            self._wave_pixbuf = self._capturar_fundo()
            if self._wave_pixbuf is None:
                print("AstraMintPaperFX [wave]: captura da tela falhou ...")
                self.effect = "none"
                self.system = _System("none", self.w, self.h)
                return
            self.fps = min(self.fps, 30)
            self._wave_base = self._pixbuf_para_surface(self._wave_pixbuf)
            self.atualizar_cores()
            bw, bh = self._wave_surf.get_width(), self._wave_surf.get_height()
            self._wave_buf = cairo.ImageSurface(cairo.FORMAT_RGB24, bw, bh)

        onda = self.effect == "wave"
        hint = Gdk.WindowTypeHint.DESKTOP if onda else Gdk.WindowTypeHint.DOCK
        if not HAS_LAYER_SHELL:
            if self.get_type_hint() != hint:
                self.hide()
                self.unrealize()
                self.set_type_hint(hint)
            self.set_keep_below(not onda)
        self.show_all()
        if onda and not HAS_LAYER_SHELL:
            GLib.timeout_add(300, self._abaixo_dos_icones)
        self._start_tick()
        # A janela so tem Gdk.Window apos ser exibida: aplica o input mode
        # no proximo ciclo do main loop.
        GLib.idle_add(self._aplicar_input_mode)

    def _aplicar_input_mode(self):
        self._set_input_mode(
            self.effect == "emitter" and self.editor_aberto
        )        
        return False

    # ---------- efeito wave (lente d'agua) ----------

    def _pixbuf_para_surface(self, pb):
        """Converte o pixbuf em cairo.ImageSurface UMA vez.
        Gdk.cairo_set_source_pixbuf reconvertendo a cada faixa derruba o
        framerate (centenas de conversoes de tela inteira por frame)."""
        bw = max(1, int(self.w * WAVE_ESCALA))
        bh = max(1, int(self.h * WAVE_ESCALA))
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, bw, bh)
        ctx = cairo.Context(surf)
        ctx.scale(bw / pb.get_width(), bh / pb.get_height())
        Gdk.cairo_set_source_pixbuf(ctx, pb, 0, 0)
        ctx.paint()
        return surf

    def _capturar_fundo(self):
        """Carrega a imagem original e recorta para preencher o monitor."""
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file(self.arquivo).apply_embedded_orientation()
            s = max(self.w / pb.get_width(), self.h / pb.get_height())
            sw = math.ceil(pb.get_width() * s)
            sh = math.ceil(pb.get_height() * s)
            pb = pb.scale_simple(sw, sh, GdkPixbuf.InterpType.BILINEAR)
            return pb.new_subpixbuf((sw - self.w) // 2, (sh - self.h) // 2, self.w, self.h)
        except Exception as e:
            print(f"AstraMintPaperFX [wave]: erro ao carregar imagem: {e}")
            return None

    def _draw_wave_water(self, cr):

        src, buf = self._wave_surf, self._wave_buf
        if src is None or buf is None:
            return
        t = self.system.t
        bw, bh = buf.get_width(), buf.get_height()

        ctx = cairo.Context(buf)
        ctx.set_operator(cairo.OPERATOR_SOURCE)
        pat = cairo.SurfacePattern(src)
        pat.set_filter(cairo.FILTER_BILINEAR)
        pat.set_extend(cairo.EXTEND_PAD)
        faixa = max(1, int(8 * WAVE_ESCALA))
        for y in range(0, bh, faixa):
            centro = y + faixa / 2.0
            fase = t * 2.2 + (centro / bh) * 14.0
            dy = math.sin(fase) * (bh * 0.012 * self.system.intensity)
            inv = 1.0 / (1.0 + 0.07 * self.system.intensity * math.sin(fase * 0.8 + 1.3))                    
        
            pat.set_matrix(cairo.Matrix(
                inv, 0, 0, inv,
                (bw / 2.0) * (1.0 - inv), centro * (1.0 - inv) - dy))
            ctx.set_source(pat)
            ctx.rectangle(0, y, bw, faixa)
            ctx.fill()

        cr.scale(self.w / bw, self.h / bh)
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_surface(buf, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_FAST)
        cr.paint()

    def _abaixo_dos_icones(self):
        eu = self.get_window()
        if not eu or self.effect != "wave":
            return False
        nossas = Gtk.Window.list_toplevels()
        minhas = [j.get_window() for j in nossas]
        icones = [w for w in Gdk.Screen.get_default().get_window_stack() or []
                  if w not in minhas and w.get_type_hint() == Gdk.WindowTypeHint.DESKTOP]
        # Sem janela de icones visivel (XWayland), o efeito fica onde esta
        if icones:
            eu.lower()
            for j in nossas:
                if j.get_title() == "AstraMintPaper-Canvas" and j.get_window():
                    j.get_window().lower()
        Gdk.Display.get_default().flush()
        return False

    def atualizar_cores(self):
        base = self._wave_base
        if base is None:
            return
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, base.get_width(), base.get_height())
        cr = cairo.Context(surf)
        cr.set_source_surface(base, 0, 0)
        cr.paint()
        if self.filtro == "bw":
            cr.set_operator(cairo.OPERATOR_HSL_SATURATION)
            cr.set_source_rgb(0.5, 0.5, 0.5)
            cr.paint()
        elif self.filtro == "invert":
            cr.set_operator(cairo.OPERATOR_DIFFERENCE)
            cr.set_source_rgb(1.0, 1.0, 1.0)
            cr.paint()
        elif self.filtro in ("warm", "cold"):
            r, g, b = (1.0, 0.55, 0.0) if self.filtro == "warm" else (0.0, 0.45, 1.0)
            cr.set_source_rgba(r, g, b, 0.18)
            cr.paint()
        if self.brilho:
            cr.set_operator(cairo.OPERATOR_OVER)
            v = 1.0 if self.brilho > 0 else 0.0
            cr.set_source_rgba(v, v, v, abs(self.brilho) / 100.0)
            cr.paint()
        self._wave_surf = surf

    # ---------- loop ----------

    def _start_tick(self):
        self._stop_tick()
        self._last_ts = None
        self._tick_id = GLib.timeout_add(int(1000 / self.fps), self._tick)

    def _stop_tick(self):
        if self._tick_id:
            GLib.source_remove(self._tick_id)
            self._tick_id = None

    def _tick(self):
        import time
        now = time.monotonic()
        if self._last_ts is None:
            self._last_ts = now
        dt = min(0.1, now - self._last_ts)
        self._last_ts = now
        self.system.step(dt)
        self.darea.queue_draw()
        return True

    # ---------- desenho ----------

    def _on_draw(self, _da, cr):
        if self.effect == "wave":
            self._draw_wave_water(cr)
            return False
        # Fundo totalmente transparente
        cr.set_source_rgba(0.0, 0.0, 0.0, 0.0)
        cr.set_operator(1)  # OVER
        cr.paint()
        self.system.draw(cr)
        # Dica visual do emissor: ponto escolhido
        if self.effect == "emitter" and self.editor_aberto:
            ex, ey = self.system.emitter_point
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.35)
            cr.arc(ex, ey, 6.0, 0.0, 2.0 * math.pi)
            cr.stroke()
        return False


class EffectsManager:
    """Cria/atualiza um overlay por monitor e aplica o efeito global."""

    @classmethod
    def apply(cls, config, engines):
        effect = config.get("global_effect", "none")
        if effect not in EFFECT_KEYS:
            effect = "none"
        points = config.get("effect_points", {}) or {}
        fps = int(config.get("global_fps", 30))

        mons = [e.mon for e in engines]
        existentes = {o.mon_id: o for o in EffectsOverlay.instances}

        # Remove overlays de monitores que nao existem mais
        ids = {m.get("id") for m in mons}
        for mid, ov in list(existentes.items()):
            if mid not in ids:
                ov._stop_tick()
                ov.destroy()
                EffectsOverlay.instances.remove(ov)

        for mon in mons:
            mid = mon.get("id")
            geo = mon.get("geometry", {})
            ov = existentes.get(mid)
            if ov is None:
                ov = EffectsOverlay(mon)
            ov.gx = int(geo.get("x", ov.gx))
            ov.gy = int(geo.get("y", ov.gy))
            ov.w = max(1, int(geo.get("w", ov.w)))
            ov.h = max(1, int(geo.get("h", ov.h)))
            ov.resize(ov.w, ov.h)
            ov.move_to(mon)

            pt = points.get(str(mid)) or points.get(mid)
            ov.arquivo = mon.get("active_preset_path", "")
            eh_imagem = ov.arquivo.lower().endswith(EXTS_EFEITO)
            ov.filtro = config.get("global_filter", "none")
            ov.brilho = config.get("global_brightness", 0)
            usa_overlay = eh_imagem and effect != "wave"
            ov.set_effect(effect if usa_overlay else "none", pt, fps)
            ov.system.intensity = config.get("effect_intensity", 100) / 100.0
            if effect == "emitter":
                ov.on_point_selected = cls._make_point_callback(config)
                # No modo emissor a janela precisa de foco de clique
                ov.set_accept_focus(False)

        cls._engines = list(engines)
        cls._atualizar_onda(effect, config.get("effect_intensity", 100))
        return EffectsOverlay.instances

    _engines = []

    @classmethod
    def _atualizar_onda(cls, effect, valor):
        for e in cls._engines:
            e.onda = valor / 100.0 if effect == "wave" else 0.0
            plugin = getattr(e, "plugin", None)
            if hasattr(plugin, "atualizar_onda"):
                plugin.atualizar_onda()

    @staticmethod
    def _make_point_callback(config):
        def cb(mon_id, x, y):
            points = config.setdefault("effect_points", {})
            points[str(mon_id)] = [x, y]
        return cb

    @classmethod
    def teardown(cls):
        for ov in list(EffectsOverlay.instances):
            ov._stop_tick()
            ov.destroy()
        EffectsOverlay.instances.clear()

    @staticmethod
    def set_intensity(valor):
        for ov in EffectsOverlay.instances:
            ov.system.intensity = valor / 100.0
        for e in EffectsManager._engines:
            if getattr(e, "onda", 0.0) > 0:
                e.onda = valor / 100.0

    @staticmethod
    def set_colors(config):
        for ov in EffectsOverlay.instances:
            ov.filtro = config.get("global_filter", "none")
            ov.brilho = config.get("global_brightness", 0)
            ov.atualizar_cores()


if __name__ == "__main__":
    # Modo de teste independente:
    #   python3 -m astramint.ui.effects_overlay snow
    #   python3 -m astramint.ui.effects_overlay fire
    #   python3 -m astramint.ui.effects_overlay emitter
    #   python3 -m astramint.ui.effects_overlay wave
    #   python3 -m astramint.ui.effects_overlay snow_reverse
    import sys
    efeito = sys.argv[1] if len(sys.argv) > 1 else "snow"
    mon = {"id": 0, "geometry": {"x": 0, "y": 0, "w": 800, "h": 600}}
    ov = EffectsOverlay(mon)
    ov.set_effect(efeito, None, 60)
    ov.connect("delete-event", Gtk.main_quit)
    GLib.timeout_add_seconds(20, Gtk.main_quit)  # encerra sozinho em 20s
    print(f"Teste do efeito '{efeito}' por 20s... (feche a janela para sair)")
    Gtk.main()
    print("Teste concluido sem erros.")