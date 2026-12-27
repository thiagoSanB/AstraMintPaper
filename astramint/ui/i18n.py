import os

def get_lang():
    lang = (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or "en").lower()
    if lang.startswith("pt"): return "pt"
    if lang.startswith("es"): return "es"
    return "en"

TEXTS = {
    "pt": {
        "screen": "Monitor: Tela", "video": "Vídeo:", "image": "Imagem:", "select": "Selecionar vídeo...",
        "browse": "Procurar outro arquivo...", "confirm": "Confirmar", "mute": "Mudo",
        "no_audio": "Este vídeo não possui faixa de áudio",
        "all_monitors": "Todos os monitores:",
        "filter_lbl": "Filtro:", "f_none": "Normal (Sem filtro)",
        "f_warm": "Quente", "f_cold": "Frio", "f_bw": "Preto e Branco",
        "f_invert": "Inverter Cores", "brightness": "Brilho:", "fps": "FPS:", "save": "Salvar",
        "effects_lbl": "Efeitos:", "e_none": "Nenhum", "e_emitter": "Emissor", "intensity_lbl": "Intensidade:",
        "e_wave": "Ondular", "e_fire": "Fogo", "e_snow": "Neve",
        "e_snow_reverse": "Neve inversa",
        "emitter_hint": "Clique na tela para escolher o ponto do emissor",
    },
    "es": {
        "screen": "Monitor: Pantalla", "video": "Video:", "image": "Imagen:", "select": "Seleccionar video...",
        "browse": "Buscar otro archivo...", "confirm": "Confirmar", "mute": "Silencio",
        "no_audio": "Este video no tiene pista de audio",
        "all_monitors": "Todos los monitores:",
        "filter_lbl": "Filtro:", "f_none": "Normal (Sin filtro)",
        "f_warm": "Cálido", "f_cold": "Frío", "f_bw": "Blanco y Negro",
        "f_invert": "Invertir Colores", "brightness": "Brillo:", "fps": "FPS:", "save": "Guardar",
        "effects_lbl": "Efectos:", "e_none": "Ninguno", "e_emitter": "Emisor", "intensity_lbl": "Intensidad:", 
        "e_wave": "Ondear", "e_fire": "Fuego", "e_snow": "Nieve",
        "e_snow_reverse": "Nieve inversa",
        "emitter_hint": "Haz clic en la pantalla para elegir el punto del emisor",
    },
    "en": {
        "screen": "Monitor: Screen", "video": "Video:", "image": "Image:", "select": "Select video...",
        "browse": "Browse another file...", "confirm": "Confirm", "mute": "Mute",
        "no_audio": "This video has no audio track",
        "all_monitors": "All monitors:",
        "filter_lbl": "Filter:", "f_none": "Normal (No filter)",
        "f_warm": "Warm", "f_cold": "Cold", "f_bw": "Black & White",
        "f_invert": "Invert Colors", "brightness": "Brightness:", "fps": "FPS:", "save": "Save",
        "effects_lbl": "Effects:", "e_none": "None", "e_emitter": "Emitter", "intensity_lbl": "Intensity:",
        "e_wave": "Wave", "e_fire": "Fire", "e_snow": "Snow",
        "e_snow_reverse": "Reverse Snow",
        "emitter_hint": "Click the screen to pick the emitter point",
    },
}[get_lang()]

FILTERS = [
    ("none", TEXTS["f_none"]),
    ("warm", TEXTS["f_warm"]),
    ("cold", TEXTS["f_cold"]),
    ("bw", TEXTS["f_bw"]),
    ("invert", TEXTS["f_invert"]),
]

EFFECTS = [
    ("none", TEXTS["e_none"]),
    ("emitter", TEXTS["e_emitter"]),
    ("wave", TEXTS["e_wave"]),
    ("fire", TEXTS["e_fire"]),
    ("snow", TEXTS["e_snow"]),
    ("snow_reverse", TEXTS["e_snow_reverse"]),
]

