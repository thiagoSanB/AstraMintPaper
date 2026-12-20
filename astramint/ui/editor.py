import os, copy, json, subprocess, gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Pango
from pathlib import Path
from astramint.ui.i18n import TEXTS, FILTERS

VIDEOS_DIR = Path(__file__).resolve().parents[2] / "videos"
EXTS = (".mp4", ".webm", ".mkv", ".avi", ".mov", ".html")

class AstraMintPaperEditor(Gtk.Window):
    def __init__(self, app_ref):
        super().__init__(title="AstraMintPaper")
        self.app_ref = app_ref
        self.set_default_size(520, 480)
        self.set_border_width(15)
        self.connect("delete-event", self.on_delete_event)
        self._snap, self._filt, self._items = [], "none", []

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.add(box)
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
        sbtn = Gtk.Button(label=TEXTS["save"])
        sbtn.get_style_context().add_class("suggested-action")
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
            blbl = Gtk.Label(label=Path(cabs).name if cabs else TEXTS["select"])
            blbl.set_ellipsize(Pango.EllipsizeMode.END); blbl.set_max_width_chars(30); blbl.set_halign(Gtk.Align.START)

            mbtn = Gtk.MenuButton(); mbtn.set_hexpand(True); mbtn.set_size_request(220, 34)
            bbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            bbox.pack_start(blbl, True, True, 0)
            bbox.pack_end(Gtk.Image.new_from_icon_name("pan-down-symbolic", Gtk.IconSize.MENU), False, False, 0)
            mbtn.add(bbox)

            pop = Gtk.Popover(); pop.set_position(Gtk.PositionType.BOTTOM)
            pscr = Gtk.ScrolledWindow(); pscr.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); pscr.set_min_content_height(140); pscr.set_max_content_height(180)
            plist = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); plist.set_border_width(6)
            pscr.add(plist); pop.add(pscr); mbtn.set_popover(pop)

            paths = ([cabs] if cabs and cabs not in vids and os.path.isfile(cabs) else []) + vids
            for vp in paths:
                ib = Gtk.ModelButton(label=Path(vp).name)
                ib.connect("clicked", lambda b, p=vp, s=st, l=blbl, po=pop: (s.update(selected=p), l.set_text(Path(p).name), po.popdown()))
                plist.pack_start(ib, False, False, 0)

            bb = Gtk.ModelButton(label=TEXTS["browse"])
            bb.connect("clicked", self._browse, idx, st, blbl, pop)
            plist.pack_start(bb, False, False, 0)
            pscr.show_all()
            mbtn.connect("clicked", lambda b, s=pscr: s.show_all())

            cfg = self.app_ref.config["monitors"][idx]
            abox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            chk = Gtk.CheckButton(label=TEXTS["mute"])
            vol = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1); vol.set_value(cfg.get("volume", 50))
            chk.connect("toggled", lambda c, i=idx, v=vol: self._mute(i, c.get_active(), v))
            vol.connect("value-changed", lambda s, i=idx: self._vol(i, int(s.get_value())))
            bconf = Gtk.Button(label=TEXTS["confirm"])
            bconf.connect("clicked", self._confirm, idx, st, chk, vol)

            row.pack_start(mbtn, True, True, 0); row.pack_start(bconf, False, False, 0)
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
