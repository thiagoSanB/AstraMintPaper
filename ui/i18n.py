import os

def get_lang():
    lang = (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or "en").lower()
    if lang.startswith("pt"): return "pt"
    if lang.startswith("es"): return "es"
    return "en"

TEXTS = {
    "pt": {
        "screen": "Monitor: Tela", "video": "Vídeo:", "select": "Selecionar vídeo...",
        "browse": "Procurar outro arquivo...", "confirm": "Confirmar", "mute": "Mudo",
        "no_audio": "Este vídeo não possui faixa de áudio",
        "filter_lbl": "Filtro (todos os monitores):", "f_none": "Normal (Sem filtro)",
        "f_warm": "Quente", "f_cold": "Frio", "f_bw": "Preto e Branco",
        "f_invert": "Inverter Cores", "bright_lbl": "Brilho:", "fps_lbl": "FPS:", "save": "Salvar",
    },
    "es": {
        "screen": "Monitor: Pantalla", "video": "Video:", "select": "Seleccionar video...",
        "browse": "Buscar otro archivo...", "confirm": "Confirmar", "mute": "Silencio",
        "no_audio": "Este video no tiene pista de audio",
        "filter_lbl": "Filtro (todos los monitores):", "f_none": "Normal (Sin filtro)",
        "f_warm": "Cálido", "f_cold": "Frío", "f_bw": "Blanco y Negro",
        "f_invert": "Invertir Colores", "bright_lbl": "Brillo:", "fps_lbl": "FPS:", "save": "Guardar",
    },
    "en": {
        "screen": "Monitor: Screen", "video": "Video:", "select": "Select video...",
        "browse": "Browse another file...", "confirm": "Confirm", "mute": "Mute",
        "no_audio": "This video has no audio track",
        "filter_lbl": "Filter (all monitors):", "f_none": "Normal (No filter)",
        "f_warm": "Warm", "f_cold": "Cold", "f_bw": "Black & White",
        "f_invert": "Invert Colors", "bright_lbl": "Brightness:", "fps_lbl": "FPS:", "save": "Save",
    },
}[get_lang()]

FILTERS = [
    ("none", TEXTS["f_none"]),
    ("warm", TEXTS["f_warm"]),
    ("cold", TEXTS["f_cold"]),
    ("bw", TEXTS["f_bw"]),
    ("invert", TEXTS["f_invert"]),
]
