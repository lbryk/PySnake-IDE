# palette.py
import tkinter as tk
from tkinter import ttk
from tiles import PaletteTile

class ScrollableGrid(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, highlightthickness=0)
        self.inner = ttk.Frame(self.canvas)
        self.vbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vbar.set)

        self.canvas.grid(row=0, column=0, sticky="nsew"); self.vbar.grid(row=0, column=1, sticky="ns")
        self.grid_rowconfigure(0, weight=1); self.grid_columnconfigure(0, weight=1)

        self.window_id = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(self.window_id, width=e.width))

class PalettePanel(ttk.Frame):
    def __init__(self, parent, tk_defs, ttk_defs, on_tile_select):
        super().__init__(parent)
        self._on_tile_select = on_tile_select
        self._selected_tile = None

        # Search
        s = ttk.Frame(self); s.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(s, text="Search:").pack(side=tk.LEFT, padx=(0, 6))
        self.query = tk.StringVar()
        e = ttk.Entry(s, textvariable=self.query); e.pack(side=tk.LEFT, fill=tk.X, expand=True)
        e.bind("<KeyRelease>", lambda _e: self._filter())

        # Notebook
        self.nb = ttk.Notebook(self); self.nb.pack(fill=tk.BOTH, expand=True)
        # tk
        self.tab_tk = ttk.Frame(self.nb); self.nb.add(self.tab_tk, text="Tkinter")
        self.grid_tk = ScrollableGrid(self.tab_tk); self.grid_tk.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
        self.tiles_tk = self._make_tiles(self.grid_tk.inner, tk_defs)
        # ttk
        self.tab_ttk = ttk.Frame(self.nb); self.nb.add(self.tab_ttk, text="ttk")
        self.grid_ttk = ScrollableGrid(self.tab_ttk); self.grid_ttk.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
        self.tiles_ttk = self._make_tiles(self.grid_ttk.inner, ttk_defs)

        self._layout(self.tiles_tk); self._layout(self.tiles_ttk)

    @property
    def selected_tile(self): return self._selected_tile

    def _select(self, tile: PaletteTile):
        if self._selected_tile and self._selected_tile is not tile:
            self._selected_tile._set_highlight(False)
        self._selected_tile = tile; tile._set_highlight(True)
        self._on_tile_select(tile)

    def _make_tiles(self, parent, defs):
        ts = []
        for fam, name, p, m in defs:
            ts.append(PaletteTile(parent, fam, name, p, m, on_select=self._select))
        return ts

    def _layout(self, tiles, cols=2, pad=6):
        for i, t in enumerate(tiles):
            r, c = divmod(i, cols); t.grid(row=r, column=c, padx=pad, pady=pad, sticky="nsew")
        if tiles:
            parent = tiles[0].master
            for c in range(cols): parent.grid_columnconfigure(c, weight=1)

    def _filter(self):
        q = self.query.get().strip().lower()
        def apply(lst):
            for t in lst:
                name = f"{t.family}.{t.name}".lower()
                (t.grid() if (not q or q in name) else t.grid_remove())
        apply(self.tiles_tk); apply(self.tiles_ttk)
        
        
    def clear_selection(self):
        """Od-uzbrój wybór w palecie (koniec trybu wstawiania)."""
        if self._selected_tile:
            self._selected_tile._set_highlight(False)
            self._selected_tile = None
