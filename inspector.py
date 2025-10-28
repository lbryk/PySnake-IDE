# inspector.py
import tkinter as tk
from tkinter import ttk
from tkinter import font as tkfont
from tkinter import colorchooser

FORM_SENTINEL = "__form__"

class ScrollArea(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, highlightthickness=0)
        self.vbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vbar.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.vbar.grid(row=0, column=1, sticky="ns")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.body = ttk.Frame(self.canvas)
        self._win = self.canvas.create_window(0, 0, anchor="nw", window=self.body)
        self.body.bind("<Configure>", self._on_body_config)
        self.canvas.bind("<Configure>", self._on_canvas_config)
        self.canvas.bind_all("<MouseWheel>", self._on_wheel)

    def _on_body_config(self, _e):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_config(self, e):
        self.canvas.itemconfigure(self._win, width=e.width)

    def _on_wheel(self, e):
        self.canvas.yview_scroll(-int(e.delta/120), "units")


class InspectorPanel(ttk.Frame):
    def __init__(self, parent, on_apply_widget, on_apply_form, get_form_state):
        super().__init__(parent)
        self.on_apply_widget = on_apply_widget
        self.on_apply_form = on_apply_form
        self.get_form_state = get_form_state
        self._widget = None
        self._mode = "widget"
        self._live_after = None

        self.scroll = ScrollArea(self)
        self.scroll.pack(fill=tk.BOTH, expand=True)

        self.frm_widget = ttk.Frame(self.scroll.body)
        self.frm_form = ttk.Frame(self.scroll.body)

        self.footer = ttk.Frame(self)
        self.footer.pack(fill=tk.X, side=tk.BOTTOM)
        self.btn_apply = ttk.Button(self.footer, text="Apply", command=self._apply_clicked)
        self.btn_apply.pack(side=tk.RIGHT, padx=8, pady=6)

        self._build_widget_tab()
        self._build_form_tab()
        self._switch_to_widget()

        self._mirror_sync_job = None

    def _build_widget_tab(self):
        base = ttk.LabelFrame(self.frm_widget, text="Base")
        base.pack(fill=tk.X, padx=6, pady=6)
        base.columnconfigure(1, weight=1)

        self.vars = {
            "class": tk.StringVar(value=""),
            "text": tk.StringVar(value=""),
            "width": tk.IntVar(value=120),
            "height": tk.IntVar(value=30),
            "state": tk.StringVar(value="normal"),
            "bg": tk.StringVar(value=""),
            "fg": tk.StringVar(value=""),
            "font_family": tk.StringVar(value=""),
            "font_size": tk.IntVar(value=10),
            "anchor": tk.StringVar(value="center"),
            "justify": tk.StringVar(value="center"),
        }

        def row(r, label, editor, pad=True):
            ttk.Label(base, text=label).grid(row=r, column=0, sticky="w", padx=(0,8), pady=(6 if pad else 2, 2))
            editor.grid(row=r, column=1, sticky="ew", pady=(6 if pad else 2, 2))

        row(0, "Class", ttk.Label(base, textvariable=self.vars["class"]), pad=False)
        row(1, "Text", ttk.Entry(base, textvariable=self.vars["text"]))
        row(2, "Width", ttk.Spinbox(base, from_=10, to=4000, textvariable=self.vars["width"]))
        row(3, "Height", ttk.Spinbox(base, from_=10, to=4000, textvariable=self.vars["height"]))
        row(4, "State", ttk.Combobox(base, values=["normal","readonly","disabled"], state="readonly", textvariable=self.vars["state"]))

        bg_frame = ttk.Frame(base); row(5, "Background (bg)", bg_frame)
        self.ent_bg = ttk.Entry(bg_frame, textvariable=self.vars["bg"]); self.ent_bg.pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(bg_frame, text="🎨", width=3, command=lambda: self._pick_color(self.vars["bg"])).pack(side=tk.LEFT, padx=(6,0))

        fg_frame = ttk.Frame(base); row(6, "Font color (fg)", fg_frame)
        self.ent_fg = ttk.Entry(fg_frame, textvariable=self.vars["fg"]); self.ent_fg.pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(fg_frame, text="🎨", width=3, command=lambda: self._pick_color(self.vars["fg"])).pack(side=tk.LEFT, padx=(6,0))

        font_frame = ttk.Frame(base); font_frame.grid_columnconfigure(0, weight=1)
        row(7, "Font family", font_frame)
        try:
            families = sorted(set(tkfont.families()))
        except Exception:
            families = ["TkDefaultFont","Arial","Calibri","Helvetica","Times","Courier"]
        self.cmb_family = ttk.Combobox(font_frame, values=families, textvariable=self.vars["font_family"])
        self.cmb_family.grid(row=0, column=0, sticky="ew")

        row(8, "Font size", ttk.Spinbox(base, from_=6, to=96, textvariable=self.vars["font_size"]))

        anchors = ["center","n","ne","e","se","s","sw","w","nw"]
        row(9, "Text anchor", ttk.Combobox(base, values=anchors, state="readonly", textvariable=self.vars["anchor"]))
        row(10, "Justify (multiline)", ttk.Combobox(base, values=["left","center","right"], state="readonly", textvariable=self.vars["justify"]))

        def _trace(*_): self._schedule_live_apply()
        for v in (self.vars["text"], self.vars["width"], self.vars["height"],
                  self.vars["state"], self.vars["bg"], self.vars["fg"],
                  self.vars["font_family"], self.vars["font_size"],
                  self.vars["anchor"], self.vars["justify"]):
            v.trace_add("write", _trace)

        self.extra = ttk.LabelFrame(self.frm_widget, text="Specific")
        self.extra.pack(fill=tk.BOTH, expand=True, padx=6, pady=(0,6))
        self.extra.columnconfigure(1, weight=1)

        self._specific_kind = None
        self._spec_vars = {}

    def _build_form_tab(self):
        frm = ttk.LabelFrame(self.frm_form, text="Form")
        frm.pack(fill=tk.X, padx=6, pady=6)
        frm.columnconfigure(1, weight=1)

        self.fvars = {
            "title": tk.StringVar(value="Form1"),
            "width": tk.IntVar(value=780),
            "height": tk.IntVar(value=520),
            "show_min": tk.BooleanVar(value=True),
            "show_max": tk.BooleanVar(value=True),
            "show_close": tk.BooleanVar(value=True),
            "bg": tk.StringVar(value=""),
        }

        def rowf(r, label, editor):
            ttk.Label(frm, text=label).grid(row=r, column=0, sticky="w", padx=(0,8), pady=4)
            editor.grid(row=r, column=1, sticky="ew", pady=4)

        rowf(0, "Title", ttk.Entry(frm, textvariable=self.fvars["title"]))
        rowf(1, "Width", ttk.Spinbox(frm, from_=300, to=4000, textvariable=self.fvars["width"]))
        rowf(2, "Height", ttk.Spinbox(frm, from_=240, to=4000, textvariable=self.fvars["height"]))
        rowf(3, "Show Minimize", ttk.Checkbutton(frm, variable=self.fvars["show_min"]))
        rowf(4, "Show Maximize", ttk.Checkbutton(frm, variable=self.fvars["show_max"]))
        rowf(5, "Show Close", ttk.Checkbutton(frm, variable=self.fvars["show_close"]))
        bgf = ttk.Frame(frm)
        rowf(6, "Background (form)", bgf)
        self.ent_form_bg = ttk.Entry(bgf, textvariable=self.fvars["bg"]); self.ent_form_bg.pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(bgf, text="🎨", width=3, command=lambda: self._pick_color(self.fvars["bg"])).pack(side=tk.LEFT, padx=(6,0))

        def _ftrace(*_): self._schedule_live_apply()
        for v in self.fvars.values():
            v.trace_add("write", _ftrace)

    def show_widget(self, w_or_form):
        self._cancel_listbox_sync()
        if w_or_form == FORM_SENTINEL:
            self._switch_to_form()
            self._load_form_state()
            return

        self._switch_to_widget()
        self._widget = w_or_form

        for k, v in self.vars.items():
            if isinstance(v, tk.BooleanVar): v.set(False)
            elif isinstance(v, tk.IntVar): v.set(0)
            else: v.set("")

        try:
            cls = type(w_or_form).__name__
        except Exception:
            cls = "Widget"
        self.vars["class"].set(cls)

        try:
            info = w_or_form.place_info()
            width = int(float(info.get("width", w_or_form.winfo_width())))
            height = int(float(info.get("height", w_or_form.winfo_height())))
        except Exception:
            width = w_or_form.winfo_width() if hasattr(w_or_form, "winfo_width") else 120
            height = w_or_form.winfo_height() if hasattr(w_or_form, "winfo_height") else 30
        self.vars["width"].set(width)
        self.vars["height"].set(height)

        if self._supports_option(w_or_form, "text"):
            try: self.vars["text"].set(w_or_form.cget("text"))
            except Exception: pass

        if self._supports_option(w_or_form, "state"):
            try: self.vars["state"].set(w_or_form.cget("state"))
            except Exception: pass
        else:
            self._set_enabled(self._rows_get("State"), False)

        bg_opt = self._first_supported_option(w_or_form, ["bg","background"])
        fg_opt = self._first_supported_option(w_or_form, ["fg","foreground"])
        if bg_opt:
            try: self.vars["bg"].set(w_or_form.cget(bg_opt))
            except Exception: pass
        self._set_enabled(self.ent_bg, bool(bg_opt))
        if fg_opt:
            try: self.vars["fg"].set(w_or_form.cget(fg_opt))
            except Exception: pass
        self._set_enabled(self.ent_fg, bool(fg_opt))

        if self._supports_option(w_or_form, "font"):
            try:
                f = tkfont.Font(root=w_or_form, font=w_or_form.cget("font"))
                self.vars["font_family"].set(f.cget("family"))
                self.vars["font_size"].set(int(f.cget("size")))
            except Exception:
                pass
            self._set_enabled(self.cmb_family, True)
            self._set_enabled(self._rows_get("Font size"), True)
        else:
            self._set_enabled(self.cmb_family, False)
            self._set_enabled(self._rows_get("Font size"), False)

        if self._supports_option(w_or_form, "anchor"):
            try: self.vars["anchor"].set(str(w_or_form.cget("anchor")))
            except Exception: pass
            self._set_enabled(self._rows_get("Text anchor"), True)
        else:
            self._set_enabled(self._rows_get("Text anchor"), False)

        if self._supports_option(w_or_form, "justify"):
            try: self.vars["justify"].set(str(w_or_form.cget("justify")))
            except Exception: pass
            self._set_enabled(self._rows_get("Justify (multiline)"), True)
        else:
            self._set_enabled(self._rows_get("Justify (multiline)"), False)

        for ch in self.extra.winfo_children():
            ch.destroy()
        self._spec_vars.clear()
        self._specific_kind = None
        self._build_specific_for(w_or_form)

    def external_geometry_changed(self, w):
        if self._mode != "widget" or w is not self._widget: return
        try:
            info = w.place_info()
            width = int(float(info.get("width", w.winfo_width())))
            height = int(float(info.get("height", w.winfo_height())))
            self.vars["width"].set(width)
            self.vars["height"].set(height)
        except Exception:
            pass

    def external_value_changed(self, w):
        if self._mode != "widget" or w is not self._widget: return
        try:
            if self._supports_option(w, "text"):
                self.vars["text"].set(w.cget("text"))
        except Exception:
            pass

    def _build_specific_for(self, w):
        if isinstance(w, ttk.Progressbar):
            self._specific_kind = "progressbar"
            f = self.extra
            f.columnconfigure(1, weight=1)
            self._spec_vars["p_value"] = tk.DoubleVar(value=float(w["value"]))
            self._spec_vars["p_max"] = tk.DoubleVar(value=float(w["maximum"]))
            self._spec_vars["p_mode"] = tk.StringVar(value=str(w["mode"]))
            def row(r, label, editor):
                ttk.Label(f, text=label).grid(row=r, column=0, sticky="w", padx=(6,8), pady=4)
                editor.grid(row=r, column=1, sticky="ew", pady=4)
            row(0, "Value", ttk.Spinbox(f, from_=0, to=1_000_000, increment=1, textvariable=self._spec_vars["p_value"]))
            row(1, "Maximum", ttk.Spinbox(f, from_=1, to=1_000_000, increment=1, textvariable=self._spec_vars["p_max"]))
            row(2, "Mode", ttk.Combobox(f, state="readonly", values=["determinate","indeterminate"], textvariable=self._spec_vars["p_mode"]))
            for v in self._spec_vars.values():
                v.trace_add("write", lambda *_: self._schedule_live_apply())
            return

        if isinstance(w, tk.Listbox):
            self._specific_kind = "listbox"
            outer = self.extra
            outer.columnconfigure(0, weight=1)

            top = ttk.Frame(outer); top.grid(row=0, column=0, sticky="ew", padx=6, pady=(6,2))
            ttk.Label(top, text="Items").pack(side=tk.LEFT)
            self._spec_vars["lb_new"] = tk.StringVar()
            ent = ttk.Entry(top, textvariable=self._spec_vars["lb_new"]); ent.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(8,6))
            def _add():
                val = self._spec_vars["lb_new"].get().strip()
                if val:
                    try: w.insert(tk.END, val)
                    except Exception: pass
                    self._spec_vars["lb_new"].set("")
                    _refresh_mirror()
                    self._schedule_live_apply()
            ttk.Button(top, text="Add", command=_add).pack(side=tk.LEFT)

            mid = ttk.Frame(outer); mid.grid(row=1, column=0, sticky="nsew", padx=6, pady=(2,6))
            mid.rowconfigure(0, weight=1); mid.columnconfigure(0, weight=1)

            mirror_frame = ttk.Frame(mid)
            mirror_frame.grid(row=0, column=0, sticky="nsew")
            mirror_frame.rowconfigure(0, weight=1); mirror_frame.columnconfigure(0, weight=1)

            self._mirror = tk.Listbox(mirror_frame, height=6)
            sb = ttk.Scrollbar(mirror_frame, orient="vertical", command=self._mirror.yview)
            self._mirror.configure(yscrollcommand=sb.set)
            self._mirror.grid(row=0, column=0, sticky="nsew")
            sb.grid(row=0, column=1, sticky="ns")

            btns = ttk.Frame(mid); btns.grid(row=0, column=1, sticky="ns", padx=(6,0))

            def _refresh_mirror():
                self._mirror.delete(0, tk.END)
                try:
                    for it in w.get(0, tk.END):
                        self._mirror.insert(tk.END, it)
                except Exception:
                    pass

            def _remove_selected():
                sel = list(self._mirror.curselection())
                if not sel: return
                for idx in sorted(sel, reverse=True):
                    try: w.delete(idx)
                    except Exception: pass
                _refresh_mirror()
                self._schedule_live_apply()

            def _clear_all():
                try: w.delete(0, tk.END)
                except Exception: pass
                _refresh_mirror()
                self._schedule_live_apply()

            def _remove_on_dblclick(_e):
                _remove_selected()

            ttk.Button(btns, text="Remove", command=_remove_selected).pack(fill=tk.X, pady=(0,6))
            ttk.Button(btns, text="Clear", command=_clear_all).pack(fill=tk.X)
            self._mirror.bind("<Double-Button-1>", _remove_on_dblclick)

            _refresh_mirror()
            self._start_listbox_sync(w, _refresh_mirror)
            return

        if isinstance(w, ttk.Combobox):
            self._specific_kind = "combobox"
            f = self.extra
            f.columnconfigure(1, weight=1)
            def row(r, label, editor):
                ttk.Label(f, text=label).grid(row=r, column=0, sticky="w", padx=(6,8), pady=4)
                editor.grid(row=r, column=1, sticky="ew", pady=4)
            vals = list(w.cget("values")) if w.cget("values") else []
            self._spec_vars["cb_values"] = tk.StringVar(value=";".join(map(str, vals)))
            try:
                cur_idx = w.current()
            except Exception:
                cur_idx = -1
            self._spec_vars["cb_current"] = tk.IntVar(value=cur_idx)
            row(0, "Values (semicolon)", ttk.Entry(f, textvariable=self._spec_vars["cb_values"]))
            row(1, "Current index", ttk.Spinbox(f, from_=-1, to=10_000, increment=1, textvariable=self._spec_vars["cb_current"]))
            for v in self._spec_vars.values():
                v.trace_add("write", lambda *_: self._schedule_live_apply())
            return

        if isinstance(w, (tk.Scale, ttk.Scale)):
            self._specific_kind = "scale"
            f = self.extra
            f.columnconfigure(1, weight=1)
            def row(r, label, editor):
                ttk.Label(f, text=label).grid(row=r, column=0, sticky="w", padx=(6,8), pady=4)
                editor.grid(row=r, column=1, sticky="ew", pady=4)
            from_val = float(w.cget("from")) if self._supports_option(w, "from") else 0.0
            to_val = float(w.cget("to")) if self._supports_option(w, "to") else 100.0
            orient_val = str(w.cget("orient")) if self._supports_option(w, "orient") else "horizontal"
            self._spec_vars["sc_from"] = tk.DoubleVar(value=from_val)
            self._spec_vars["sc_to"] = tk.DoubleVar(value=to_val)
            self._spec_vars["sc_orient"] = tk.StringVar(value=orient_val)
            row(0, "From", ttk.Spinbox(f, from_=-1e6, to=1e6, increment=1, textvariable=self._spec_vars["sc_from"]))
            row(1, "To", ttk.Spinbox(f, from_=-1e6, to=1e6, increment=1, textvariable=self._spec_vars["sc_to"]))
            row(2, "Orient", ttk.Combobox(f, state="readonly", values=["horizontal","vertical"], textvariable=self._spec_vars["sc_orient"]))
            for v in self._spec_vars.values():
                v.trace_add("write", lambda *_: self._schedule_live_apply())
            return

        if isinstance(w, (tk.Spinbox, ttk.Spinbox)):
            self._specific_kind = "spinbox"
            f = self.extra
            f.columnconfigure(1, weight=1)
            def row(r, label, editor):
                ttk.Label(f, text=label).grid(row=r, column=0, sticky="w", padx=(6,8), pady=4)
                editor.grid(row=r, column=1, sticky="ew", pady=4)
            from_val = float(w.cget("from")) if self._supports_option(w, "from") else 0.0
            to_val = float(w.cget("to")) if self._supports_option(w, "to") else 10.0
            inc_val = float(w.cget("increment")) if self._supports_option(w, "increment") else 1.0
            self._spec_vars["sp_from"] = tk.DoubleVar(value=from_val)
            self._spec_vars["sp_to"] = tk.DoubleVar(value=to_val)
            self._spec_vars["sp_inc"] = tk.DoubleVar(value=inc_val)
            row(0, "From", ttk.Spinbox(f, from_=-1e6, to=1e6, increment=1, textvariable=self._spec_vars["sp_from"]))
            row(1, "To", ttk.Spinbox(f, from_=-1e6, to=1e6, increment=1, textvariable=self._spec_vars["sp_to"]))
            row(2, "Increment", ttk.Spinbox(f, from_=0.0001, to=1e6, increment=0.1, textvariable=self._spec_vars["sp_inc"]))
            for v in self._spec_vars.values():
                v.trace_add("write", lambda *_: self._schedule_live_apply())
            return

        if isinstance(w, tk.Text):
            self._specific_kind = "text"
            f = self.extra
            f.columnconfigure(1, weight=1)
            def row(r, label, editor):
                ttk.Label(f, text=label).grid(row=r, column=0, sticky="w", padx=(6,8), pady=4)
                editor.grid(row=r, column=1, sticky="ew", pady=4)
            wrap_val = str(w.cget("wrap")) if self._supports_option(w, "wrap") else "char"
            width_val = int(w.cget("width")) if self._supports_option(w, "width") else 20
            height_val = int(w.cget("height")) if self._supports_option(w, "height") else 3
            self._spec_vars["tx_wrap"] = tk.StringVar(value=wrap_val)
            self._spec_vars["tx_w"] = tk.IntVar(value=width_val)
            self._spec_vars["tx_h"] = tk.IntVar(value=height_val)
            row(0, "Wrap", ttk.Combobox(f, state="readonly", values=["none","char","word"], textvariable=self._spec_vars["tx_wrap"]))
            row(1, "Width (chars)", ttk.Spinbox(f, from_=1, to=500, textvariable=self._spec_vars["tx_w"]))
            row(2, "Height (rows)", ttk.Spinbox(f, from_=1, to=500, textvariable=self._spec_vars["tx_h"]))
            for v in self._spec_vars.values():
                v.trace_add("write", lambda *_: self._schedule_live_apply())
            return

        self._specific_kind = None

    def _rows_get(self, label_text: str):
        base = self.frm_widget.winfo_children()[0]
        for child in base.winfo_children():
            if isinstance(child, ttk.Label) and child.cget("text") == label_text:
                row = child.grid_info().get("row")
                for sib in base.grid_slaves():
                    if sib is not child and sib.grid_info().get("row") == row and sib.grid_info().get("column") == 1:
                        return sib
        return None

    def _switch_to_widget(self):
        self.frm_form.pack_forget()
        self.frm_widget.pack(fill=tk.BOTH, expand=True)
        self._mode = "widget"

    def _switch_to_form(self):
        self.frm_widget.pack_forget()
        self.frm_form.pack(fill=tk.BOTH, expand=True)
        self._mode = "form"

    def _set_enabled(self, widget, enabled: bool):
        if not widget: return
        st = "normal" if enabled else "disabled"
        try:
            if isinstance(widget, ttk.Combobox):
                widget.configure(state=("readonly" if enabled else "disabled"))
            else:
                widget.configure(state=st)
        except Exception:
            pass

    def _supports_option(self, widget, option: str) -> bool:
        try:
            widget.cget(option)
            return True
        except Exception:
            return False

    def _first_supported_option(self, widget, options):
        for o in options:
            if self._supports_option(widget, o):
                return o
        return None

    def _pick_color(self, var: tk.StringVar):
        initial = var.get() or "#ffffff"
        try:
            _rgb, hexv = colorchooser.askcolor(color=initial, title="Pick color")
            if hexv:
                var.set(hexv)
        except Exception:
            pass

    def _apply_clicked(self):
        if self._mode == "widget":
            self._apply_widget()
        else:
            self._apply_form()

    def _apply_widget(self):
        w = self._widget
        if not w: return

        try:
            w.place_configure(width=int(self.vars["width"].get()),
                              height=int(self.vars["height"].get()))
        except Exception:
            pass

        if self._supports_option(w, "text"):
            try: w.configure(text=self.vars["text"].get())
            except Exception: pass

        if self._supports_option(w, "state"):
            try: w.configure(state=self.vars["state"].get())
            except Exception: pass

        bg_opt = self._first_supported_option(w, ["bg","background"])
        if bg_opt and self.vars["bg"].get().strip():
            try: w.configure(**{bg_opt: self.vars["bg"].get().strip()})
            except Exception: pass

        fg_opt = self._first_supported_option(w, ["fg","foreground"])
        if fg_opt and self.vars["fg"].get().strip():
            try: w.configure(**{fg_opt: self.vars["fg"].get().strip()})
            except Exception: pass

        if self._supports_option(w, "font"):
            try:
                fam = self.vars["font_family"].get().strip() or None
                size = int(self.vars["font_size"].get())
                if fam is None:
                    fcur = tkfont.Font(root=w, font=w.cget("font"))
                    fam = fcur.cget("family")
                w.configure(font=(fam, size))
            except Exception:
                pass

        if self._supports_option(w, "anchor"):
            try: w.configure(anchor=self.vars["anchor"].get())
            except Exception: pass

        if self._supports_option(w, "justify"):
            try: w.configure(justify=self.vars["justify"].get())
            except Exception: pass

        if self._specific_kind == "progressbar":
            try:
                w["value"] = float(self._spec_vars["p_value"].get())
                w["maximum"] = float(self._spec_vars["p_max"].get())
                w["mode"] = self._spec_vars["p_mode"].get()
            except Exception:
                pass
        elif self._specific_kind == "combobox":
            try:
                raw = self._spec_vars["cb_values"].get()
                values = [s for s in (raw.split(";") if raw is not None else [])]
                w.configure(values=values)
                idx = int(self._spec_vars["cb_current"].get())
                if 0 <= idx < len(values):
                    w.current(idx)
            except Exception:
                pass
        elif self._specific_kind == "scale":
            try:
                w.configure(from_=float(self._spec_vars["sc_from"].get()),
                            to=float(self._spec_vars["sc_to"].get()),
                            orient=self._spec_vars["sc_orient"].get())
            except Exception:
                pass
        elif self._specific_kind == "spinbox":
            try:
                w.configure(from_=float(self._spec_vars["sp_from"].get()),
                            to=float(self._spec_vars["sp_to"].get()),
                            increment=float(self._spec_vars["sp_inc"].get()))
            except Exception:
                pass
        elif self._specific_kind == "text":
            try:
                w.configure(wrap=self._spec_vars["tx_wrap"].get())
                w.configure(width=int(self._spec_vars["tx_w"].get()))
                w.configure(height=int(self._spec_vars["tx_h"].get()))
            except Exception:
                pass

        try:
            self.on_apply_widget(w)
        except Exception:
            pass

    def _load_form_state(self):
        try:
            st = self.get_form_state()
        except Exception:
            st = {}
        self.fvars["title"].set(st.get("title", "Form1"))
        self.fvars["width"].set(int(st.get("width", 780)))
        self.fvars["height"].set(int(st.get("height", 520)))
        self.fvars["show_min"].set(bool(st.get("show_min", True)))
        self.fvars["show_max"].set(bool(st.get("show_max", True)))
        self.fvars["show_close"].set(bool(st.get("show_close", True)))
        self.fvars["bg"].set(st.get("bg", ""))

    def _apply_form(self):
        kwargs = dict(
            title=self.fvars["title"].get(),
            width=int(self.fvars["width"].get()),
            height=int(self.fvars["height"].get()),
            show_min=bool(self.fvars["show_min"].get()),
            show_max=bool(self.fvars["show_max"].get()),
            show_close=bool(self.fvars["show_close"].get()),
        )
        bg = self.fvars["bg"].get().strip()
        if bg:
            kwargs["bg"] = bg
        try:
            self.on_apply_form(**kwargs)
        except Exception:
            pass

    def _schedule_live_apply(self):
        if self._live_after:
            try: self.after_cancel(self._live_after)
            except Exception: pass
        self._live_after = self.after(180, self._live_tick)

    def _live_tick(self):
        self._live_after = None
        if self._mode == "widget" and self._widget:
            self._apply_widget()
        elif self._mode == "form":
            self._apply_form()

    def _start_listbox_sync(self, listbox_widget, refresh_cb):
        self._cancel_listbox_sync()
        last_snapshot = {"items": ()}
        def _poll():
            try:
                items = tuple(listbox_widget.get(0, tk.END))
            except Exception:
                items = ()
            if items != last_snapshot["items"]:
                last_snapshot["items"] = items
                refresh_cb()
            self._mirror_sync_job = self.after(250, _poll)
        _poll()

    def _cancel_listbox_sync(self):
        if self._mirror_sync_job:
            try:
                self.after_cancel(self._mirror_sync_job)
            except Exception:
                pass
            self._mirror_sync_job = None
