# styles.py
import tkinter as tk
from tkinter import ttk
from common import (CLR_BORDER, CLR_HEADER, CLR_HEADER_TXT, CLR_PANEL,
                    CLR_TOOLBG, CLR_STATUS_BG, CLR_STATUS_TXT,
                    CLR_TILE_BG, CLR_TILE_HL)

def apply_styles(root: tk.Misc):
    style = ttk.Style(root)
    try:
        style.theme_use("vista")
    except tk.TclError:
        style.theme_use("clam")

    style.configure("Panel.Outer.TFrame", background=CLR_BORDER)
    style.configure("Panel.Header.TFrame", background=CLR_HEADER)
    style.configure("Panel.Header.TLabel", background=CLR_HEADER,
                    foreground=CLR_HEADER_TXT, font=("Segoe UI", 9, "bold"))
    style.configure("Panel.Body.TFrame", background=CLR_PANEL)
    style.configure("Toolbar.TFrame", background=CLR_TOOLBG)
    style.configure("Status.TFrame", background=CLR_STATUS_BG)
    style.configure("Status.TLabel", background=CLR_STATUS_BG, foreground=CLR_STATUS_TXT)

    # Kafelki palety
    style.configure("Tile.TFrame", background=CLR_TILE_BG)
    style.configure("Tile.Selected.TFrame", background=CLR_TILE_HL)
