import os, copy, json, subprocess, hashlib, tempfile, time, gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Pango, GdkPixbuf, GLib, Gdk
from pathlib import Path
from astramint.ui.i18n import TEXTS, FILTERS

VIDEOS_DIR = Path(__file__).resolve().parents[2] / "videos"
EXTS = (".mp4", ".webm", ".mkv", ".avi", ".mov", ".html")

_css_provider = Gtk.CssProvider()
_css_provider.load_from_data(b"""
window.tema-escuro,
window.tema-escuro label,
window.tema-misto,
window.tema-misto label {
    color: #ffffff;
}
window.tema-claro,
window.tema-claro label {
    color: #0d1b2a;
}
window.tema-escuro entry.seletor-atual,
window.tema-misto entry.seletor-atual {
    color: #ffffff;
    font-weight: normal;
}
window.tema-claro entry.seletor-atual {
    color: #0d1b2a;
    font-weight: normal;
}
entry.seletor-atual:hover {
    opacity: 0.65;
    border-color: alpha(@theme_fg_color, 0.45);
}
entry.seletor-entry {
    padding-top: 0px;
    padding-bottom: 0px;
    border-right: none;
    min-height: 34px;
    outline-style: none;
}
entry.seletor-entry undershoot.right,
entry.seletor-entry undershoot.left {
    background-image: none;
    background-color: transparent;
}
button.thumb-btn {
    padding: 0px;
    border-left: none;
    margin: 0px;
    min-height: 34px;
    min-width: 54px;
    outline-style: none;
}
button.item-video {
    padding: 1px 2px 1px 8px;
    min-height: 26px;
}
window.tema-claro headerbar.cabecalho-nativo,
window.tema-misto headerbar.cabecalho-nativo {
    background-color: #0f294a;
    background-image: none;
    color: #ffffff;
    border-bottom: 1px solid #091a30;
}
window.tema-escuro headerbar.cabecalho-nativo {
    background-color: #1e1e1e;
    background-image: none;
    color: #ffffff;
    border-bottom: 1px solid #121212;
}
headerbar.cabecalho-nativo .title {
    color: #ffffff;
    font-weight: bold;
}
headerbar.cabecalho-nativo button.btn-refresh-header {
    color: #ffffff;
    background: transparent;
    border: none;
    box-shadow: none;
    padding: 4px 8px;
}
headerbar.cabecalho-nativo button.btn-refresh-header:hover {
    color: #62a0ea;
    background: rgba(255, 255, 255, 0.14);
}
window.tema-escuro button.btn-acao-azul {
    background-color: #3584e4;
    background-image: none;
    color: #ffffff;
    border-color: #1c71d8;
}
window.tema-escuro button.btn-acao-azul:hover {
    background-color: #4a93eb;
}
window.tema-claro button.btn-acao-azul,
window.tema-misto button.btn-acao-azul {
    background-color: #0f294a;
    background-image: none;
    color: #ffffff;
    border-color: #091a30;
}
window.tema-claro button.btn-acao-azul:hover,
window.tema-misto button.btn-acao-azul:hover {
    background-color: #183d6e;
}
button.btn-acao-azul label {
    color: #ffffff;
}
""")
Gtk.StyleContext.add_provider_for_screen(
    Gdk.Screen.get_default(),
    _css_provider,
    Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
)

