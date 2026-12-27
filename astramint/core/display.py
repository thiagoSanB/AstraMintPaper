import json
from pathlib import Path
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gdk
from astramint.core.clock_overlay import ensure_clock_config
from astramint.ui.i18n import get_lang

CONFIG_FILE = Path(__file__).resolve().parents[2] / "config.json"

def detect_connected_monitors() -> list[dict]:
    display = Gdk.Display.get_default()
    if not display:
        return []
    monitors = []
    for idx in range(display.get_n_monitors()):
        mon = display.get_monitor(idx)
        geo = mon.get_geometry()
        monitors.append({
            "id": idx,
            "name": mon.get_model() or f"Display-{idx + 1}",
            "scale": mon.get_scale_factor(),
            "geometry": {"x": geo.x, "y": geo.y, "w": geo.width, "h": geo.height},
        })
    return monitors

def sync_config() -> dict:
    detected = detect_connected_monitors()
    if CONFIG_FILE.is_file():
        try:
            config = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            config = {}
    else:
        config = {}

    config.setdefault("global_filter", "none")
    config.setdefault("global_brightness", 0)
    config.setdefault("global_fps", 60)
    config.setdefault("global_effect", "none")
    config.setdefault("effect_points", {})

    saved_monitors = {m.get("id"): m for m in config.get("monitors", []) if isinstance(m, dict)}
    synced_monitors = []

    for det in detected:
        mid = det["id"]
        prev = saved_monitors.get(mid, {})
        synced_monitors.append({
            "id": mid,
            "name": det["name"],
            "geometry": det["geometry"],
            "active_preset_path": prev.get("active_preset_path", ""),
            "is_muted": prev.get("is_muted", True),
            "volume": prev.get("volume", 50),
            "clock": ensure_clock_config(prev.get("clock"), lang=get_lang())
        })

    config["monitors"] = synced_monitors
    CONFIG_FILE.write_text(json.dumps(config, indent=4, ensure_ascii=False), encoding="utf-8")
    return config
