# common.py
import tkinter as tk
from tkinter import ttk

# Kolory / stałe
CLR_BG          = "#eff3f9"
CLR_PANEL       = "#ffffff"
CLR_HEADER      = "#e6eef9"
CLR_HEADER_TXT  = "#1f4e93"
CLR_BORDER      = "#c9d5ea"
CLR_TOOLBG      = "#eaf0f8"
CLR_STATUS_BG   = "#edf2fa"
CLR_STATUS_TXT  = "#334155"
CLR_TILE_BG     = "#ffffff"
CLR_TILE_HL     = "#c7ddff"

WIN_TITLE_BG    = "#1f6feb"
WIN_TITLE_TXT   = "#ffffff"
WIN_BORDER      = "#88a9e6"

MIN_WIDGET_W    = 40
MIN_WIDGET_H    = 24
HANDLE_SIZE     = 8

class Settings:
    def __init__(self):
        self.grid_step = 8
        self.snap_on = True

SETTINGS = Settings()

def snap(v: int) -> int:
    return (v // SETTINGS.grid_step) * SETTINGS.grid_step if SETTINGS.snap_on else v

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def titled_panel(parent, title: str):
    outer = ttk.Frame(parent, padding=0, style="Panel.Outer.TFrame")
    header = ttk.Frame(outer, padding=(8, 4), style="Panel.Header.TFrame")
    ttk.Label(header, text=title, style="Panel.Header.TLabel").pack(side=tk.LEFT)
    header.pack(fill=tk.X)
    body = ttk.Frame(outer, padding=6, style="Panel.Body.TFrame")
    body.pack(fill=tk.BOTH, expand=True)
    return outer, body
