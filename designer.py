# designer.py
import tkinter as tk
from tkinter import ttk
from typing import Optional, Dict, Callable

from common import (WIN_TITLE_BG, WIN_TITLE_TXT, WIN_BORDER,
                    SETTINGS, MIN_WIDGET_W, MIN_WIDGET_H, HANDLE_SIZE,
                    snap, clamp)
from commands import UndoRedo, MoveResizeCmd, Geometry

FORM_SENTINEL = "__form__"

def _supports_option(widget, option: str) -> bool:
    try:
        widget.cget(option)
        return True
    except Exception:
        return False


class Designer(ttk.Frame):
    """
    Canvas z pseudo-oknem + client_frame.
    - wstawianie, zaznaczanie, uchwyty (resize), przeciąganie, z-order, undo/redo
    - auto-sync do Inspektora (geometria + wartości)
    - NOWE: edycja in-place etykiety tekstowej po dwukliku (jak w IDE)
    """
    def __init__(self, parent,
                 get_place_builder: Callable[[], Optional[Callable]],
                 on_status: Callable[[str], None],
                 on_selection_changed: Callable[[Optional[object]], None],
                 on_widget_created: Callable[[tk.Widget], None],
                 on_widget_deleted: Callable[[tk.Widget], None],
                 on_widget_geometry: Optional[Callable[[tk.Widget], None]] = None,
                 on_widget_value: Optional[Callable[[tk.Widget], None]] = None):
        super().__init__(parent)

        self.get_place_builder = get_place_builder
        self.on_status = on_status
        self.on_selection_changed = on_selection_changed
        self.on_widget_created = on_widget_created
        self.on_widget_deleted = on_widget_deleted
        self.on_widget_geometry = on_widget_geometry
        self.on_widget_value = on_widget_value

        self.canvas = tk.Canvas(self, bg="#f7f7fb", highlightthickness=1, highlightbackground=WIN_BORDER)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", self._redraw)

        # --- stan Formy ---
        self.form_title = "Form1"
        self.form_w = 780
        self.form_h = 520
        self.form_show_min = True
        self.form_show_max = True
        self.form_show_close = True
        self.form_bg = "#ffffff"

        self.window_geom = (80, 60, self.form_w, self.form_h)  # x,y,w,h

        # styl tła obszaru klienta
        self._style = ttk.Style(self)
        self._client_style_name = "DesignerClient.TFrame"
        self._style.configure(self._client_style_name, background=self.form_bg)

        self.client_frame = ttk.Frame(self, style=self._client_style_name)
        self.client_win_id = None

        # wybór formy
        self.canvas.bind("<Button-1>", self._possible_form_click)
        self.client_frame.bind("<Button-1>", self._client_click_router)

        self._selected_widget: Optional[tk.Widget] = None
        self._handles: Dict[str, tk.Frame] = {}

        # inline editor
        self._inline_editor: Optional[tk.Entry] = None
        self._inline_target: Optional[tk.Widget] = None
        self._inline_before_text: Optional[str] = None

        # skróty
        self.client_frame.focus_set()
        self.client_frame.bind_all("<Escape>", lambda e: (self._cancel_inline_if_any() or self._clear_selection()))
        self.client_frame.bind_all("<Delete>", lambda e: self.delete_selected())
        self.client_frame.bind_all("<Control-d>", lambda e: self.duplicate_selected())
        self.client_frame.bind_all("<Control-D>", lambda e: self.duplicate_selected())
        self.client_frame.bind_all("<Control-z>", lambda e: self.undo())
        self.client_frame.bind_all("<Control-y>", lambda e: self.redo())
        for key, dx, dy in [("Left",-1,0),("Right",1,0),("Up",0,-1),("Down",0,1)]:
            self.client_frame.bind_all(f"<{key}>", lambda e, dx=dx,dy=dy: self.nudge(dx,dy,step=1))
            self.client_frame.bind_all(f"<Shift-{key}>", lambda e, dx=dx,dy=dy: self.nudge(dx,dy,step=8))
        self.client_frame.bind_all("<Prior>", lambda e: self.raise_selected())
        self.client_frame.bind_all("<Next>", lambda e: self.lower_selected())
        self.client_frame.bind_all("<Home>", lambda e: self.to_front())
        self.client_frame.bind_all("<End>", lambda e: self.to_back())

        self.history = UndoRedo()

    # ---------------- drawing ----------------
    def _redraw(self, event=None):
        self.canvas.delete("grid_dot"); self.canvas.delete("window_frame")

        W = self.canvas.winfo_width(); H = self.canvas.winfo_height()
        step = SETTINGS.grid_step
        for x in range(0, W, step):
            for y in range(0, H, step):
                self.canvas.create_rectangle(x, y, x+1, y+1, fill="#d7dbe8", outline="", tags="grid_dot")

        win_w = clamp(self.form_w, 300, max(300, W - 80))
        win_h = clamp(self.form_h, 240, max(240, H - 80))
        win_x = (W - win_w)//2; win_y = (H - win_h)//2
        self.window_geom = (win_x, win_y, win_w, win_h)

        x, y, w, h = self.window_geom
        title_h = 36; brd = 2

        # titlebar
        self.canvas.create_rectangle(x, y, x+w, y+title_h, fill=WIN_TITLE_BG,
                                     outline=WIN_BORDER, width=brd, tags=("window_frame","titlebar"))
        self.canvas.create_text(x+12, y+title_h//2, text=self.form_title, fill=WIN_TITLE_TXT,
                                anchor="w", font=("Segoe UI", 10, "bold"), tags=("window_frame","titlebar"))

        # przyciski (ikony)
        btn_w, btn_h, pad = 14, 14, 8
        bx = x + w - pad; by = y + (title_h - btn_h)//2
        icon_pad = 4

        if self.form_show_close:
            self.canvas.create_rectangle(bx - btn_w, by, bx, by+btn_h,
                                         fill="#d9534f", outline=WIN_BORDER,
                                         tags=("window_frame","titlebar"))
            self.canvas.create_line(bx - btn_w + icon_pad, by + icon_pad,
                                    bx - icon_pad, by + btn_h - icon_pad,
                                    fill="white", width=2, tags=("window_frame","titlebar"))
            self.canvas.create_line(bx - btn_w + icon_pad, by + btn_h - icon_pad,
                                    bx - icon_pad, by + icon_pad,
                                    fill="white", width=2, tags=("window_frame","titlebar"))
        bx -= (btn_w + 6)

        if self.form_show_max:
            self.canvas.create_rectangle(bx - btn_w, by, bx, by+btn_h,
                                         fill="#e9ecef", outline=WIN_BORDER,
                                         tags=("window_frame","titlebar"))
            self.canvas.create_rectangle(bx - btn_w + icon_pad, by + icon_pad,
                                         bx - icon_pad, by + btn_h - icon_pad,
                                         outline="#1e1e1e", width=2, tags=("window_frame","titlebar"))
        bx -= (btn_w + 6)

        if self.form_show_min:
            self.canvas.create_rectangle(bx - btn_w, by, bx, by+btn_h,
                                         fill="#e9ecef", outline=WIN_BORDER,
                                         tags=("window_frame","titlebar"))
            self.canvas.create_line(bx - btn_w + icon_pad, by + btn_h - icon_pad + 1,
                                    bx - icon_pad, by + btn_h - icon_pad + 1,
                                    fill="#1e1e1e", width=2, tags=("window_frame","titlebar"))

        # frame + client
        client_x = x + brd; client_y = y + title_h
        client_w = w - 2*brd; client_h = h - title_h - brd
        self.canvas.create_rectangle(x, y, x+w, y+h, outline=WIN_BORDER, width=brd, tags="window_frame")
        self.canvas.create_rectangle(client_x, client_y, client_x+client_w, client_y+client_h,
                                     fill=self.form_bg, outline=WIN_BORDER, width=1, tags="window_frame")

        if self.client_win_id is None:
            self.client_win_id = self.canvas.create_window(client_x, client_y, width=client_w, height=client_h,
                                                           window=self.client_frame, anchor="nw")
        else:
            self.canvas.coords(self.client_win_id, client_x, client_y)
            self.canvas.itemconfigure(self.client_win_id, width=client_w, height=client_h)

        if self._selected_widget:
            self._update_handles_positions()

        # jeśli edytor in-place jest aktywny – doskaluj go do nowej pozycji
        if self._inline_editor and self._inline_target:
            self._position_inline_editor()

    # ---------------- interactions ----------------
    def _possible_form_click(self, event):
        item = self.canvas.find_withtag("current")
        if item and "titlebar" in self.canvas.gettags(item[0]):
            self._cancel_inline_if_any()
            self._clear_selection()
            self.on_selection_changed(FORM_SENTINEL)

    def _client_click_router(self, event):
        builder = self.get_place_builder()
        if builder:
            self._cancel_inline_if_any()
            self._place_widget(event, builder)
        else:
            if event.widget is self.client_frame:
                self._cancel_inline_if_any()
                self._clear_selection()
                self.on_selection_changed(FORM_SENTINEL)

    def _place_widget(self, event, builder):
        x, y = snap(event.x), snap(event.y)
        w = builder(self.client_frame)
        w.update_idletasks()
        pw = max(MIN_WIDGET_W, w.winfo_reqwidth())
        ph = max(MIN_WIDGET_H, w.winfo_reqheight())

        def create_and_place():
            w.place(x=x, y=y, width=pw, height=ph)
            self._make_draggable(w); self._bind_select(w); self._attach_live_monitors(w)
            return w

        def destroy_it(target):
            try: target.place_forget(); target.destroy()
            except: pass

        self.history.run(type("C",(object,),{"do": lambda s: create_and_place(), "undo": lambda s: destroy_it(w)})())
        self._select_widget(w)
        self.on_widget_created(w)
        self.on_status(f"Wstawiono {w.__class__.__name__} @ ({x},{y})")

    # selection
    def _bind_select(self, w: tk.Widget):
        # zaznaczanie
        w.bind("<Button-1>", lambda e, ww=w: self._select_widget(ww), add="+")
        w.bind("<Button-1>", lambda e: e.widget.focus_set(), add="+")
        # DWUKLIK = edycja in-place (jeśli widget ma 'text')
        w.bind("<Double-Button-1>", lambda e, ww=w: self._begin_inline_edit(ww) or "break", add="+")
        # pojedynczy Enter nie wywoła komendy – na wszelki wypadek
        if hasattr(w, "configure"):
            try: w.configure(command=lambda: None)
            except Exception: pass

    def _select_widget(self, w: Optional[tk.Widget]):
        if self._selected_widget is w: return
        self._cancel_inline_if_any()
        self._clear_selection()
        self._selected_widget = w
        self._create_handles(); self._update_handles_positions()
        self.on_selection_changed(w)
        if w and callable(self.on_widget_geometry):
            try: self.on_widget_geometry(w)
            except: pass

    def _clear_selection(self):
        for h in self._handles.values():
            try: h.destroy()
            except: pass
        self._handles.clear()
        self._selected_widget = None

    # handles/geometry
    def _create_handles(self):
        if not self._selected_widget: return
        curs = {"nw":"top_left_corner","n":"top_side","ne":"top_right_corner",
                "w":"left_side","e":"right_side","sw":"bottom_left_corner","s":"bottom_side","se":"bottom_right_corner"}
        for name in ("nw","n","ne","w","e","sw","s","se"):
            h = tk.Frame(self.client_frame, bg="#1f6feb", width=HANDLE_SIZE, height=HANDLE_SIZE, cursor=curs[name])
            h._handle = name
            h.bind("<Button-1>", self._start_resize)
            h.bind("<B1-Motion>", self._do_resize)
            h.bind("<ButtonRelease-1>", self._end_resize)
            self._handles[name] = h

    def _geom(self, w: tk.Widget):
        info = w.place_info()
        x = int(float(info.get("x", 0))); y = int(float(info.get("y", 0)))
        width = int(float(info.get("width", w.winfo_width())))
        height = int(float(info.get("height", w.winfo_height())))
        return Geometry(x,y,width,height)

    def _apply_geom(self, w: tk.Widget, g: Geometry):
        cx, cy, cw, ch = self._client_bounds()
        x = clamp(snap(g.x), 0, cw - MIN_WIDGET_W)
        y = clamp(snap(g.y), 0, ch - MIN_WIDGET_H)
        w_ = max(MIN_WIDGET_W, g.w); h_ = max(MIN_WIDGET_H, g.h)
        w.place_configure(x=x, y=y, width=w_, height=h_)
        self._update_handles_positions()
        if callable(self.on_widget_geometry):
            try: self.on_widget_geometry(w)
            except: pass

    def _client_bounds(self):
        return (0,0, self.client_frame.winfo_width(), self.client_frame.winfo_height())

    def _update_handles_positions(self):
        if not self._selected_widget or not self._handles: return
        g = self._geom(self._selected_widget)
        s = HANDLE_SIZE
        centers = {
            "nw": (g.x, g.y), "n": (g.x+g.w//2, g.y), "ne": (g.x+g.w, g.y),
            "w": (g.x, g.y+g.h//2), "e": (g.x+g.w, g.y+g.h//2),
            "sw": (g.x, g.y+g.h), "s": (g.x+g.w//2, g.y+g.h), "se": (g.x+g.w, g.y+g.h)
        }
        for name,(cx,cy) in centers.items():
            self._handles[name].place(x=cx-s//2, y=cy-s//2, width=s, height=s)

    # resize
    def _start_resize(self, e):
        if not self._selected_widget: return
        self._cancel_inline_if_any()
        self._rs = {"h": e.widget._handle, "start": (e.x_root, e.y_root), "before": self._geom(self._selected_widget)}
        self.on_status(f"Skalowanie ({self._rs['h']})...")

    def _do_resize(self, e):
        if not self._selected_widget or not hasattr(self, "_rs"): return
        dx = e.x_root - self._rs["start"][0]; dy = e.y_root - self._rs["start"][1]
        g = self._rs["before"]
        x,y,w,h = g.x, g.y, g.w, g.h
        hname = self._rs["h"]
        if "e" in hname: w = w + dx
        if "s" in hname: h = h + dy
        if "w" in hname: x = x + dx; w = w - dx
        if "n" in hname: y = y + dy; h = h - dy
        self._apply_geom(self._selected_widget, Geometry(x,y,w,h))

    def _end_resize(self, _):
        if not self._selected_widget or not hasattr(self, "_rs"): return
        before = self._rs["before"]; after = self._geom(self._selected_widget)
        self.history.run(MoveResizeCmd(self._selected_widget, self._apply_geom, before, after))
        delattr(self, "_rs")
        self.on_status("Gotowe")

    # drag widget
    def _make_draggable(self, w):
        w._drag = {"x":0,"y":0}
        def start(e): 
            self._cancel_inline_if_any()
            w._drag["x"]=e.x; w._drag["y"]=e.y; self.on_status("Przeciąganie...")
        def move(e):
            g = self._geom(w)
            nx = g.x + (e.x - w._drag["x"])
            ny = g.y + (e.y - w._drag["y"])
            self._apply_geom(w, Geometry(nx,ny,g.w,g.h))
        def end(_):
            if hasattr(self, "_drag_before"):
                self.history.run(MoveResizeCmd(w, self._apply_geom, self._drag_before, self._geom(w)))
            self.on_status("Gotowe")
        w.bind("<Button-1>", lambda e, ww=w: self._select_widget(ww), add="+")
        w.bind("<Button-1>", lambda e, ww=w: setattr(self, "_drag_before", self._geom(ww)), add="+")
        w.bind("<Button-1>", start, add="+")
        w.bind("<B1-Motion>", move, add="+")
        w.bind("<ButtonRelease-1>", end, add="+")

    # monitory wartości
    def _attach_live_monitors(self, w: tk.Widget):
        from tkinter import ttk as _ttk
        def ping_value(_=None):
            if callable(self.on_widget_value):
                try: self.on_widget_value(w)
                except: pass
        if isinstance(w, (tk.Entry,)):
            w.bind("<KeyRelease>", ping_value, add="+")
        if isinstance(w, tk.Text):
            w.bind("<KeyRelease>", ping_value, add="+")
        if isinstance(w, tk.Listbox):
            w.bind("<<ListboxSelect>>", ping_value, add="+")
        if isinstance(w, _ttk.Combobox):
            w.bind("<<ComboboxSelected>>", ping_value, add="+")
            w.bind("<KeyRelease>", ping_value, add="+")
        if isinstance(w, (tk.Scale, _ttk.Scale)):
            w.bind("<B1-Motion>", ping_value, add="+")
            w.bind("<ButtonRelease-1>", ping_value, add="+")
        if isinstance(w, (tk.Spinbox, _ttk.Spinbox)):
            w.bind("<KeyRelease>", ping_value, add="+")
            w.bind("<ButtonRelease-1>", ping_value, add="+")

    # keyboard actions
    def nudge(self, dx, dy, step=1):
        if not self._selected_widget: return
        g = self._geom(self._selected_widget)
        before = Geometry(g.x,g.y,g.w,g.h)
        nx = g.x + dx*step; ny = g.y + dy*step
        self._apply_geom(self._selected_widget, Geometry(nx,ny,g.w,g.h))
        after = self._geom(self._selected_widget)
        self.history.run(MoveResizeCmd(self._selected_widget, self._apply_geom, before, after))

    def delete_selected(self):
        if not self._selected_widget: return
        self._cancel_inline_if_any()
        w = self._selected_widget
        geometry = self._geom(w)
        cls = w.__class__
        parent = w.master
        def recreate():
            ww = cls(parent); ww.place(x=geometry.x, y=geometry.y, width=geometry.w, height=geometry.h)
            self._make_draggable(ww); self._bind_select(ww); self._attach_live_monitors(ww); return ww
        def destroy():
            try: w.place_forget(); w.destroy()
            except: pass
        self.history.run(type("C",(object,),{"do": lambda s: destroy(), "undo": lambda s: recreate()})())
        self.on_widget_deleted(w); self._clear_selection()

    def duplicate_selected(self):
        if not self._selected_widget: return
        self._cancel_inline_if_any()
        w = self._selected_widget; g = self._geom(w); cls = w.__class__; parent = w.master
        def create():
            ww = cls(parent)
            try: ww.configure(text=getattr(w, "cget", lambda k:"")("text"))
            except: pass
            ww.place(x=g.x+snap(16), y=g.y+snap(16), width=g.w, height=g.h)
            self._make_draggable(ww); self._bind_select(ww); self._attach_live_monitors(ww); self.on_widget_created(ww)
            return ww
        self.history.run(type("C",(object,),{"do": lambda s: create(), "undo": lambda s: None})())

    # z-order
    def raise_selected(self):  self._selected_widget and self._selected_widget.lift()
    def lower_selected(self):  self._selected_widget and self._selected_widget.lower()
    def to_front(self):        self._selected_widget and self._selected_widget.lift()
    def to_back(self):         self._selected_widget and self._selected_widget.lower()

    # undo/redo
    def undo(self): self.history.undo()
    def redo(self): self.history.redo()

    # public helper dla inspektora
    def refresh_handles_for(self, w: tk.Widget):
        """Wywoływane po Apply z Inspektora – odśwież pozycje uchwytów/edytora."""
        if self._selected_widget is w:
            self._update_handles_positions()
        if self._inline_target is w:
            self._position_inline_editor()

    # --- API dla Inspektora: FORM ---
    def get_form_state(self):
        return {
            "title": self.form_title,
            "width": self.form_w,
            "height": self.form_h,
            "show_min": self.form_show_min,
            "show_max": self.form_show_max,
            "show_close": self.form_show_close,
            "bg": self.form_bg,
        }

    def _set_form_bg(self, color: str):
        self.form_bg = color
        try:
            self._style.configure(self._client_style_name, background=self.form_bg)
        except Exception:
            pass

    def apply_form_settings(self, **kwargs):
        self.form_title = kwargs.get("title", self.form_title)
        self.form_w = int(kwargs.get("width", self.form_w))
        self.form_h = int(kwargs.get("height", self.form_h))
        self.form_show_min = bool(kwargs.get("show_min", self.form_show_min))
        self.form_show_max = bool(kwargs.get("show_max", self.form_show_max))
        self.form_show_close = bool(kwargs.get("show_close", self.form_show_close))
        if "bg" in kwargs and str(kwargs["bg"]).strip():
            self._set_form_bg(str(kwargs["bg"]).strip())
        self._redraw()

    # ----------- IN-PLACE EDITING -----------
    def _begin_inline_edit(self, w: tk.Widget):
        """Dwuklik – rozpocznij edycję jeśli kontrolka ma 'text'."""
        if not _supports_option(w, "text"):
            return
        self._select_widget(w)  # pewność, że zaznaczony
        self._inline_target = w
        try:
            self._inline_before_text = w.cget("text")
        except Exception:
            self._inline_before_text = ""

        # zbuduj Entry nad kontrolką
        if self._inline_editor:
            try: self._inline_editor.destroy()
            except: pass
        e = tk.Entry(self.client_frame, bd=1, relief="solid")
        # dopasuj czcionkę jeśli jest
        try:
            e.configure(font=w.cget("font"))
        except Exception:
            pass
        e.insert(0, self._inline_before_text or "")
        self._inline_editor = e

        # bindy akceptacji/anulowania
        e.bind("<Return>", lambda _ev: self._commit_inline_edit())
        e.bind("<Escape>", lambda _ev: self._cancel_inline_if_any())
        e.bind("<FocusOut>", lambda _ev: self._commit_inline_edit())
        self._position_inline_editor()
        e.focus_set()
        e.selection_range(0, tk.END)
        # nie „klikaj” przycisku
        return "break"

    def _position_inline_editor(self):
        """Ustaw Entry w miejscu docelowego widgetu."""
        if not (self._inline_editor and self._inline_target):
            return
        g = self._geom(self._inline_target)
        pad = 2
        self._inline_editor.place(x=g.x, y=g.y, width=max(20, g.w - pad), height=max(20, g.h - pad))

    def _commit_inline_edit(self):
        if not (self._inline_editor and self._inline_target):
            return
        new_text = self._inline_editor.get()
        target = self._inline_target
        before = self._inline_before_text

        def _do():
            try: target.configure(text=new_text)
            except Exception: pass
            if callable(self.on_widget_value):
                try: self.on_widget_value(target)
                except: pass

        def _undo():
            try: target.configure(text=before)
            except Exception: pass
            if callable(self.on_widget_value):
                try: self.on_widget_value(target)
                except: pass

        # historia jako pojedyncze polecenie
        self.history.run(type("C",(object,),{"do": lambda s: _do(), "undo": lambda s: _undo()})())
        try: self._inline_editor.destroy()
        except: pass
        self._inline_editor = None
        self._inline_target = None
        self._inline_before_text = None
        # odśwież uchwyty (na wypadek zmiany rozmiaru wymagania)
        self._update_handles_positions()
        self.on_status("Zmieniono napis.")

    def _cancel_inline_if_any(self):
        if self._inline_editor:
            try: self._inline_editor.destroy()
            except: pass
            self._inline_editor = None
            self._inline_target = None
            self._inline_before_text = None
            self.on_status("Anulowano edycję.")
            return True
        return False
