import copy
import json
import time
import cairo
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GLib

from astramint.core.clock_overlay import draw_clock
from astramint.core.display import CONFIG_FILE

PAD = 18     # folga entre o relógio e a borda de edição
HANDLE = 18  # quadrado de redimensionar, no canto inferior direito


def extents(clock):
    """Área ocupada pelo relógio, medida a partir da posição de âncora."""
    surface = cairo.RecordingSurface(cairo.CONTENT_COLOR_ALPHA, None)
    draw_clock(cairo.Context(surface), dict(clock, anchor={"x": 0, "y": 0}), 0, 0)
    return surface.ink_extents()


def box(engine):
    """Retângulo da moldura em coordenadas da tela inteira."""
    clock, geo = engine.mon["clock"], engine.mon["geometry"]
    x, y, w, h = extents(clock)
    return (int(geo["x"] + clock["anchor"]["x"] * geo["w"] + x - PAD),
            int(geo["y"] + clock["anchor"]["y"] * geo["h"] + y - PAD),
            int(w + 2 * PAD), int(h + 2 * PAD))


def hitboxes(clock):
    surface = cairo.RecordingSurface(cairo.CONTENT_COLOR_ALPHA, None)
    return draw_clock(cairo.Context(surface), dict(clock, anchor={"x": 0, "y": 0}), 0, 0)


SNAP = 6  # distância em px para o ímã agir


def snap(boxes, part, dx, dy):
    """Ajusta o deslocamento para alinhar com outro texto e devolve as guias."""
    def pontos(b, ox=0, oy=0):
        x, y, w, h, base = b
        return ([x + ox, x + ox + w / 2, x + ox + w],
                [y + oy, y + oy + h / 2, y + oy + h, y + oy + base])

    meus_x, meus_y = pontos(boxes[part], dx, dy)
    outros = [pontos(b) for p, b in boxes.items() if p != part]
    guias = []
    # horizontal: qualquer borda ou centro; vertical: mesmo tipo (topo, meio, fundo, base)
    perto_x = [(o - m, o) for xs, _ in outros for m in meus_x for o in xs if abs(o - m) <= SNAP]
    perto_y = [(o - m, o) for _, ys in outros for m, o in zip(meus_y, ys) if abs(o - m) <= SNAP]
    if perto_x:
        ajuste, linha = min(perto_x, key=lambda c: abs(c[0]))
        dx += ajuste
        guias.append(("x", linha))
    if perto_y:
        ajuste, linha = min(perto_y, key=lambda c: abs(c[0]))
        dy += ajuste
        guias.append(("y", linha))
    return dx, dy, guias


def keep_inside(engine):
    x, y, w, h = box(engine)
    geo, anchor = engine.mon["geometry"], engine.mon["clock"]["anchor"]
    nx = max(geo["x"], min(x, geo["x"] + geo["w"] - w))
    ny = max(geo["y"], min(y, geo["y"] + geo["h"] - h))
    anchor["x"] += (nx - x) / geo["w"]
    anchor["y"] += (ny - y) / geo["h"]


