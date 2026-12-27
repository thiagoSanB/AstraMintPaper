from __future__ import annotations

import re
import gi
import copy
gi.require_version('Pango', '1.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import GLib, Pango, PangoCairo
from typing import Any
from datetime import datetime

CLOCK_PARTS = ("hour", "minute", "day", "month", "year", "weekday")

TIME_FORMATS = ("hh:mm", "hh_hs_mm_min")
DATE_FORMATS = (
    "day_month_year_no_de",     # 23 dezembro de 2026 (PT) / December 23, 2026 (EN)
    "day_de_month_de_year",     # 23 de dezembro de 2026
    "numeric_slash",            # 23/12/26 (PT/ES) / 12/23/26 (EN)
    "numeric_dot",              # 23.12.26 (PT/ES) / 12.23.26 (EN)
    "stacked_3lines",           # 3 linhas: dia / mes / ano
)
WEEKDAY_FORMATS = ("long", "ordinal")

MONTHS = {
    "pt":("janeiro","fevereiro","março","abril","maio","junho","julho","agosto","setembro","outubro","novembro","dezembro"),
    "es":("enero","febrero","marzo","abril","mayo","junio","julio","agosto","septiembre","octubre","noviembre","deciembre"),
    "en":("January","February","March","April","March","June","July","August","September","October","November","December"),
}

# A posição segue datetime.weekday(): 0 = segunda ... 6 = domingo
WEEKDAYS = {
    "pt": ("segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
           "sexta-feira", "sábado", "domingo"),
    "es": ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"),
    "en": ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"),
}
WEEKDAY_ORDINALS = {
    "pt": ("2ª", "3ª", "4ª", "5ª", "6ª", "7ª", "1ª"),
    "es": ("1.º", "2.º", "3.º", "4.º", "5.º", "6.º", "7.º"),
    "en": ("1st", "2nd", "3rd", "4th", "5th", "6th", "7th"),
}

def normalize_lang(lang: str | None) -> str:
    code = str(lang or "").strip().lower()[:2]      # "pt_BR" -> "pt"
    return code if code in MONTHS else "en"

def default_clock_config(lang: str = "pt") -> dict[str, Any]:
    """Retorna uma cópia nova da configuração padrão de relógio/data para 1 monitor."""
    lang_norm = (lang or "pt").lower()
    is_en = lang_norm.startswith("en")
    return {
        "enabled": False,
        "lang": normalize_lang(lang),
        # Posição relativa (0.0 a 1.0) do conjunto na tela, inspirada no layout de referência
        "anchor": {"x": 0.25, "y": 0.25},
        # Escala geral do grupo (ajuda se o usuário redimensionar o conjunto)
        "scale": 1.0,
        "date_format": "day_month_year_no_de",
        "time_format": "hh:mm",
        "weekday_format": "long",
        "swap_month_day_for_locale": is_en,
        "elements": {
            "hour": {
                "visible": True,
                "color": "#5CA4EA",
                "size": 72,
                "rect": {"x": 0, "y": 0, "w": 110, "h": 92},
            },
            "minute": {
                "visible": True,
                "color": "#5CA4EA",
                "size": 72,
                "rect": {"x": 122, "y": 0, "w": 110, "h": 92},
            },
            "day": {
                "visible": True,
                "color": "#6BB0F2",
                "size": 22,
                "rect": {"x": 248, "y": 4, "w": 42, "h": 30},
            },
            "month": {
                "visible": True,
                "color": "#6BB0F2",
                "size": 22,
                "rect": {"x": 294, "y": 4, "w": 150, "h": 30},
            },
            "year": {
                "visible": True,
                "color": "#6BB0F2",
                "size": 22,
                "rect": {"x": 452, "y": 4, "w": 72, "h": 30},
            },
            "weekday": {
                "visible": True,
                "color": "#5CA4EA",
                "size": 44,
                "rect": {"x": 248, "y": 42, "w": 270, "h": 54},
            },
        },
    }

def ensure_clock_config(raw: Any, lang: str = "pt") -> dict[str, Any]:
    """Garante que um dicionário vindo do config.json tenha todas as chaves esperadas."""
    base = default_clock_config(lang=lang)
    if not isinstance(raw, dict):
        return base

    out = copy.deepcopy(base)
    out["enabled"] = bool(raw.get("enabled", out["enabled"]))
    out["lang"] = normalize_lang(raw.get("lang", out["lang"]))
    out["scale"] = float(raw.get("scale", out["scale"]))
    out["date_format"] = str(raw.get("date_format", out["date_format"]))
    out["time_format"] = str(raw.get("time_format", out["time_format"]))
    out["weekday_format"] = str(raw.get("weekday_format", out["weekday_format"]))
    out["swap_month_day_for_locale"] = bool(
        raw.get("swap_month_day_for_locale",out["swap_month_day_for_locale"])
    )

    if isinstance(raw.get("anchor"), dict):
        out["anchor"]["x"] = float(raw["anchor"].get("x", out["anchor"]["x"]))
        out["anchor"]["y"] = float(raw["anchor"].get("y", out["anchor"]["y"]))

    raw_elems = raw.get("elements")
    if isinstance(raw_elems, dict):
        for part in CLOCK_PARTS:
            src_el = raw_elems.get(part)
            if not isinstance(src_el,dict):
                continue
            dst_el = out["elements"][part]
            if "visible" in src_el:
                dst_el["visible"] = bool(src_el["visible"])
            if "color" in src_el and isinstance(src_el["color"], str):
                dst_el["color"] = src_el["color"]
            if "size" in src_el:
                dst_el["size"] = max(8, int(src_el["size"]))
            if isinstance(src_el.get("offset"), dict):
                dst_el["offset"] = {k: float(src_el["offset"].get(k, 0)) for k in ("x", "y")}
            if isinstance(src_el.get("rect"), dict):
                for k in ("x", "y", "w", "h"):
                    if k in src_el["rect"]:
                        dst_el["rect"][k] = float(src_el["rect"][k])

    return out

def format_time_string(dt:datetime | None = None, fmt: str = "hh:mm") -> str:
        """Formata a hora atual ou informada conforme o formato configurado."""
        ref = dt if dt is not None else datetime.now().astimezone()
        if fmt == "hh_hs_mm_min":
            return f"{ref:%H}hs{ref:%M}min"
        return f"{ref:%H:%M}"

def format_date_lines(dt: datetime | None = None,
                      fmt: str = "day_month_year_no_de",
                      lang: str = "pt",
                      swap_md: bool = False) -> list[str]:
    ref = dt if dt is not None else datetime.now().astimezone()
    lang = normalize_lang(lang)
    month = MONTHS[lang][ref.month - 1]  # a tupla começa em 0
    first, second = f"{ref:%d}", f"{ref:%m}"
    if swap_md:
        first, second = second, first

    if fmt == "numeric_slash":
        return [f"{first}/{second}/{ref:%y}"]
    if fmt == "numeric_dot":
        return [f"{first}.{second}.{ref:%y}"]
    if fmt == "stacked_3lines":
        return [first, second, f"{ref:%y}"]
    if fmt == "day_de_month_de_year":  # dia sempre primeiro
        if lang == "en":
            return [f"{ref.day} of {month}, {ref.year}"]
        return [f"{ref.day} de {month} de {ref.year}"]

    # day_month_year_no_de (padrão)
    if lang == "en":
        if swap_md:
            return [f"{month} {ref.day}, {ref.year}"]
        return [f"{ref.day} {month} {ref.year}"]
    if swap_md:
        return [f"{month} {ref.day} de {ref.year}"]
    return [f"{ref.day} {month} de {ref.year}"]

def format_weekday_string(dt: datetime | None = None,
                          fmt: str = "long",
                          lang: str = "pt") -> str:
    ref = dt if dt is not None else datetime.now().astimezone()
    table = WEEKDAY_ORDINALS if fmt == "ordinal" else WEEKDAYS
    return table[normalize_lang(lang)][ref.weekday()]

def move_clock(monitors: list[dict], origem: int, destino: int) -> None:
    a, b = monitors[origem], monitors[destino]
    if origem != destino and a["clock"]["enabled"]:
        a["clock"], b["clock"] = b["clock"], a["clock"]

def _date_markup_lines(clock: dict, ref: datetime) -> list:
    fmt, lang = clock["date_format"], clock["lang"]
    swap = clock["swap_month_day_for_locale"]
    lines = format_date_lines(ref, fmt, lang, swap)
    order = ["month", "day", "year"] if swap else ["day", "month", "year"]
    if fmt == "stacked_3lines":
        return [[(part, text)] for part, text in zip(order, lines)]
    names = {MONTHS[lang][ref.month - 1]: "month", str(ref.day): "day", str(ref.year): "year"}
    result, part = [], order[0]
    for token in re.findall(r"\w+|\W+", lines[0]):
        if token[0].isalnum():
            part = order.pop(0) if fmt.startswith("numeric") else names.get(token, part)
        result.append((part, token))
    return [result]

def _layout(cr, clock: dict, pieces: list):
    markup = ""
    for part, text in pieces:
        el = clock["elements"][part]
        if el["visible"]:
            size = int(el["size"] * clock["scale"] * 1024)  # Pango usa 1/1024 de ponto
            markup += (f'<span foreground="{el["color"]}" size="{size}">'
                       f'{GLib.markup_escape_text(text)}</span>')
    layout = PangoCairo.create_layout(cr)
    layout.set_font_description(Pango.FontDescription("Noto Sans"))
    layout.set_markup(markup, -1)
    return layout

def draw_clock(cr, clock: dict, width: int, height: int, dt: datetime | None = None) -> dict:
    boxes = {}
    if not clock["enabled"]:
        return boxes
    ref = dt if dt is not None else datetime.now().astimezone()
    x, y = clock["anchor"]["x"] * width, clock["anchor"]["y"] * height
    scale = clock["scale"]

    def linha(pieces, left, top):
        groups = []
        for part, text in pieces:
            if groups and groups[-1][0] == part:
                groups[-1][1] += text
            else:
                groups.append([part, text])
        items = []
        for part, text in groups:
            layout = _layout(cr, clock, [(part, text)])
            if layout.get_text():
                items.append((part, layout, layout.get_baseline() / 1024))
        cursor, tall = left, 0
        base = max((item[2] for item in items), default=0)
        for part, layout, own in items:
            w, h = layout.get_pixel_size()
            off = clock["elements"][part].get("offset", {})
            px, py = cursor + off.get("x", 0), top + base - own + off.get("y", 0)
            cr.move_to(px, py)
            PangoCairo.show_layout(cr, layout)
            boxes[part] = (px, py, w, h, own)
            cursor, tall = cursor + w, max(tall, base - own + h)
        return cursor - left, tall

    sep, end = ("hs", "min") if clock["time_format"] == "hh_hs_mm_min" else (":", "")
    time_w, _ = linha([("hour", f"{ref:%H}{sep}"), ("minute", f"{ref:%M}{end}")], x, y)
    weekday = format_weekday_string(ref, clock["weekday_format"], clock["lang"])
    row_y = y + 8 * scale
    for pieces in _date_markup_lines(clock, ref) + [[("weekday", weekday)]]:
        row_y += linha(pieces, x + time_w + 20 * scale, row_y)[1]
    return boxes