def _gerar_miniatura(caminho_arquivo, largura=54, altura=34, largura_hover=86, altura_hover=48):
    if not caminho_arquivo:
        return None
    caminho_arquivo = str(caminho_arquivo)
    if not os.path.isfile(caminho_arquivo):
        return None
    ext = os.path.splitext(caminho_arquivo)[1].lower()
    hash_nome = hashlib.sha256(caminho_arquivo.encode()).hexdigest()
    thumb_path = os.path.join(tempfile.gettempdir(), f"astramint_thumb_film_{hash_nome}.jpg")

    bw, bh = 160, 90
    vf_film = (
        f"scale={bw - 16}:{bh}:force_original_aspect_ratio=decrease,"
        f"pad={bw}:{bh}:(ow-iw)/2:(oh-ih)/2:black,"
        f"drawbox=x=2:y=0:w=5:h={bh}:color=black:t=fill,"
        f"drawbox=x={bw - 7}:y=0:w=5:h={bh}:color=black:t=fill,"
        + ",".join(
            f"drawbox=x=3:y={y}:w=3:h=5:color=white@0.85:t=fill,"
            f"drawbox=x={bw - 6}:y={y}:w=3:h=5:color=white@0.85:t=fill"
            for y in range(4, bh - 4, 11)
        )
    )

    if ext in (".mp4", ".mkv", ".webm", ".mov", ".avi"):
        if not os.path.exists(thumb_path):
            try:
                subprocess.run(
                    ["ffmpeg", "-y", "-ss", "00:00:01", "-i", caminho_arquivo,
                     "-vframes", "1", "-vf", vf_film, thumb_path],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                )
            except Exception:
                pass
        alvo = thumb_path if os.path.exists(thumb_path) else None
    else:
        alvo = caminho_arquivo

    if alvo and os.path.exists(alvo):
        try:
            pb_normal = GdkPixbuf.Pixbuf.new_from_file_at_scale(alvo, largura, altura, False)
            pb_hover = GdkPixbuf.Pixbuf.new_from_file_at_scale(alvo, largura_hover, altura_hover, False)
            img = Gtk.Image.new_from_pixbuf(pb_normal)
            return img, pb_normal, pb_hover
        except Exception:
            pass
    return None

