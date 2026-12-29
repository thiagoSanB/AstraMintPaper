import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, GdkPixbuf, Gdk, GLib
from pathlib import Path
import math
import cairo

from astramint.core.base import AstraMintPaperPlugin

EXTS_IMG = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")


class ImagePlugin(AstraMintPaperPlugin):
    def __init__(self, engine, settings):
        super().__init__(engine, settings)
        self.area = None
        self.pixbuf = None
        self.filter_name = (settings.get('color_filter') or settings.get('filter') or 'none').lower()
        self.brightness = int(settings.get('brightness', 0))
        self._fundo = None
        self._quadro = None
        self._timer = None
        self._t = 0.0

    @staticmethod
    def get_plugin_info():
        return {
            'display_name': 'Image',
            'description': 'Display a static image wallpaper'
        }

    @staticmethod
    def get_plugin_settings_info():
        return []

    def setup(self):
        image_path = self.settings.get('image_path', '')
        if not image_path:
            print("AstraMintPaper: Falha no ImagePlugin - Nenhum image_path informado.")
            return False

        fp = Path(image_path)
        if not fp.is_file():
            print(f"AstraMintPaper: Falha no ImagePlugin - Arquivo nao encontrado: {fp}")
            return False

        try:
            self.pixbuf = GdkPixbuf.Pixbuf.new_from_file(str(fp.resolve()))
        except Exception as exc:
            print(f"AstraMintPaper: Falha no ImagePlugin - Erro ao carregar imagem: {exc}")
            return False

        self.area = Gtk.DrawingArea()
        self.area.set_hexpand(True)
        self.area.set_vexpand(True)
        self.area.connect('draw', self._on_draw)

        self.engine.container.pack_start(self.area, True, True, 0)
        self.engine.window.show_all()
        self.atualizar_onda()
        return True

    def _aplicar_filtro_cairo(self, cr, w, h):
        fk = (self.filter_name or 'none').lower()

        if fk in ('warm', 'quente', 'sepia'):
            cr.save()
            cr.set_operator(cairo.Operator.SOFT_LIGHT)
            cr.set_source_rgba(1.0, 0.52, 0.12, 0.72)
            cr.rectangle(0, 0, w, h)
            cr.fill()
            cr.set_operator(cairo.Operator.OVERLAY)
            cr.set_source_rgba(1.0, 0.62, 0.22, 0.28)
            cr.rectangle(0, 0, w, h)
            cr.fill()
            cr.restore()
        elif fk in ('cold', 'cool', 'frio'):
            cr.save()
            cr.set_operator(cairo.Operator.SOFT_LIGHT)
            cr.set_source_rgba(0.18, 0.58, 1.0, 0.75)
            cr.rectangle(0, 0, w, h)
            cr.fill()
            cr.set_operator(cairo.Operator.OVERLAY)
            cr.set_source_rgba(0.25, 0.68, 1.0, 0.28)
            cr.rectangle(0, 0, w, h)
            cr.fill()
            cr.restore()
        elif fk in ('bw', 'gray', 'grey', 'grayscale', 'pb'):
            cr.save()
            cr.set_operator(cairo.Operator.HSL_SATURATION)
            cr.set_source_rgba(0.0, 0.0, 0.0, 1.0)
            cr.rectangle(0, 0, w, h)
            cr.fill()
            cr.restore()
        elif fk in ('invert', 'inverter', 'negative'):
            cr.save()
            cr.set_operator(cairo.Operator.DIFFERENCE)
            cr.set_source_rgb(1.0, 1.0, 1.0)
            cr.rectangle(0, 0, w, h)
            cr.fill()
            cr.restore()

        if self.brightness != 0:
            alpha = min(0.85, abs(self.brightness) / 100.0)
            cr.save()
            if self.brightness > 0:
                cr.set_source_rgba(1.0, 1.0, 1.0, alpha * 0.6)
            else:
                cr.set_source_rgba(0.0, 0.0, 0.0, alpha * 0.8)
            cr.rectangle(0, 0, w, h)
            cr.fill()
            cr.restore()

    def _on_draw(self, widget, cr):
        if not self.pixbuf:
            return False

        alloc = widget.get_allocation()
        w = max(1, alloc.width)
        h = max(1, alloc.height)

        if getattr(self.engine, 'onda', 0.0) > 0:
            self._desenhar_onda(cr, w, h)
        else:
            self._pintar(cr, w, h)
        return False

    def _pintar(self, cr, w, h):
        """Imagem preenchendo a tela, com filtro e brilho."""
        pw = self.pixbuf.get_width()
        ph = self.pixbuf.get_height()
        scale = max(w / pw, h / ph)
        dw = max(1, int(pw * scale))
        dh = max(1, int(ph * scale))
        dx = (w - dw) / 2.0
        dy = (h - dh) / 2.0

        scaled = self.pixbuf.scale_simple(dw, dh, GdkPixbuf.InterpType.BILINEAR)
        cr.save()
        cr.rectangle(0, 0, w, h)
        cr.clip()
        Gdk.cairo_set_source_pixbuf(cr, scaled, dx, dy)
        cr.paint()                        # linhas do meio sem mudança
        self._aplicar_filtro_cairo(cr, w, h)
        cr.restore()

    def atualizar_onda(self):
        ativa = self.area is not None and getattr(self.engine, 'onda', 0.0) > 0
        if ativa and not self._timer:
            self._timer = GLib.timeout_add(33, self._passo)
        elif not ativa and self._timer:
            GLib.source_remove(self._timer)
            self._timer = None
            self._fundo = None
        if self.area:
            self.area.queue_draw()

    def _passo(self):
        self._t += 0.033
        self.area.queue_draw()
        return True

    def _desenhar_onda(self, cr, w, h):
        f = self._fundo
        if f is None or (f.get_width(), f.get_height()) != (w, h):
            self._fundo = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
            self._pintar(cairo.Context(self._fundo), w, h)
            self._quadro = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)

        ctx = cairo.Context(self._quadro)
        ctx.set_operator(cairo.OPERATOR_SOURCE)
        pat = cairo.SurfacePattern(self._fundo)
        pat.set_filter(cairo.FILTER_BILINEAR)
        pat.set_extend(cairo.EXTEND_PAD)
        forca = self.engine.onda
        for y in range(0, h, 8):
            centro = y + 4.0
            fase = self._t * 2.2 + (centro / h) * 14.0
            dy = math.sin(fase) * (h * 0.012 * forca)
            inv = 1.0 / (1.0 + 0.07 * forca * math.sin(fase * 0.8 + 1.3))
            pat.set_matrix(cairo.Matrix(
                inv, 0, 0, inv,
                (w / 2.0) * (1.0 - inv), centro * (1.0 - inv) - dy))
            ctx.set_source(pat)
            ctx.rectangle(0, y, w, 8)
            ctx.fill()

        cr.set_source_surface(self._quadro, 0, 0)
        cr.paint()

    def handle_event(self, event_type, data):
        data = data or {}
        if event_type in ('SET_FILTER', 'SET_BRIGHTNESS'):
            self._fundo = None
        if event_type == 'SET_FILTER':
            self.filter_name = (data.get('filter') or 'none').lower()
            if self.area:
                self.area.queue_draw()
        elif event_type == 'SET_BRIGHTNESS':
            self.brightness = int(data.get('brightness', 0))
            if self.area:
                self.area.queue_draw()

    def teardown(self):
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = None
        if self.area:
            self.area.destroy()
            self.area = None
        self.pixbuf = None