class EditFrame(Gtk.Window):
    """Moldura temporária, acima de tudo, para arrastar e redimensionar."""

    def __init__(self, owner):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.owner, self.drag, self.guides = owner, None, []
        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)
        self.set_app_paintable(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                        | Gdk.EventMask.BUTTON1_MOTION_MASK | Gdk.EventMask.SCROLL_MASK)
        self.connect("draw", self._on_draw)
        self.connect("scroll-event", self._scroll)
        self.connect("button-press-event", self._press)
        self.connect("motion-notify-event", self._motion)
        self.connect("button-release-event", self._release)
        self._place()
        self.show()

    def _place(self):
        x, y, w, h = box(self.owner.engine)
        self.move(x, y)
        self.resize(w, h)
        self.queue_draw()

    def _on_draw(self, _widget, cr):
        clock = self.owner.engine.mon["clock"]
        x, y, w, h = extents(clock)
        cr.set_operator(cairo.Operator.SOURCE)
        cr.set_source_rgba(0, 0, 0, 0.25)
        cr.paint()
        cr.set_operator(cairo.Operator.OVER)
        width, height = self.get_size()
        cr.set_source_rgb(1, 1, 1)
        cr.set_line_width(2)
        cr.rectangle(1, 1, width - 2, height - 2)
        cr.stroke()
        cr.rectangle(width - HANDLE, height - HANDLE, HANDLE, HANDLE)
        cr.fill()
        cr.translate(PAD - x, PAD - y)
        draw_clock(cr, dict(clock, anchor={"x": 0, "y": 0}), 0, 0)
        cr.set_source_rgb(1.0, 0.8, 0.0)
        cr.set_line_width(1)
        for eixo, valor in self.guides:
            if eixo == "x":
                cr.move_to(valor, y - PAD)
                cr.line_to(valor, y + h + PAD)
            else:
                cr.move_to(x - PAD, valor)
                cr.line_to(x + w + PAD, valor)
            cr.stroke()
        return True

    def _scroll(self, _widget, event):
        """Roda: 1 px na vertical. Com Shift: 1 px na horizontal."""
        passos = {Gdk.ScrollDirection.UP: -1, Gdk.ScrollDirection.LEFT: -1,
                  Gdk.ScrollDirection.DOWN: 1, Gdk.ScrollDirection.RIGHT: 1}
        passo = passos.get(event.direction)
        if not passo:
            return True
        lado = event.direction in (Gdk.ScrollDirection.LEFT, Gdk.ScrollDirection.RIGHT)
        eixo = "x" if lado or event.state & Gdk.ModifierType.SHIFT_MASK else "y"
        clock, geo = self.owner.engine.mon["clock"], self.owner.engine.mon["geometry"]
        ex, ey, _, _ = extents(clock)
        px, py = event.x - PAD + ex, event.y - PAD + ey
        part = next((p for p, (x, y, w, h, _) in hitboxes(clock).items()
                     if x <= px <= x + w and y <= py <= y + h), None)
        if part:
            off = clock["elements"][part].setdefault("offset", {"x": 0, "y": 0})
            off[eixo] += passo
        else:
            clock["anchor"][eixo] += passo / geo["w" if eixo == "x" else "h"]
        keep_inside(self.owner.engine)
        self._place()
        self.owner.notify(part)
        return True

    def _press(self, _widget, event):
        clock = self.owner.engine.mon["clock"]
        if event.button == 3:  # botão direito: elementos voltam ao lugar
            for el in clock["elements"].values():
                el.pop("offset", None)
            self._place()
            return True
        if event.type == Gdk.EventType._2BUTTON_PRESS:  # duplo clique: concluir
            self.owner.finish()
            return True
        width, height = self.get_size()
        ex, ey, _, _ = extents(clock)
        px, py = event.x - PAD + ex, event.y - PAD + ey
        part = next((p for p, (x, y, w, h, _) in hitboxes(clock).items()
                     if x <= px <= x + w and y <= py <= y + h), None)
        if event.x >= width - HANDLE and event.y >= height - HANDLE:
            part = "resize"
        self.drag = (part, event.x_root, event.y_root, copy.deepcopy(clock), width)
        self.owner.notify(None if part == "resize" else part)
        return True

    def _motion(self, _widget, event):
        if not self.drag:
            return True
        part, x0, y0, start, width = self.drag
        dx, dy = event.x_root - x0, event.y_root - y0
        clock, geo = self.owner.engine.mon["clock"], self.owner.engine.mon["geometry"]
        if part == "resize":
            factor = min(4.0, max(0.25, (width + dx) / width))
            for name, el in clock["elements"].items():
                old = start["elements"][name]
                el["size"] = max(8, round(old["size"] * start["scale"] * factor))
                if "offset" in old:
                    el["offset"] = {k: v * factor for k, v in old["offset"].items()}
            clock["scale"] = 1.0
        elif part:  # um elemento, até 200 px do lugar original
            old = start["elements"][part].get("offset", {})
            self.guides = []
            if not event.state & Gdk.ModifierType.CONTROL_MASK:  # Ctrl desliga o ímã
                dx, dy, self.guides = snap(hitboxes(start), part, dx, dy)
            clock["elements"][part]["offset"] = {
                "x": min(200, max(-200, old.get("x", 0) + dx)),
                "y": min(200, max(-200, old.get("y", 0) + dy))}
        else:  # área vazia: move o conjunto
            clock["anchor"] = {"x": start["anchor"]["x"] + dx / geo["w"],
                               "y": start["anchor"]["y"] + dy / geo["h"]}
        self._place()
        self.owner.notify()
        return True

    def _release(self, _widget, _event):
        if self.drag:
            if self.drag[0] is None:
                self.owner.change_monitor()
            keep_inside(self.owner.engine)
            self._place()
            self.owner.notify()
        self.drag, self.guides = None, []
        self.queue_draw()
        return True


