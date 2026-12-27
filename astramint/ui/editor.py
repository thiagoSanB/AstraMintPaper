import os, threading, copy, json, subprocess, hashlib, tempfile, time, gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Pango, GdkPixbuf, GLib, Gdk
from pathlib import Path
from astramint.core.clock_overlay import ensure_clock_config
from astramint.ui.i18n import TEXTS, FILTERS, EFFECTS, get_lang, get_clock_texts

BASE_DIR = Path(__file__).resolve().parents[2]
VIDEOS_DIR = BASE_DIR / "videos"
IMAGENS_DIR = BASE_DIR / "imagens"
EXTS = (".mp4", ".webm", ".mkv", ".avi", ".mov", ".html")
EXTS_IMG = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")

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

_THUMB_MEM_CACHE = {}
_THUMB_INFLIGHT = set()
_THUMB_LOCK = threading.Lock()

def _gerar_miniatura_pixbufs(caminho_arquivo, largura=54, altura=34, largura_hover=86, altura_hover=48, permitir_ffmpeg=True):
    if not caminho_arquivo:
        return None
    resolved = str(Path(caminho_arquivo).resolve())
    if not os.path.isfile(resolved):
        return None
    try:
        st_stat = os.stat(resolved)
        mtime_ns = st_stat.st_mtime_ns
    except Exception:
        mtime_ns = 0

    mem_key = (resolved, mtime_ns, largura, altura, largura_hover, altura_hover)
    with _THUMB_LOCK:
        cached = _THUMB_MEM_CACHE.get(mem_key)
        if cached is not None:
            return cached

    ext = os.path.splitext(resolved)[1].lower()
    hash_nome = hashlib.sha256(f"{resolved}:{mtime_ns}".encode()).hexdigest()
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
            if not permitir_ffmpeg:
                return None
            try:
                subprocess.run(
                    ["ffmpeg", "-y", "-ss", "00:00:01", "-i", resolved,
                     "-vframes", "1", "-vf", vf_film, thumb_path],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    timeout=8,
                )
            except Exception:
                pass
        alvo = thumb_path if os.path.exists(thumb_path) else None
    else:
        alvo = resolved

    if alvo and os.path.exists(alvo):
        try:
            pb_normal = GdkPixbuf.Pixbuf.new_from_file_at_scale(alvo, largura, altura, False)
            pb_hover = GdkPixbuf.Pixbuf.new_from_file_at_scale(alvo, largura_hover, altura_hover, False)
            pair = (pb_normal, pb_hover)
            with _THUMB_LOCK:
                if len(_THUMB_MEM_CACHE) > 512:
                    _THUMB_MEM_CACHE.clear()
                _THUMB_MEM_CACHE[mem_key] = pair
            return pair
        except Exception:
            pass
    return None

def _gerar_miniatura(caminho_arquivo, largura=54, altura=34, largura_hover=86, altura_hover=48):
    pair = _gerar_miniatura_pixbufs(caminho_arquivo, largura, altura, largura_hover, altura_hover, permitir_ffmpeg=True)
    if not pair:
        return None
    pb_normal, pb_hover = pair
    return Gtk.Image.new_from_pixbuf(pb_normal), pb_normal, pb_hover