class AstraMintPaperEditor(Gtk.Window):

    def _aplicar_tema_adaptativo(self, *_args):
        ctx = self.get_style_context()
        settings = Gtk.Settings.get_default()
        prefer_dark = bool(settings.get_property("gtk-application-prefer-dark-theme")) if settings else False
        theme_name = (settings.get_property("gtk-theme-name") or "").lower() if settings else ""

        for cls in ("tema-escuro", "tema-claro", "tema-misto"):
            ctx.remove_class(cls)

        if "darker" in theme_name or "mixed" in theme_name or "misto" in theme_name:
            ctx.add_class("tema-misto")
        elif prefer_dark or "-dark" in theme_name:
            ctx.add_class("tema-escuro")
        else:
            ctx.add_class("tema-claro")

    def __init__(self, app_ref):
        super().__init__(title="AstraMintPaper")
        self._aplicar_tema_adaptativo()
        if Gtk.Settings.get_default():
            Gtk.Settings.get_default().connect("notify::gtk-theme-name", self._aplicar_tema_adaptativo)
            Gtk.Settings.get_default().connect("notify::gtk-application-prefer-dark-theme", self._aplicar_tema_adaptativo)
        self.app_ref = app_ref
        self.set_default_size(520, 480)
        self.set_border_width(15)

        hb = Gtk.HeaderBar()
        hb.get_style_context().add_class("cabecalho-nativo")
        hb.set_show_close_button(True)
        hb.set_title("AstraMintPaper")
        btn_refresh = Gtk.Button()
        btn_refresh.get_style_context().add_class("btn-refresh-header")
        btn_refresh.set_tooltip_text("Recarregar lista de vídeos e informações do app")
        btn_refresh.add(Gtk.Image.new_from_icon_name("view-refresh-symbolic", Gtk.IconSize.BUTTON))

        def ao_recarregar(_btn):
            self._aplicar_tema_adaptativo()
            for c in self.mbox.get_children():
                self.mbox.remove(c)
                c.destroy()
            if hasattr(self.app_ref, "reload_config"):
                self.app_ref.reload_config()
            self.prepare_session()
            self.mbox.show_all()

        btn_refresh.connect("clicked", ao_recarregar)
        hb.pack_start(btn_refresh)
        self.set_titlebar(hb)
        self.connect("delete-event", self.on_delete_event)
        self._snap, self._filt, self._items = [], "none", []

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self._win_overlay = Gtk.Overlay()
        self._win_overlay.add(box)
        self._zoom_img = Gtk.Image()
        self._zoom_img.set_halign(Gtk.Align.START)
        self._zoom_img.set_valign(Gtk.Align.START)
        self._zoom_img.set_no_show_all(True)
        self._win_overlay.add_overlay(self._zoom_img)
        self._win_overlay.set_overlay_pass_through(self._zoom_img, True)
        self.add(self._win_overlay)
        scr = Gtk.ScrolledWindow()
        scr.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        box.pack_start(scr, True, True, 0)
        self.mbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=15)
        scr.add(self.mbox)

        box.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 2)
        fbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        lf = Gtk.Label(); lf.set_markup(f"<b>{TEXTS['filter_lbl']}</b>")
        fbox.pack_start(lf, False, False, 0)
        self.fcombo = Gtk.ComboBoxText()
        for k, v in FILTERS: self.fcombo.append(k, v)
        self.fcombo.connect("changed", self._on_fchange)
        fbox.pack_start(self.fcombo, True, True, 0)

        # Caixa de FPS na linha superior (ao lado do filtro, acima do brilho)
        fbox.pack_start(Gtk.Label(label=TEXTS["fps"]), False, False, 0)
        self.fps_combo = Gtk.ComboBoxText()
        self.fps_combo.append("60", "60 FPS")
        self.fps_combo.append("30", "30 FPS")
        self.fps_combo.set_active_id(str(self.app_ref.config.get("global_fps", 60)))
        self.fps_combo.connect("changed", self._on_fpschange)
        fbox.pack_start(self.fps_combo, False, False, 0)
        box.pack_start(fbox, False, False, 2)

        # Linha inferior dedicada ao Slider de Brilho com marcacoes graduadas
        b_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        b_box.pack_start(Gtk.Label(label=TEXTS["brightness"]), False, False, 0)
        self.bscale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, -50, 50, 1)
        for val in range(-50, 51, 10):
            lbl_mark = "0" if val == 0 else (str(val) if val in (-50, -20, 20, 50) else None)
            self.bscale.add_mark(val, Gtk.PositionType.BOTTOM, lbl_mark)
        self.bscale.set_value(self.app_ref.config.get("global_brightness", 0))
        self.bscale.connect("value-changed", self._on_bchange)
        b_box.pack_start(self.bscale, True, True, 0)
        box.pack_start(b_box, False, False, 2)

        foot = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        lbl_ver = Gtk.Label()
        lbl_ver.set_markup("<small><span alpha=\"65%\">v1.1.0 • MIT License</span></small>")
        lbl_ver.set_valign(Gtk.Align.CENTER)
        foot.pack_start(lbl_ver, False, False, 0)
        sbtn = Gtk.Button(label=TEXTS["save"])
        sbtn.get_style_context().add_class("btn-acao-azul")
        sbtn.set_size_request(110, 36)
        sbtn.connect("clicked", self.on_save_clicked)
        foot.pack_end(sbtn, False, False, 0)
        box.pack_end(foot, False, False, 0)
        self.prepare_session()

    def prepare_session(self):
        self._snap = copy.deepcopy(self.app_ref.config.get("monitors", []))
        self._filt = self.app_ref.config.get("global_filter", "none")
        self.fcombo.set_active_id(self._filt)
        self.rebuild_ui()

    def _on_fchange(self, c):
        fk = c.get_active_id() or "none"
        self.app_ref.config["global_filter"] = fk
        for e in self.app_ref.engines: e.handle_event("SET_FILTER", {"filter": fk})

    def _on_bchange(self, s):
        raw_val = int(round(s.get_value()))
        # Trava magnetica perto do zero (-4 a +4) para facilitar retornar ao padrao
        if -4 <= raw_val <= 4 and raw_val != 0:
            s.set_value(0)
            return
        bv = 0 if -4 <= raw_val <= 4 else raw_val
        self.app_ref.config["global_brightness"] = bv
        for e in self.app_ref.engines: e.handle_event("SET_BRIGHTNESS", {"brightness": bv})

    def _on_fpschange(self, c):
        fv = int(c.get_active_id() or 60)
        self.app_ref.config["global_fps"] = fv
        for e in self.app_ref.engines: e.handle_event("SET_FPS", {"fps": fv})

    def _has_audio(self, fp):
        if not fp or not os.path.isfile(fp): return False
        if fp.lower().endswith(".html"): return True
        try:
            out = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", fp], encoding="utf-8", stderr=subprocess.DEVNULL, timeout=1.5)
            return bool(out.strip())
        except Exception: return True

    def _sync_audio(self, idx, fp, chk, vol):
        cfg = self.app_ref.config["monitors"][idx]
        if not self._has_audio(fp):
            cfg["is_muted"] = True
            chk.set_active(True); chk.set_sensitive(False); chk.set_tooltip_text(TEXTS["no_audio"])
            vol.set_sensitive(False); vol.set_opacity(0.35)
            self.app_ref.engines[idx].handle_event("SET_MUTED", {"should_mute": True})
        else:
            chk.set_sensitive(True); chk.set_tooltip_text(None)
            m = cfg.get("is_muted", True)
            chk.set_active(m); vol.set_sensitive(not m); vol.set_opacity(0.35 if m else 1.0)

    def rebuild_ui(self):
        for c in self.mbox.get_children(): self.mbox.remove(c)
        self._items.clear()
        VIDEOS_DIR.mkdir(exist_ok=True)
        vids = [str(p.resolve()) for p in sorted(VIDEOS_DIR.iterdir()) if p.is_file() and p.suffix.lower() in EXTS]

        for idx, eng in enumerate(self.app_ref.engines):
            geo = eng.mon.get("geometry", {})
            curr = eng.mon.get("active_preset_path", "")
            cabs = str(Path(curr).resolve()) if curr else ""
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            lbl = Gtk.Label(); lbl.set_markup(f"<b>{TEXTS['screen']} {idx + 1} ({geo.get('w', 0)}x{geo.get('h', 0)})</b>"); lbl.set_halign(Gtk.Align.START)
            card.pack_start(lbl, False, False, 0)

            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            row.pack_start(Gtk.Label(label=TEXTS["video"]), False, False, 0)
            st = {"selected": cabs}
            sel_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
            sel_box.get_style_context().add_class("linked")
            sel_box.set_hexpand(True)

            nome_atual = Path(cabs).name if cabs else ""
            entry_busca = Gtk.Entry()
            entry_busca.set_text(nome_atual)
            entry_busca.set_can_focus(False)
            entry_busca.set_placeholder_text(TEXTS["select"])
            entry_busca.set_hexpand(True)
            entry_busca.get_style_context().add_class("seletor-entry")
            if nome_atual:
                entry_busca.get_style_context().add_class("seletor-atual")

            bsort = Gtk.Button(label="a⋯z")
            bsort.set_tooltip_text("Alternar ordem alfabética (a⋯z / z⋯a)")

            mbtn = Gtk.ToggleButton()
            mbtn.add(Gtk.Image.new_from_icon_name("pan-down-symbolic", Gtk.IconSize.BUTTON))

            ordem_estado = {"desc": False, "fechou_em": 0.0, "editando": False, "atual": nome_atual, "original": nome_atual, "original_path": cabs}
            thumb_cache_campo = {"norm": None, "hov": None, "hover": False}

            btn_thumb = Gtk.Button()
            btn_thumb.get_style_context().add_class("thumb-btn")
            btn_thumb.set_no_show_all(True)
            img_campo = Gtk.Image()
            btn_thumb.add(img_campo)
            img_campo.show()

            def atualizar_thumb_campo(caminho, ent=entry_busca, bt=btn_thumb, im=img_campo, iz=None, tc=thumb_cache_campo, est=ordem_estado):
                if not caminho or est["editando"]:
                    tc["norm"], tc["hov"] = None, None
                    bt.hide()
                    return
                # Miniatura fixa na linha (54x34) e ampliacao sobreposta (86x48)
                res = _gerar_miniatura(caminho, largura=54, altura=34, largura_hover=86, altura_hover=48)
                if res:
                    _, pb_n, pb_h = res
                    tc["norm"], tc["hov"] = pb_n, pb_h
                    im.set_from_pixbuf(pb_n)
                    bt.show()
                else:
                    tc["norm"], tc["hov"] = None, None
                    bt.hide()

            btn_thumb.connect("clicked", lambda _b, ent=entry_busca: ent.emit("button-press-event", Gdk.EventButton()))
            atualizar_thumb_campo(cabs, entry_busca, btn_thumb, img_campo, None, thumb_cache_campo, ordem_estado)

            sel_box.pack_start(entry_busca, True, True, 0)
            sel_box.pack_start(btn_thumb, False, False, 0)
            sel_box.pack_start(mbtn, False, False, 0)
            sel_box.pack_start(bsort, False, False, 0)

            ev_box = Gtk.EventBox()
            ev_box.set_hexpand(True)
            ev_box.add(sel_box)

            def ao_entrar_thumb(_w, _ev, bt=btn_thumb, tc=thumb_cache_campo, est=ordem_estado):
                if not est["editando"] and tc["hov"] and bt.get_visible() and hasattr(self, "_zoom_img"):
                    coords = bt.translate_coordinates(self._win_overlay, 0, 0)
                    if coords:
                        bx, by = coords
                        alloc = bt.get_allocation()
                        pb_h = tc["hov"]
                        zw, zh = pb_h.get_width(), pb_h.get_height()
                        # Mantem o lado direito alinhado com a borda direita da miniatura e cresce para esquerda, cima e baixo
                        zx = max(0, int(bx + alloc.width - zw))
                        zy = max(0, int(by + (alloc.height - zh) / 2))
                        self._zoom_img.set_from_pixbuf(pb_h)
                        self._zoom_img.set_margin_start(zx)
                        self._zoom_img.set_margin_top(zy)
                        self._zoom_img.show()
                return False

            def ao_sair_thumb(_w, _ev):
                if hasattr(self, "_zoom_img"):
                    self._zoom_img.hide()
                return False

            btn_thumb.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
            btn_thumb.connect("enter-notify-event", ao_entrar_thumb)
            btn_thumb.connect("leave-notify-event", ao_sair_thumb)

            pop = Gtk.Popover()
            pop.set_position(Gtk.PositionType.BOTTOM)
            pop.set_relative_to(sel_box)
            pop.set_modal(False)

            pscr = Gtk.ScrolledWindow()
            pscr.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            pscr.set_min_content_height(150)
            pscr.set_max_content_height(260)
            plist = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            pscr.add(plist)
            pop.add(pscr)

            pop.connect("show", lambda p, b=sel_box: p.set_size_request(b.get_allocated_width(), -1))
            sel_box.connect("size-allocate", lambda b, _a, p=pop: p.set_size_request(b.get_allocated_width(), -1) if p.get_visible() else None)

            paths = ([cabs] if cabs and cabs not in vids and os.path.isfile(cabs) else []) + vids

            def popular_lista(termo="", pl=plist, pts=paths, est=ordem_estado, s=st, ent=entry_busca, po=pop, mb=mbtn, i=idx):
                for child in pl.get_children():
                    pl.remove(child)
                    child.destroy()

                termo_limpo = termo.strip().lower()
                filtrados = [p for p in pts if termo_limpo in Path(p).name.lower()] if termo_limpo else pts

                lista_ordenada = sorted(
                    filtrados,
                    key=lambda p: Path(p).name.lower(),
                    reverse=est["desc"]
                )

                for vp in lista_ordenada:
                    ib = Gtk.Button(relief=Gtk.ReliefStyle.NONE)
                    ib.get_style_context().add_class("item-video")
                    linha_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

                    lbl_item = Gtk.Label(label=Path(vp).name)
                    lbl_item.set_xalign(0.0)
                    lbl_item.set_ellipsize(Pango.EllipsizeMode.END)
                    linha_box.pack_start(lbl_item, True, True, 0)

                    thumb_res = _gerar_miniatura(vp, largura=42, altura=24, largura_hover=56, altura_hover=32)
                    if thumb_res:
                        thumb_img, pb_norm, pb_hov = thumb_res
                        linha_box.pack_end(thumb_img, False, False, 0)
                        ib.connect("enter-notify-event", lambda _w, _e, im=thumb_img, pb=pb_hov: im.set_from_pixbuf(pb))
                        ib.connect("leave-notify-event", lambda _w, _e, im=thumb_img, pb=pb_norm: im.set_from_pixbuf(pb))

                    ib.add(linha_box)

                    def selecionar_item(_b, p=vp, st_m=s, e=ent, pop_m=po, m_btn=mb, estado=est, fn_th=atualizar_thumb_campo, bt=btn_thumb, im=img_campo, iz=None, tc=thumb_cache_campo):
                        novo_nome = Path(p).name
                        st_m.update(selected=p)
                        estado["editando"] = False
                        estado["atual"] = novo_nome
                        e.set_text(novo_nome)
                        e.get_style_context().add_class("seletor-atual")
                        fn_th(p, e, bt, im, iz, tc, estado)
                        pop_m.popdown()
                        m_btn.set_active(False)

                    ib.connect("clicked", selecionar_item)
                    pl.pack_start(ib, False, False, 0)

                bb = Gtk.Button(label=TEXTS["browse"], relief=Gtk.ReliefStyle.NONE)
                bb.get_child().set_xalign(0.0)
                bb.connect("clicked", self._browse, i, s, ent, po)
                pl.pack_start(bb, False, False, 0)
                pl.show_all()

            def abrir_balao(po, box, mb):
                po.set_relative_to(box)
                po.set_size_request(box.get_allocated_width(), -1)
                po.show_all()
                po.popup()
                mb.set_active(True)

            def ao_clicar_campo(ent, _ev, est=ordem_estado, po=pop, mb=mbtn, fn=popular_lista, box=sel_box, bt=btn_thumb):
                ent.set_can_focus(True)
                ent.grab_focus()
                if not est["editando"]:
                    est["editando"] = True
                    ent.get_style_context().remove_class("seletor-atual")
                    ent.set_text("")
                    bt.hide()
                    fn("")
                abrir_balao(po, box, mb)
                return False

            def ao_digitar(ent, est=ordem_estado, po=pop, mb=mbtn, fn=popular_lista, box=sel_box):
                if est["editando"]:
                    fn(ent.get_text())
                    if not po.get_visible():
                        abrir_balao(po, box, mb)

            def ao_sair_foco(ent, _ev, est=ordem_estado, po=pop, mb=mbtn):
                def restaurar():
                    if not ent.has_focus() and not po.get_visible():
                        est["editando"] = False
                        ent.set_can_focus(False)
                        ent.set_text(est["atual"])
                        if est["atual"]:
                            ent.get_style_context().add_class("seletor-atual")
                        mb.set_active(False)
                    return False
                GLib.timeout_add(250, restaurar)
                return False

            def alternar_popover(btn, p=pop, box=sel_box, mb=mbtn, fn=popular_lista):
                if btn.get_active():
                    fn("")
                    abrir_balao(p, box, mb)
                else:
                    p.popdown()

            def restaurar_estado_inicial(ent=entry_busca, est=ordem_estado, po=pop, mb=mbtn, s=st, fn_th=atualizar_thumb_campo, bt=btn_thumb, im=img_campo, iz=None, tc=thumb_cache_campo):
                est["editando"] = False
                est["atual"] = est["original"]
                s["selected"] = est["original_path"]
                ent.set_can_focus(False)
                ent.set_text(est["original"])
                if est["original"]:
                    ent.get_style_context().add_class("seletor-atual")
                fn_th(est["original_path"], ent, bt, im, iz, tc, est)
                po.popdown()
                mb.set_active(False)

            def clique_fora_monitor(_win, ev, box=sel_box, po=pop, est=ordem_estado, fn_rest=restaurar_estado_inicial):
                if not po.get_visible() and not entry_busca.has_focus():
                    return False
                # Verifica se o clique foi dentro da barra (campo, v, a-z), do balao ou do Confirmar deste monitor
                widgets_validos = [box, po, est.get("bconf")]
                alvo = ev.window
                for w in widgets_validos:
                    if w and w.get_visible():
                        alloc = w.get_allocation()
                        wx, wy = w.translate_coordinates(self, 0, 0) or (-9999, -9999)
                        if wx <= ev.x <= wx + alloc.width and wy <= ev.y <= wy + alloc.height:
                            return False
                fn_rest()
                return False

            self.connect("button-press-event", clique_fora_monitor)
            entry_busca.connect("button-press-event", ao_clicar_campo)
            entry_busca.connect("changed", ao_digitar)
            entry_busca.connect("focus-out-event", ao_sair_foco)
            mbtn.connect("toggled", lambda b, p=pop, box=sel_box, mb=mbtn, fn=popular_lista: alternar_popover(b, p, box, mb, fn))
            pop.connect("closed", lambda _p, est=ordem_estado, m=mbtn: (est.update(fechou_em=time.monotonic()), m.set_active(False)))

            popular_lista("")
            cfg = self.app_ref.config["monitors"][idx]
            abox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            chk = Gtk.CheckButton(label=TEXTS["mute"])
            vol = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1); vol.set_value(cfg.get("volume", 50))
            chk.connect("toggled", lambda c, i=idx, v=vol: self._mute(i, c.get_active(), v))
            vol.connect("value-changed", lambda s, i=idx: self._vol(i, int(s.get_value())))
            bconf = Gtk.Button(label=TEXTS["confirm"])
            bconf.get_style_context().add_class("btn-acao-azul")
            ordem_estado["bconf"] = bconf
            def ao_confirmar(_b, i=idx, s=st, c=chk, v=vol, est=ordem_estado, ent=entry_busca, fn_th=atualizar_thumb_campo, bt=btn_thumb, im=img_campo, iz=None, tc=thumb_cache_campo):
                self._confirm(_b, i, s, c, v)
                novo_ok = Path(s["selected"]).name if s.get("selected") else ""
                est["original"] = novo_ok
                est["original_path"] = s.get("selected", "")
                est["atual"] = novo_ok
                est["editando"] = False
                ent.set_can_focus(False)
                ent.set_text(novo_ok)
                if novo_ok:
                    ent.get_style_context().add_class("seletor-atual")
                fn_th(est["original_path"], ent, bt, im, iz, tc, est)

            bconf.connect("clicked", ao_confirmar)

            def alternar_ordem(btn, est=ordem_estado, fn=popular_lista, m=mbtn, ent=entry_busca):
                est["desc"] = not est["desc"]
                btn.set_label("z⋯a" if est["desc"] else "a⋯z")
                fn(ent.get_text() if est["editando"] else "")
                if time.monotonic() - est["fechou_em"] < 0.25 or m.get_active():
                    GLib.idle_add(m.set_active, True)
            bsort.connect("clicked", alternar_ordem)

            row.pack_start(ev_box, True, True, 0)
            row.pack_start(bconf, False, False, 8)

            card.pack_start(row, False, False, 0)
            abox.pack_start(chk, False, False, 0); abox.pack_start(vol, True, True, 0)
            card.pack_start(abox, False, False, 0)
            self._sync_audio(idx, cabs, chk, vol)

            self.mbox.pack_start(card, False, False, 0)
            if idx < len(self.app_ref.engines) - 1: self.mbox.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 4)
            self._items.append({"idx": idx, "state": st, "chk": chk, "vol": vol})
        self.mbox.show_all()

    def _browse(self, btn, idx, st, lbl, pop):
        pop.popdown()
        dlg = Gtk.FileChooserDialog(title=f"{TEXTS['screen']} {idx + 1}", parent=self, action=Gtk.FileChooserAction.OPEN)
        dlg.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, Gtk.STOCK_OPEN, Gtk.ResponseType.OK)
        if dlg.run() == Gtk.ResponseType.OK and dlg.get_filename(): st["selected"] = dlg.get_filename(); lbl.set_text(Path(st["selected"]).name)
        dlg.destroy()

    def _confirm(self, btn, idx, st, chk, vol):
        p = st["selected"]
        if p and os.path.isfile(p): self.app_ref.load_preset_to_monitor(idx, p, save=False); self._sync_audio(idx, p, chk, vol)

    def _mute(self, idx, muted, vol):
        self.app_ref.config["monitors"][idx]["is_muted"] = muted
        vol.set_sensitive(not muted); vol.set_opacity(0.35 if muted else 1.0)
        self.app_ref.engines[idx].handle_event("SET_MUTED", {"should_mute": muted})

    def _vol(self, idx, val):
        self.app_ref.config["monitors"][idx]["volume"] = val
        self.app_ref.engines[idx].handle_event("SET_VOLUME", {"volume": val})

    def on_save_clicked(self, btn):
        for it in self._items:
            i, p = it["idx"], it["state"]["selected"]
            if p and os.path.isfile(p) and self.app_ref.config["monitors"][i].get("active_preset_path") != p:
                self.app_ref.load_preset_to_monitor(i, p, save=False); self._sync_audio(i, p, it["chk"], it["vol"])
        with open("config.json", "w", encoding="utf-8") as f: json.dump(self.app_ref.config, f, indent=4)
        self._snap = copy.deepcopy(self.app_ref.config.get("monitors", [])); self._filt = self.app_ref.config.get("global_filter", "none")
        self.hide()

    def on_delete_event(self, widget, event):
        self.app_ref.config["global_filter"] = self._filt
        for e in self.app_ref.engines: e.handle_event("SET_FILTER", {"filter": self._filt})
        for idx, old in enumerate(self._snap):
            if idx >= len(self.app_ref.engines): break
            cp, op = self.app_ref.config["monitors"][idx].get("active_preset_path", ""), old.get("active_preset_path", "")
            self.app_ref.config["monitors"][idx] = copy.deepcopy(old); self.app_ref.engines[idx].mon = self.app_ref.config["monitors"][idx]
            if op and op != cp: self.app_ref.load_preset_to_monitor(idx, op, save=False)
            self.app_ref.engines[idx].handle_event("SET_MUTED", {"should_mute": old.get("is_muted", True)})
            self.app_ref.engines[idx].handle_event("SET_VOLUME", {"volume": old.get("volume", 50)})
        self.hide(); return True