class ClockWindow(Gtk.Window):
    """Camada transparente, do tamanho do monitor, onde o relógio é desenhado."""

    instances = []  # uma por monitor, para a troca entre telas
    listeners = {}  # painéis do editor, por monitor

    def notify(self, part=None, final=False):
        for idx, callback in list(ClockWindow.listeners.items()):
            callback(part if idx == self.engine.mon["id"] else None, final)

    def __init__(self, engine):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.engine = engine
        self.frame = None
        self.pressed, self.last_click = False, 0.0
        ClockWindow.instances.append(self)

        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)
        self.set_app_paintable(True)
        self.set_title("AstraMintPaper-Clock")
        self.set_decorated(False)
        self.set_accept_focus(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_type_hint(Gdk.WindowTypeHint.DESKTOP)
        self.set_keep_below(True)
        self.stick()

        self.connect("draw", self._on_draw)
        GLib.timeout_add_seconds(1, self._tick)
        GLib.timeout_add(40, self._watch_mouse)

    def refresh(self):
        clock = self.engine.mon.get("clock") or {}
        if self.engine.is_wayland or not clock.get("enabled"):
            self.hide()
            return False
        if not self.get_visible():
            geo = self.engine.mon["geometry"]
            self.move(geo["x"], geo["y"])
            self.resize(geo["w"], geo["h"])
            self.show()
            self.input_shape_combine_region(cairo.Region())
            GLib.timeout_add(300, self._below_icons)
        if not self.frame:
            keep_inside(self.engine)
        self.queue_draw()
        return False

    def _below_icons(self):
        if self.get_window():
            self.engine._place_below_desktop_icons(hex(self.get_window().get_xid()))
        return False

    def _watch_mouse(self):
        """Os ícones cobrem o relógio, então observamos o mouse para achar o duplo clique."""
        screen = self.get_screen()
        pointer = screen.get_display().get_default_seat().get_pointer()
        _, x, y, mask = screen.get_root_window().get_device_position(pointer)
        pressed = bool(mask & Gdk.ModifierType.BUTTON1_MASK)
        new_click, self.pressed = pressed and not self.pressed, pressed
        if not new_click or self.frame or not self.get_visible():
            return True
        bx, by, bw, bh = box(self.engine)
        if not (bx <= x <= bx + bw and by <= y <= by + bh):
            return True
        active = screen.get_active_window()  # ignora cliques em outros programas
        if active and active.get_type_hint() != Gdk.WindowTypeHint.DESKTOP:
            return True
        now = time.monotonic()
        if now - self.last_click < 0.5:
            self.frame = EditFrame(self)
            self.queue_draw()
            self.last_click = 0.0
        else:
            self.last_click = now
        return True

    def change_monitor(self):
        """Se a moldura foi solta em outra tela, troca os relógios entre as duas."""
        fx, fy = self.frame.get_position()
        fw, fh = self.frame.get_size()
        cx, cy = fx + fw / 2, fy + fh / 2
        for other in ClockWindow.instances:
            g = other.engine.mon["geometry"]
            if other is self or not (g["x"] <= cx < g["x"] + g["w"] and g["y"] <= cy < g["y"] + g["h"]):
                continue
            mine, theirs = self.engine.mon["clock"], other.engine.mon["clock"]
            x, y, _, _ = extents(mine)
            mine["anchor"] = {"x": (fx + PAD - x - g["x"]) / g["w"], "y": (fy + PAD - y - g["y"]) / g["h"]}
            self.engine.mon["clock"], other.engine.mon["clock"] = theirs, mine
            frame, self.frame = self.frame, None
            other.frame, frame.owner = frame, other
            self.refresh()
            other.refresh()
            self.notify()
            break

    def cancel(self):
        """Fecha a moldura sem gravar."""
        if self.frame:
            self.frame.destroy()
            self.frame = None

    def finish(self):
        """Fecha a moldura e grava posição e tamanho no config.json."""
        self.frame.destroy()
        self.frame = None
        self.queue_draw()
        self.notify(final=True)
        if any(j.get_title() == "AstraMintPaper" and j.get_visible() for j in Gtk.Window.list_toplevels()):
            return
        config = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        clocks = {w.engine.mon["id"]: w.engine.mon["clock"] for w in ClockWindow.instances}
        for mon in config.get("monitors", []):
            if mon.get("id") in clocks:
                mon["clock"] = clocks[mon["id"]]
        CONFIG_FILE.write_text(json.dumps(config, indent=4, ensure_ascii=False), encoding="utf-8")

    def _tick(self):
        if self.get_visible():
            self.queue_draw()
        return True

    def _on_draw(self, _widget, cr):
        cr.save()
        cr.set_operator(cairo.Operator.SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.restore()
        if self.frame:  # durante a edição, quem desenha é a moldura
            return True
        alloc = self.get_allocation()
        draw_clock(cr, self.engine.mon["clock"], alloc.width, alloc.height)
        return True