CLOCK_TEXTS = {
    "pt": {
        "enable": "Data/Hora",
        "element_lbl": "Elemento:",
        "color_lbl": "Cor:",
        "size_lbl": "Tamanho:",
        "time_fmt_lbl": "Hora:",
        "date_fmt_lbl": "Data:",
        "weekday_fmt_lbl": "Dia da semana:",
        "lang_lbl": "Idioma:",
        "swap_md_lbl": "Inverte dia/mês (EN)",
        "parts": {
            "hour": "Hora",
            "minute": "Minuto",
            "day": "Dia",
            "month": "Mês",
            "year": "Ano",
            "weekday": "Dia da semana",
        },
        "time_formats": {
            "hh:mm": "09:21",
            "hh_hs_mm_min": "09hs21min",
        },
        "date_formats": {
            "day_month_year_no_de": "23 dezembro de 2026",
            "day_de_month_de_year": "23 de dezembro de 2026",
            "numeric_slash": "23/12/26",
            "numeric_dot": "23.12.26",
            "stacked_3lines": "23 / 12 / 26 (3 linhas)",
        },
        "weekday_formats": {
            "long": "quarta-feira",
            "ordinal": "4ª",
        },
    },
    "es": {
        "enable": "Fecha/Hora",
        "element_lbl": "Elemento:",
        "color_lbl": "Color:",
        "size_lbl": "Tamaño:",
        "time_fmt_lbl": "Hora:",
        "date_fmt_lbl": "Fecha:",
        "weekday_fmt_lbl": "Día de la semana:",
        "lang_lbl": "Idioma:",
        "swap_md_lbl": "Invertir mes/día (EN)",
        "parts": {
            "hour": "Hora",
            "minute": "Minuto",
            "day": "Día",
            "month": "Mes",
            "year": "Año",
            "weekday": "Día de la semana",
        },
        "time_formats": {
            "hh:mm": "09:21",
            "hh_hs_mm_min": "09hs21min",
        },
        "date_formats": {
            "day_month_year_no_de": "23 diciembre de 2026",
            "day_de_month_de_year": "23 de diciembre de 2026",
            "numeric_slash": "23/12/26",
            "numeric_dot": "23.12.26",
            "stacked_3lines": "23 / 12 / 26 (3 líneas)",
        },
        "weekday_formats": {
            "long": "miércoles",
            "ordinal": "3.º",
        },
    },
    "en": {
        "enable": "Date/Time",
        "element_lbl": "Element:",
        "color_lbl": "Color:",
        "size_lbl": "Size:",
        "time_fmt_lbl": "Time:",
        "date_fmt_lbl": "Date:",
        "weekday_fmt_lbl": "Weekday:",
        "lang_lbl": "Language:",
        "swap_md_lbl": "Swap month/day (EN)",
        "parts": {
            "hour": "Hour",
            "minute": "Minute",
            "day": "Day",
            "month": "Month",
            "year": "Year",
            "weekday": "Weekday",
        },
        "time_formats": {
            "hh:mm": "09:21",
            "hh_hs_mm_min": "09hs21min",
        },
        "date_formats": {
            "day_month_year_no_de": "December 23, 2026",
            "day_de_month_de_year": "23 of December, 2026",
            "numeric_slash": "12/23/26",
            "numeric_dot": "12.23.26",
            "stacked_3lines": "12 / 23 / 26 (3 lines)",
        },
        "weekday_formats": {
            "long": "Wednesday",
            "ordinal": "3rd",
        },
    },
}


def get_clock_texts(lang: str | None = None) -> dict:
    code = (lang or get_lang() or "en").lower()
    if code.startswith("pt"):
        code = "pt"
    elif code.startswith("es"):
        code = "es"
    else:
        code = "en"
    return CLOCK_TEXTS[code]