def _trace_editor(msg):
    try:
        import time as _t
        with open("/tmp/cmp_mon.log", "a", encoding="utf-8") as _f:
            _f.write(f"{_t.monotonic():.3f} {msg}\n")
    except Exception:
        pass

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
        tela = Gdk.Display.get_default()
        area = (tela.get_primary_monitor() or tela.get_monitor(0)).get_geometry()
        tamanho = (area.width // 2, area.height * 2 // 3)
        self.set_default_size(*tamanho)
        self.connect("show", lambda janela: janela.resize(*tamanho))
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
            self._restaurar_relogios()
            self.prepare_session()
            self.mbox.show_all()


        btn_refresh.connect("clicked", ao_recarregar)
        hb.pack_start(btn_refresh)
        self.set_titlebar(hb)
        self.connect("delete-event", self.on_delete_event)
        self._snap, self._filt, self._items = [], "none", []
        self._eff = self.app_ref.config.get("global_effect", "none")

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
        self.mbox = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=False,
                                min_children_per_line=1, max_children_per_line=4,
                                column_spacing=24, row_spacing=12, valign=Gtk.Align.START)
        scr.add(self.mbox)

        box.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 2)

        # Titulo proprio, em uma linha acima
        lbl_all = Gtk.Label()
        lbl_all.set_markup(f"<b>{TEXTS['all_monitors']}</b>")
        lbl_all.set_halign(Gtk.Align.START)
        box.pack_start(lbl_all, False, False, 0)

        # Linha de baixo: filtro + efeitos + FPS
        fbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10, halign=Gtk.Align.START, width_request=520)
        lf = Gtk.Label(); lf.set_markup(f"<b>{TEXTS['filter_lbl']}</b>")
        fbox.pack_start(lf, False, False, 0)
        self.fcombo = Gtk.ComboBoxText()
        for k, v in FILTERS: self.fcombo.append(k, v)
        self.fcombo.connect("changed", self._on_fchange)
        fbox.pack_start(self.fcombo, True, True, 0)

        # Seletor de Efeitos (globais, como o filtro). "Nenhum" = sem efeito,
        # entao nao precisa de checkbox.
        le = Gtk.Label(); le.set_markup(f"<b>{TEXTS['effects_lbl']}</b>")
        fbox.pack_start(le, False, False, 0)
        self.eff_combo = Gtk.ComboBoxText()
        for k, v in EFFECTS:
            self.eff_combo.append(k, v)
        self.eff_combo.set_tooltip_text(TEXTS["emitter_hint"])
        self.eff_combo.set_active_id(self.app_ref.config.get("global_effect", "none"))
        self.eff_combo.connect("changed", self._on_effect_change)
        fbox.pack_start(self.eff_combo, False, False, 0)

        fbox.pack_start(Gtk.Label(label=TEXTS["fps"]), False, False, 0)
        self.fps_combo = Gtk.ComboBoxText()
        self.fps_combo.append("60", "60 FPS")
        self.fps_combo.append("30", "30 FPS")
        self.fps_combo.set_active_id(str(self.app_ref.config.get("global_fps", 60)))
        self.fps_combo.connect("changed", self._on_fpschange)
        fbox.pack_start(self.fps_combo, False, False, 0)
        box.pack_start(fbox, False, False, 2)
        
        self.connect("show", lambda _w: self._marcar_editor(True))
        self.connect("hide", lambda _w: self._marcar_editor(False))

        def _marcar_editor(self, aberto):
            from astramint.ui.effects_overlay import EffectsOverlay
            EffectsOverlay.set_editor_aberto(aberto)

        self.int_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10, halign=Gtk.Align.START, width_request=520)
        self.int_box.pack_start(Gtk.Label(label=TEXTS["intensity_lbl"]), False, False, 0)
        self.iscale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 10, 200, 10)
        self.iscale.set_value(self.app_ref.config.get("effect_intensity", 100))
        self.iscale.connect("value-changed", self._on_ichange)
        self.int_box.pack_start(self.iscale, True, True, 0)
        self.int_box.show_all()
        self.int_box.set_no_show_all(True)
        box.pack_start(self.int_box, False, False, 2)

        # NOVO (método)
        def _on_ichange(self, s):
            from astramint.ui.effects_overlay import EffectsManager
            valor = int(s.get_value())
            self.app_ref.config["effect_intensity"] = valor
            EffectsManager.set_intensity(valor)

        # no fim de _aplicar_efeito
        self.int_box.set_visible(self.app_ref.config.get("global_effect", "none") != "none")

        # em prepare_session, após self.eff_combo.set_active_id(self._eff)
        self._eff_int = self.app_ref.config.get("effect_intensity", 100)
        self.iscale.set_value(self._eff_int)
        self.int_box.set_visible(self._eff != "none")

        # em on_save_clicked, antes de gravar o config.json
        self._eff_int = self.app_ref.config.get("effect_intensity", 100)

        # nas primeiras linhas de on_delete_event
        self.hide()
        self.app_ref.config["effect_intensity"] = self._eff_int

        # Linha inferior dedicada ao Slider de Brilho com marcacoes graduadas
        b_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10, halign=Gtk.Align.START, width_request=520)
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

    def _restaurar_relogios(self):
        from astramint.core.clock_window import ClockWindow
        salvo = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
        relogios = {m.get("id"): m.get("clock") for m in salvo.get("monitors", [])}
        for janela in ClockWindow.instances:
            mon = janela.engine.mon
            janela.cancel()
            mon["clock"] = ensure_clock_config(relogios.get(mon["id"]), lang=get_lang())
            janela.refresh()

    def prepare_session(self):
        self._snap = copy.deepcopy(self.app_ref.config.get("monitors", []))
        self._filt = self.app_ref.config.get("global_filter", "none")
        self.fcombo.set_active_id(self._filt)
        self._eff = self.app_ref.config.get("global_effect", "none")
        self._eff_int = self.app_ref.config.get("effect_intensity", 100)
        self.eff_combo.set_active_id(self._eff)
        self.iscale.set_value(self._eff_int)
        self.int_box.set_visible(self._eff != "none")
        self.rebuild_ui()
        self._aplicar_efeito()

    def _on_fchange(self, c):
        fk = c.get_active_id() or "none"
        self.app_ref.config["global_filter"] = fk
        for e in self.app_ref.engines: e.handle_event("SET_FILTER", {"filter": fk})
        from astramint.ui.effects_overlay import EffectsManager
        EffectsManager.set_colors(self.app_ref.config)

    def _on_bchange(self, s):
        raw_val = int(round(s.get_value()))
        # Trava magnetica perto do zero (-4 a +4) para facilitar retornar ao padrao
        if -4 <= raw_val <= 4 and raw_val != 0:
            s.set_value(0)
            return
        bv = 0 if -4 <= raw_val <= 4 else raw_val
        self.app_ref.config["global_brightness"] = bv
        for e in self.app_ref.engines: e.handle_event("SET_BRIGHTNESS", {"brightness": bv})
        from astramint.ui.effects_overlay import EffectsManager
        EffectsManager.set_colors(self.app_ref.config)

    def _on_fpschange(self, c):
        fv = int(c.get_active_id() or 60)
        self.app_ref.config["global_fps"] = fv
        for e in self.app_ref.engines: e.handle_event("SET_FPS", {"fps": fv})

    def _on_effect_change(self, c):
        self.app_ref.config["global_effect"] = c.get_active_id() or "none"
        self._aplicar_efeito()

    def _aplicar_efeito(self):
        from astramint.ui.effects_overlay import EffectsManager
        EffectsManager.apply(self.app_ref.config, self.app_ref.engines)
        tem_imagem = any(m.get("active_preset_path", "").lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp"))
            for m in self.app_ref.config.get("monitors", []))
        self.eff_combo.set_sensitive(tem_imagem)
        self.int_box.set_visible(tem_imagem and self.app_ref.config.get("global_effect", "none") != "none")
    def _marcar_editor(self, aberto):
        from astramint.ui.effects_overlay import EffectsOverlay
        EffectsOverlay.set_editor_aberto(aberto)

    def _on_ichange(self, s):
        from astramint.ui.effects_overlay import EffectsManager
        valor = int(s.get_value())
        self.app_ref.config["effect_intensity"] = valor
        EffectsManager.set_intensity(valor)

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
        for c in list(self.mbox.get_children()):
            self.mbox.remove(c)
            c.destroy()
        for _hid in getattr(self, "_outside_click_handlers", []):
            try:
                self.disconnect(_hid)
            except Exception:
                pass
        self._outside_click_handlers = []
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
            lbl_tipo_midia = Gtk.Label(label=TEXTS["video"])
            row.pack_start(lbl_tipo_midia, False, False, 0)
            tipo_midia = {"modo": "video"}
            btn_tipo_midia = Gtk.Button(label="🎬")
            btn_tipo_midia.set_tooltip_text("Alternar lista: vídeo/ imagem")
            btn_tipo_midia.set_size_request(28, -1)
            row.pack_start(btn_tipo_midia, False, False, 0)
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
            thumb_cache_campo = {"norm": None, "hov": None, "hover": False, "mon_idx": idx, "seq": 0, "caminho": None}
            _trace_editor(f"BUILD idx={idx} cabs={Path(cabs).name if cabs else ''}")

            btn_thumb = Gtk.Button()
            btn_thumb.get_style_context().add_class("thumb-btn")
            btn_thumb.set_no_show_all(True)
            img_campo = Gtk.Image()
            btn_thumb.add(img_campo)
            img_campo.show()

            def atualizar_thumb_campo(caminho, ent=entry_busca, bt=btn_thumb, im=img_campo, iz=None, tc=thumb_cache_campo, est=ordem_estado, mon_i=idx):
                _trace_editor(f"TH_IN mon_i={mon_i} tc_mon={tc.get('mon_idx')} bt={id(bt)} im={id(im)} vis={bt.get_visible()} edit={est.get('editando')} path={Path(caminho).name if caminho else ''}")
                seq = tc.get("seq", 0) + 1
                tc["seq"] = seq
                tc["caminho"] = caminho
                if not caminho or est["editando"]:
                    tc["norm"], tc["hov"] = None, None
                    bt.hide()
                    return
                pair = _gerar_miniatura_pixbufs(caminho, largura=54, altura=34, largura_hover=86, altura_hover=48, permitir_ffmpeg=False)
                if pair:
                    pb_n, pb_h = pair
                    tc["norm"], tc["hov"] = pb_n, pb_h
                    im.set_from_pixbuf(pb_n)
                    im.show()
                    bt.show()
                    return

                flight_key = (mon_i, str(Path(caminho).resolve()), 54, 34, 86, 48, seq)

                def _worker(alvo=caminho, s_id=seq, f_key=flight_key):
                    try:
                        res_pair = _gerar_miniatura_pixbufs(alvo, largura=54, altura=34, largura_hover=86, altura_hover=48, permitir_ffmpeg=True)
                    finally:
                        def _release():
                            with _THUMB_LOCK:
                                _THUMB_INFLIGHT.discard(f_key)
                            return False
                        GLib.idle_add(_release)

                    def _apply():
                        if (
                            tc.get("seq") != s_id
                            or tc.get("mon_idx") != mon_i
                            or est["editando"]
                            or tc.get("caminho") != alvo
                            or im.get_parent() is not bt
                        ):
                            return False
                        if res_pair:
                            pb_n, pb_h = res_pair
                            tc["norm"], tc["hov"] = pb_n, pb_h
                            tc["hover"] = False
                            im.set_from_pixbuf(pb_n)
                            im.show()
                            bt.show()
                        return False
                    GLib.idle_add(_apply)

                with _THUMB_LOCK:
                    if flight_key in _THUMB_INFLIGHT:
                        return
                    _THUMB_INFLIGHT.add(flight_key)
                threading.Thread(target=_worker, daemon=True).start()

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

            def _obter_caminhos_modo(modo, caminho_atual):
                if modo == "image":
                    IMAGENS_DIR.mkdir(exist_ok=True)
                    exts_ativas = EXTS_IMG
                    base_files = [str(fp.resolve()) for fp in sorted(IMAGENS_DIR.iterdir()) if fp.is_file() and fp.suffix.lower() in exts_ativas]
                else:
                    VIDEOS_DIR.mkdir(exist_ok=True)
                    exts_ativas = EXTS
                    base_files = [str(fp.resolve()) for fp in sorted(VIDEOS_DIR.iterdir()) if fp.is_file() and fp.suffix.lower() in exts_ativas]
                caminho_ok = (
                    caminho_atual
                    and os.path.isfile(caminho_atual)
                    and Path(caminho_atual).suffix.lower() in exts_ativas
                )
                extra = [caminho_atual] if caminho_ok and str(Path(caminho_atual).resolve()) not in base_files else []
                return extra + base_files

            paths = _obter_caminhos_modo("video", cabs)

            def popular_lista(termo="", pl=plist, pts=paths, est=ordem_estado, s=st, ent=entry_busca, po=pop, mb=mbtn, i=idx, est_tipo=tipo_midia, _mon_idx=idx, _obter_caminhos_modo=_obter_caminhos_modo, atualizar_thumb_campo=atualizar_thumb_campo, btn_thumb=btn_thumb, idx=idx, img_campo=img_campo, thumb_cache_campo=thumb_cache_campo):
                pts = _obter_caminhos_modo(est_tipo["modo"], s["selected"])
                _it_ctx = next((x for x in getattr(self, "_items", []) if x.get("idx") == i), None)
                _bt_log = (_it_ctx or {}).get("btn_thumb") or btn_thumb
                _im_log = (_it_ctx or {}).get("img_campo") or img_campo
                _trace_editor(f"POP_OPEN i={i} mon={_mon_idx} po={id(po)} bt={id(_bt_log)} im={id(_im_log)}")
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

                    thumb_img = Gtk.Image.new_from_icon_name("image-x-generic", Gtk.IconSize.MENU)
                    thumb_state = {"norm": None, "hov": None, "path": vp}
                    linha_box.pack_end(thumb_img, False, False, 0)

                    pair_fast = _gerar_miniatura_pixbufs(vp, largura=42, altura=24, largura_hover=56, altura_hover=32, permitir_ffmpeg=False)
                    if pair_fast:
                        pb_norm, pb_hov = pair_fast
                        thumb_state["norm"], thumb_state["hov"] = pb_norm, pb_hov
                        thumb_img.set_from_pixbuf(pb_norm)
                    else:
                        def _worker_row(alvo=vp, im_ref=thumb_img, st_ref=thumb_state):
                            res_pair = _gerar_miniatura_pixbufs(alvo, largura=42, altura=24, largura_hover=56, altura_hover=32, permitir_ffmpeg=True)
                            def _apply_row():
                                with _THUMB_LOCK:
                                    _THUMB_INFLIGHT.discard((i, str(Path(alvo).resolve()), 42, 24, 56, 32))
                                if res_pair and st_ref.get("path") == alvo and im_ref.get_parent() is not None:
                                    pb_n, pb_h = res_pair
                                    st_ref["norm"], st_ref["hov"] = pb_n, pb_h
                                    im_ref.set_from_pixbuf(pb_n)
                                return False
                            GLib.idle_add(_apply_row)

                        flight_key = (i, str(Path(vp).resolve()), 42, 24, 56, 32)
                        with _THUMB_LOCK:
                            if flight_key not in _THUMB_INFLIGHT:
                                _THUMB_INFLIGHT.add(flight_key)
                                threading.Thread(target=_worker_row, daemon=True).start()

                    def _on_row_enter(_w, _e, im=thumb_img, st_ref=thumb_state):
                        if st_ref["hov"]:
                            im.set_from_pixbuf(st_ref["hov"])
                        return False

                    def _on_row_leave(_w, _e, im=thumb_img, st_ref=thumb_state):
                        if st_ref["norm"]:
                            im.set_from_pixbuf(st_ref["norm"])
                        return False

                    ib.connect("enter-notify-event", _on_row_enter)
                    ib.connect("leave-notify-event", _on_row_leave)

                    ib.add(linha_box)

                    def selecionar_item(_b, p=vp, st_m=s, e=ent, pop_m=po, m_btn=mb, estado=est, fn_th=atualizar_thumb_campo, bt=btn_thumb, im=img_campo, iz=None, tc=thumb_cache_campo, mon_i=idx):
                        _item_map = {x.get("idx"): x for x in getattr(self, "_items", [])}
                        _cur_item = _item_map.get(mon_i)
                        if _cur_item:
                            bt = _cur_item.get("btn_thumb", bt)
                            im = _cur_item.get("img_campo", im)
                            tc = _cur_item.get("thumb_cache", tc)
                            e = _cur_item.get("entry", e)
                            estado = _cur_item.get("order", estado)
                            st_m = _cur_item.get("state", st_m)
                        _trace_editor(f"SEL mon_i={mon_i} tc_mon={tc.get('mon_idx')} bt={id(bt)} im={id(im)} pop={id(pop_m)} file={Path(p).name}")
                        novo_nome = Path(p).name
                        _atualizar_rotulo_midia(caminho=p)
                        st_m.update(selected=p)
                        estado["editando"] = False
                        estado["atual"] = novo_nome
                        e.set_text(novo_nome)
                        e.get_style_context().add_class("seletor-atual")
                        tc["hover"] = False
                        tc["mon_idx"] = mon_i
                        fn_th(p, e, bt, im, iz, tc, estado, mon_i)
                        if tc.get("norm") is not None and not estado["editando"]:
                            im.set_from_pixbuf(tc["norm"])
                            im.show()
                            bt.show()
                        pop_m.popdown()
                        m_btn.set_active(False)

                    ib.connect("clicked", selecionar_item)
                    pl.pack_start(ib, False, False, 0)

                if not lista_ordenada:
                    msg_vazio = (
                        "Nenhuma imagem encontrada."
                        if est_tipo["modo"] == "image"
                        else "Nenhum vídeo encontrado."
                    )
                    lbl_vazio = Gtk.Label(label=msg_vazio)
                    lbl_vazio.set_xalign(0.0)
                    lbl_vazio.set_margin_start(8)
                    lbl_vazio.set_margin_top(6)
                    lbl_vazio.set_margin_bottom(4)
                    lbl_vazio.set_sensitive(False)
                    pl.pack_start(lbl_vazio, False, False, 0)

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

            def ao_sair_foco(ent, _ev, est=ordem_estado, po=pop, mb=mbtn, s_ref=st, bt=btn_thumb, im=img_campo, tc=thumb_cache_campo, mon_i=idx, fn_th=atualizar_thumb_campo):
                def restaurar():
                    if not ent.has_focus() and not po.get_visible():
                        _trace_editor(f"FOCUS_RESTORE idx={mon_i} bt={id(bt)} vis={bt.get_visible()} sel={Path(s_ref.get('selected') or '').name}")
                        est["editando"] = False
                        ent.set_can_focus(False)
                        ent.set_text(est["atual"])
                        if est["atual"]:
                            ent.get_style_context().add_class("seletor-atual")
                        mb.set_active(False)
                        caminho_sync = s_ref.get("selected") or est.get("original_path") or ""
                        resolvido_sync = str(Path(caminho_sync).resolve()) if caminho_sync else ""
                        if caminho_sync and (
                            tc.get("caminho") != resolvido_sync
                            or tc.get("norm") is None
                            or not bt.get_visible()
                        ):
                            fn_th(caminho_sync, ent, bt, im, None, tc, est, mon_i)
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
                po.popdown()
                po.hide()
                mb.set_active(False)
                fn_th(est["original_path"], ent, bt, im, iz, tc, est, tc.get("mon_idx", 0))

            def clique_fora_monitor(_win, ev, box=sel_box, po=pop, est=ordem_estado, fn_rest=restaurar_estado_inicial, ent_ref=entry_busca):
                if not po.get_visible() and not ent_ref.has_focus():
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

            def _clique_fora_isolado(_win, ev, mon_i=idx, box=sel_box, po=pop, est=ordem_estado, fn_rest=restaurar_estado_inicial, ent_ref=entry_busca):
                if not po.get_visible() and not ent_ref.has_focus():
                    return False
                # Se o clique ocorreu dentro de qualquer popover aberto, barra ou botao Confirmar de outro monitor, nao restaura este
                for _it in getattr(self, "_items", []):
                    if _it.get("idx") == mon_i:
                        continue
                    _po = _it.get("pop")
                    _bx = _it.get("box")
                    _bc = (_it.get("order") or {}).get("bconf")
                    for _w in (_po, _bx, _bc):
                        if _w and _w.get_visible():
                            _alloc = _w.get_allocation()
                            _wx, _wy = _w.translate_coordinates(self, 0, 0) or (-9999, -9999)
                            if _wx <= ev.x <= _wx + _alloc.width and _wy <= ev.y <= _wy + _alloc.height:
                                return False
                foi_visivel = po.get_visible()
                res = clique_fora_monitor(_win, ev, box, po, est, fn_rest, ent_ref)
                if foi_visivel and (po.get_visible() or po.get_mapped()):
                    # So esconde se o clique nao caiu dentro da barra, popover ou Confirmar deste monitor
                    dentro = False
                    for _w in (box, po, est.get("bconf")):
                        if _w and _w.get_visible():
                            _alloc = _w.get_allocation()
                            _wx, _wy = _w.translate_coordinates(self, 0, 0) or (-9999, -9999)
                            if _wx <= ev.x <= _wx + _alloc.width and _wy <= ev.y <= _wy + _alloc.height:
                                dentro = True
                                break
                    if not dentro:
                        po.popdown()
                        po.hide()
                        fn_rest()
                return res

            _hid = self.connect("button-press-event", _clique_fora_isolado)
            self._outside_click_handlers.append(_hid)
            entry_busca.connect("button-press-event", ao_clicar_campo)
            entry_busca.connect("changed", ao_digitar)
            entry_busca.connect("focus-out-event", ao_sair_foco)
            mbtn.connect("toggled", lambda b, p=pop, box=sel_box, mb=mbtn, fn=popular_lista: alternar_popover(b, p, box, mb, fn))
            def _ao_clicar_tipo_midia(btn, est_tipo=tipo_midia, fn=popular_lista, ent=entry_busca):
                if est_tipo["modo"] == "video":
                    est_tipo["modo"] = "image"
                    btn.set_label("🖼️")
                else:
                    est_tipo["modo"] = "video"
                    btn.set_label("🎬")
                fn(ent.get_text())
            def _atualizar_rotulo_midia(modo=None, caminho=None, lbl=lbl_tipo_midia, est_tipo=tipo_midia):
                img_key = TEXTS.get("image", "Imagem:")
                vid_key = TEXTS.get("video", "Vídeo:")
                if caminho:
                    eh_img = Path(caminho).suffix.lower() in EXTS_IMG
                else:
                    eh_img = (modo or est_tipo.get("modo")) == "image"
                lbl.set_text(img_key if eh_img else vid_key)
            _atualizar_rotulo_midia(caminho=cabs)
            btn_tipo_midia.connect("clicked", _ao_clicar_tipo_midia)
            pop.connect("closed", lambda _p, _i=idx, _pop=pop, est=ordem_estado, m=mbtn: (_trace_editor(f"POP_CLOSED idx={_i} pop={id(_pop)} edit={est.get('editando')}"), est.update(fechou_em=time.monotonic()), m.set_active(False)))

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
                self._aplicar_efeito()
                self._atualizar_estado_fps()
                for _it in getattr(self, "_items", []):
                    _fn = _it.get("sync_thumb")
                    if callable(_fn):
                        _fn()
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
            self._montar_painel_relogio(card, idx)
            self._sync_audio(idx, cabs, chk, vol)

            self.mbox.add(card)
            _trace_editor(f"ITEM idx={idx} st={id(st)} est={id(ordem_estado)} tc={id(thumb_cache_campo)} bt={id(btn_thumb)} im={id(img_campo)} pop={id(pop)} parent_ok={img_campo.get_parent() is btn_thumb}")
            self._items.append({
                "idx": idx, "state": st, "chk": chk, "vol": vol,
                "box": sel_box, "entry": entry_busca, "pop": pop, "mbtn": mbtn,
                "order": ordem_estado, "mode": tipo_midia,
                "btn_thumb": btn_thumb, "img_campo": img_campo, "thumb_cache": thumb_cache_campo,
                "sync_thumb": lambda s_m=st, e_m=entry_busca, b_m=btn_thumb, i_m=img_campo, t_m=thumb_cache_campo, o_m=ordem_estado, fn_m=atualizar_thumb_campo, mon_i=idx: fn_m(s_m.get("selected") or o_m.get("original_path") or "", e_m, b_m, i_m, None, t_m, o_m, mon_i)
            })
        self.mbox.show_all()

    def _montar_painel_relogio(self, card, idx):
        mon = self.app_ref.config["monitors"][idx]
        clock = mon["clock"] = ensure_clock_config(mon.get("clock"), lang=get_lang())
        t = get_clock_texts()

        chk = Gtk.CheckButton(label=t["enable"])
        chk.set_active(clock["enabled"])
        rev = Gtk.Revealer()
        rev.set_reveal_child(clock["enabled"])
        grid = Gtk.Grid(column_spacing=10, row_spacing=6, margin_start=24)
        rev.add(grid)

        def linha(n, texto, widget):
            col, row = (0, n) if n < 5 else (2, n - 5)
            grid.attach(Gtk.Label(label=texto, xalign=0, margin_start=12 * col), col, row, 1, 1)
            grid.attach(widget, col + 1, row, 1, 1)

        def combo(opcoes, atual):
            c = Gtk.ComboBoxText()
            for chave, texto in opcoes.items():
                c.append(chave, texto)
            c.set_active_id(atual)
            return c

        def salvar(chave, valor):
            clock[chave] = valor
            self._aplicar_relogio(idx)

        linha(0, t["time_fmt_lbl"], hora := combo(t["time_formats"], clock["time_format"]))
        linha(1, t["date_fmt_lbl"], data := combo(t["date_formats"], clock["date_format"]))
        linha(2, t["weekday_fmt_lbl"], semana := combo(t["weekday_formats"], clock["weekday_format"]))
        idiomas = {"pt": "Português", "es": "Español", "en": "English"}
        linha(3, t["lang_lbl"], idioma := combo(idiomas, clock["lang"]))
        swap = Gtk.CheckButton(label=t["swap_md_lbl"])
        swap.set_active(clock["swap_month_day_for_locale"])
        swap.set_margin_start(24)
        grid.attach(swap, 2, 3, 2, 1)

        elem = combo(t["parts"], "hour")
        cor = Gtk.ColorButton()
        tam = Gtk.SpinButton.new_with_range(8, 400, 1)
        linha(5, t["element_lbl"], elem)
        linha(6, t["color_lbl"], cor)
        linha(7, t["size_lbl"], tam)

        def carregar_elemento(*_):
            e = clock["elements"][elem.get_active_id()]
            rgba = Gdk.RGBA()
            rgba.parse(e["color"])
            cor.set_rgba(rgba)
            tam.set_value(e["size"])

        def mudar_cor(botao):
            c = botao.get_rgba()
            hexa = "#%02X%02X%02X" % tuple(round(v * 255) for v in (c.red, c.green, c.blue))
            clock["elements"][elem.get_active_id()]["color"] = hexa
            self._aplicar_relogio(idx)

        def mudar_tamanho(spin):
            clock["elements"][elem.get_active_id()]["size"] = spin.get_value_as_int()
            self._aplicar_relogio(idx)

        def mudar_idioma(c):
            salvar("lang", c.get_active_id())
            swap.set_active(c.get_active_id() == "en")

        carregar_elemento()
        elem.connect("changed", carregar_elemento)
        cor.connect("color-set", mudar_cor)
        tam.connect("value-changed", mudar_tamanho)
        idioma.connect("changed", mudar_idioma)
        hora.connect("changed", lambda c: salvar("time_format", c.get_active_id()))
        data.connect("changed", lambda c: salvar("date_format", c.get_active_id()))
        semana.connect("changed", lambda c: salvar("weekday_format", c.get_active_id()))
        swap.connect("toggled", lambda c: salvar("swap_month_day_for_locale", c.get_active()))

        def ativar(c):
            rev.set_reveal_child(c.get_active())
            salvar("enabled", c.get_active())

        chk.connect("toggled", ativar)
        def sincronizar(part=None, final=False):
            nonlocal clock
            clock = self.app_ref.config["monitors"][idx]["clock"]
            v = dict(clock)  # copia antes, pois os widgets disparam sinais
            chk.set_active(v["enabled"])
            hora.set_active_id(v["time_format"])
            data.set_active_id(v["date_format"])
            semana.set_active_id(v["weekday_format"])
            idioma.set_active_id(v["lang"])
            swap.set_active(v["swap_month_day_for_locale"])
            if part:
                elem.set_active_id(part)
            carregar_elemento()

        from astramint.core.clock_window import ClockWindow
        ClockWindow.listeners[idx] = sincronizar

        card.pack_start(chk, False, False, 0)
        card.pack_start(rev, False, False, 0)

    def _aplicar_relogio(self, idx):
        self.app_ref.engines[idx].clock_window.refresh()

    def _browse(self, btn, idx, st, lbl, pop):
        pop.popdown()
        dlg = Gtk.FileChooserDialog(title=f"{TEXTS['screen']} {idx + 1}", parent=self, action=Gtk.FileChooserAction.OPEN)
        dlg.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, Gtk.STOCK_OPEN, Gtk.ResponseType.OK)
        if dlg.run() == Gtk.ResponseType.OK and dlg.get_filename(): st["selected"] = dlg.get_filename(); lbl.set_text(Path(st["selected"]).name)
        dlg.destroy()


    def _atualizar_estado_fps(self):
        if not hasattr(self, "fps_combo") or self.fps_combo is None:
            return
        exts_img = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")
        monitors = self.app_ref.config.get("monitors", [])
        if self._items:
            caminhos = [
                (it["state"].get("selected") or monitors[it["idx"]].get("active_preset_path", ""))
                for it in self._items
                if it["idx"] < len(monitors)
            ]
        else:
            caminhos = [m.get("active_preset_path", "") for m in monitors]

        todos_imagem = bool(caminhos) and all(
            Path(c).suffix.lower() in exts_img for c in caminhos if c
        )
        self.fps_combo.set_sensitive(not todos_imagem)
        self.fps_combo.set_opacity(0.45 if todos_imagem else 1.0)
        self.fps_combo.set_tooltip_text(
            "FPS aplicável apenas quando há vídeo/HTML ativo" if todos_imagem else ""
        )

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
        self.app_ref.config["global_filter"] = self.app_ref.config.get("global_filter", self._filt)
        self._eff = self.app_ref.config.get("global_effect", "none")
        self._eff_int = self.app_ref.config.get("effect_intensity", 100)
        with open(BASE_DIR / "config.json", "w", encoding="utf-8") as f: json.dump(self.app_ref.config, f, indent=4)
        self._atualizar_estado_fps()
        self._snap = copy.deepcopy(self.app_ref.config.get("monitors", [])); self._filt = self.app_ref.config.get("global_filter", "none")
        self._aplicar_efeito()
        self.hide()

    def on_delete_event(self, widget, event):
        self.hide()
        self.app_ref.config["effect_intensity"] = self._eff_int
        self.app_ref.config["global_filter"] = self._filt
        self.app_ref.config["global_effect"] = self._eff
        self._aplicar_efeito()
        for e in self.app_ref.engines: e.handle_event("SET_FILTER", {"filter": self._filt})
        for idx, old in enumerate(self._snap):
            if idx >= len(self.app_ref.engines): break
            cp, op = self.app_ref.config["monitors"][idx].get("active_preset_path", ""), old.get("active_preset_path", "")
            self.app_ref.config["monitors"][idx] = copy.deepcopy(old); self.app_ref.engines[idx].mon = self.app_ref.config["monitors"][idx]
            if op and op != cp: self.app_ref.load_preset_to_monitor(idx, op, save=False)
            self.app_ref.engines[idx].clock_window.refresh()
            self.app_ref.engines[idx].handle_event("SET_MUTED", {"should_mute": old.get("is_muted", True)})
            self.app_ref.engines[idx].handle_event("SET_VOLUME", {"volume": old.get("volume", 50)})
        self.hide(); return True
