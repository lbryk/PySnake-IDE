# tiles.py
import tkinter as tk
from tkinter import ttk

class PaletteTile(ttk.Frame):
    def __init__(self, parent, family: str, name: str,
                 preview_builder, place_builder, on_select):
        super().__init__(parent, padding=6, style="Tile.TFrame")
        self.family = family
        self.name = name
        self.preview_builder = preview_builder
        self.place_builder = place_builder
        self.on_select = on_select
        self.selected = False

        self.config(borderwidth=1, relief="solid")
        self._set_highlight(False)

        holder = ttk.Frame(self); holder.pack(fill=tk.BOTH, expand=True)
        try:
            w = preview_builder(holder)
        except Exception as e:
            w = ttk.Label(holder, text=f"{family}.{name}\n({e})", justify="center")

        if isinstance(w, tk.Text): w.config(height=3, width=16, state="disabled")
        elif isinstance(w, tk.Listbox): w.config(height=4)
        elif isinstance(w, ttk.Treeview): w.config(height=4)

        if hasattr(w, "pack"): w.pack(fill=tk.BOTH, expand=True)
        cap = ttk.Label(self, text=f"{family}.{name}", anchor="center")
        cap.pack(fill=tk.X, pady=(6, 0))

        for b in (self, cap, holder, w):
            if hasattr(b, "bind"):
                b.bind("<Button-1>", self._click)

    def _click(self, _): self.on_select(self)
    def _set_highlight(self, st: bool):
        self.selected = st
        self.configure(style="Tile.Selected.TFrame" if st else "Tile.TFrame")
