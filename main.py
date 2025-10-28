# main.py
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from common import (CLR_BG, titled_panel, SETTINGS)
from styles import apply_styles
from palette import PalettePanel
from designer import Designer, FORM_SENTINEL
from inspector import InspectorPanel
from io_ops import save_project, load_project, export_to_py

APP_TITLE = "IDE-like tkinter (live apply + auto-sync)"
MIN_W, MIN_H = 1180, 720

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE); self.minsize(MIN_W, MIN_H); self.configure(bg=CLR_BG)
        apply_styles(self)

        self._build_toolbar()

        main = ttk.Panedwindow(self, orient=tk.HORIZONTAL); main.pack(fill=tk.BOTH, expand=True, padx=6, pady=(4,2))

        # LEFT
        left = ttk.Panedwindow(main, orient=tk.VERTICAL); main.add(left, weight=1)
        self.p_structure, self.body_structure = titled_panel(left, "Structure"); left.add(self.p_structure, weight=1)
        self.p_inspector, self.body_inspector = titled_panel(left, "Object Inspector"); left.add(self.p_inspector, weight=1)

        # CENTER
        center_outer, center_body = titled_panel(main, "Designer"); main.add(center_outer, weight=3)
        self._widgets = []
        self.designer = Designer(
            center_body,
            get_place_builder=self._get_selected_place_builder,
            on_status=self._set_status,
            on_selection_changed=self._on_selection_changed,
            on_widget_created=lambda w: self._widgets.append(w),
            on_widget_deleted=lambda w: self._widgets.remove(w) if w in self._widgets else None,
            on_widget_geometry=lambda w: self.inspector.external_geometry_changed(w),
            on_widget_value=lambda w: self.inspector.external_value_changed(w),
        )
        self.designer.pack(fill=tk.BOTH, expand=True)

        # RIGHT
        right = ttk.Panedwindow(main, orient=tk.VERTICAL); main.add(right, weight=1)
        self.p_projects, self.body_projects = titled_panel(right, "Project1 - Projects"); right.add(self.p_projects, weight=1)
        self.p_palette, self.body_palette = titled_panel(right, "Palette"); right.add(self.p_palette, weight=2)

        self._build_projects()
        self._build_structure()
        self._build_palette()
        self._build_inspector()

        self._build_statusbar()
        self._build_menu()

    # MENU / TOOLBAR
    def _build_menu(self):
        m = tk.Menu(self); self.config(menu=m)
        filem = tk.Menu(m, tearoff=0)
        filem.add_command(label="Save Project...", command=self._save_project)
        filem.add_command(label="Load Project...", command=self._load_project)
        filem.add_separator()
        filem.add_command(label="Export to .py...", command=self._export_py)
        filem.add_separator()
        filem.add_command(label="Exit", command=self.destroy)
        m.add_cascade(label="File", menu=filem)

        viewm = tk.Menu(m, tearoff=0)
        self.snap_var = tk.BooleanVar(value=SETTINGS.snap_on)
        viewm.add_checkbutton(label="Snap to Grid", variable=self.snap_var, command=self._toggle_snap)
        viewm.add_command(label="Grid: 4 px", command=lambda: self._set_grid_step(4))
        viewm.add_command(label="Grid: 8 px", command=lambda: self._set_grid_step(8))
        viewm.add_command(label="Grid: 12 px", command=lambda: self._set_grid_step(12))
        viewm.add_command(label="Grid: 16 px", command=lambda: self._set_grid_step(16))
        m.add_cascade(label="View", menu=viewm)

        editm = tk.Menu(m, tearoff=0)
        editm.add_command(label="Undo (Ctrl+Z)", command=self._undo)
        editm.add_command(label="Redo (Ctrl+Y)", command=self._redo)
        editm.add_separator()
        editm.add_command(label="Delete (Del)", command=self._delete_selected)
        editm.add_command(label="Duplicate (Ctrl+D)", command=self._duplicate_selected)
        m.add_cascade(label="Edit", menu=editm)

        helpm = tk.Menu(m, tearoff=0)
        helpm.add_command(label="About", command=lambda: messagebox.showinfo("About", "IDE-like tkinter"))
        m.add_cascade(label="Help", menu=helpm)

    def _build_toolbar(self):
        tb = ttk.Frame(self, padding=(8,6), style="Toolbar.TFrame"); tb.pack(side=tk.TOP, fill=tk.X)
        ttk.Label(tb, text="Target:").pack(side=tk.LEFT, padx=(0,6))
        self.target_var = tk.StringVar(value="Windows 32-bit")
        ttk.Combobox(tb, textvariable=self.target_var, width=18,
                     values=["Windows 32-bit","Windows 64-bit","Linux x64","macOS (demo)"],
                     state="readonly").pack(side=tk.LEFT)

    # PROJECT/STRUCTURE
    def _build_projects(self):
        prj = ttk.Treeview(self.body_projects, show="tree"); prj.pack(fill=tk.BOTH, expand=True)
        g = prj.insert("", "end", text="ProjectGroup1")
        p = prj.insert(g, "end", text="Project1.exe")
        prj.insert(p, "end", text="Build Configurations (Debug)")
        prj.insert(p, "end", text="Target Platforms (Windows 32-bit)")
        prj.item(g, open=True); prj.item(p, open=True)

    def _build_structure(self):
        self.structure = ttk.Treeview(self.body_structure, show="tree", selectmode="browse")
        self.structure.pack(fill=tk.BOTH, expand=True)
        self.root_node = self.structure.insert("", "end", text="Form1")
        self.structure.item(self.root_node, open=True)

    def _add_to_structure(self, widget):
        self.structure.insert(self.root_node, "end", text=widget.__class__.__name__)

    # PALETTE
    def _build_palette(self):
        # PREVIEW + PLACE buildery
        # tk
        def p_tk_Button(ph):  import tkinter as tk; w=tk.Button(ph,text="Button"); w.config(state="disabled"); return w
        def m_tk_Button(parent): import tkinter as tk; return tk.Button(parent, text="Button")
        def p_tk_Label(ph):   import tkinter as tk; return tk.Label(ph, text="Label")
        def m_tk_Label(parent): import tkinter as tk; return tk.Label(parent, text="Label")
        def p_tk_Entry(ph):   import tkinter as tk; w=tk.Entry(ph); w.insert(0,"Entry"); w.config(state="disabled"); return w
        def m_tk_Entry(parent): import tkinter as tk; return tk.Entry(parent)
        def p_tk_Check(ph):   import tkinter as tk; w=tk.Checkbutton(ph,text="Check"); w.config(state="disabled"); return w
        def m_tk_Check(parent): import tkinter as tk; return tk.Checkbutton(parent,text="Check")
        def p_tk_Radio(ph):   import tkinter as tk; w=tk.Radiobutton(ph,text="Radio"); w.config(state="disabled"); return w
        def m_tk_Radio(parent): import tkinter as tk; return tk.Radiobutton(parent,text="Radio")
        def p_tk_Spin(ph):    import tkinter as tk; w=tk.Spinbox(ph,from_=0,to=10); w.config(state="readonly"); return w
        def m_tk_Spin(parent): import tkinter as tk; return tk.Spinbox(parent,from_=0,to=10)
        def p_tk_Scale(ph):   import tkinter as tk; w=tk.Scale(ph,from_=0,to=100,orient="horizontal"); w.config(state="disabled"); return w
        def m_tk_Scale(parent): import tkinter as tk; return tk.Scale(parent,from_=0,to=100,orient="horizontal")
        def p_tk_List(ph):    import tkinter as tk; w=tk.Listbox(ph,height=4); [w.insert(tk.END,i) for i in ("A","B","C")]; w.config(state="disabled"); return w
        def m_tk_List(parent): import tkinter as tk; return tk.Listbox(parent,height=4)
        def p_tk_Text(ph):    import tkinter as tk; w=tk.Text(ph,height=3,width=18); w.insert("1.0","Text"); w.config(state="disabled"); return w
        def m_tk_Text(parent): import tkinter as tk; return tk.Text(parent,height=3,width=24)
        def p_tk_Frame(ph):   import tkinter as tk; f=tk.Frame(ph,width=80,height=40,bg="#eef2ff"); f.pack_propagate(False); tk.Label(f,text="Frame").pack(); return f
        def m_tk_Frame(parent): import tkinter as tk; return tk.Frame(parent,width=120,height=60,bg="#eef2ff")

        # ttk
        def p_ttk_Button(ph): from tkinter import ttk; return ttk.Button(ph, text="Button", state="disabled")
        def m_ttk_Button(parent): from tkinter import ttk; return ttk.Button(parent, text="Button")
        def p_ttk_Label(ph): from tkinter import ttk; return ttk.Label(ph, text="Label")
        def m_ttk_Label(parent): from tkinter import ttk; return ttk.Label(parent, text="Label")
        def p_ttk_Entry(ph): from tkinter import ttk; w=ttk.Entry(ph); w.insert(0,"Entry"); w.state(["disabled"]); return w
        def m_ttk_Entry(parent): from tkinter import ttk; return ttk.Entry(parent)
        def p_ttk_Check(ph): from tkinter import ttk; w=ttk.Checkbutton(ph,text="Check"); w.state(["disabled"]); return w
        def m_ttk_Check(parent): from tkinter import ttk; return ttk.Checkbutton(parent,text="Check")
        def p_ttk_Radio(ph): from tkinter import ttk; w=ttk.Radiobutton(ph,text="Radio"); w.state(["disabled"]); return w
        def m_ttk_Radio(parent): from tkinter import ttk; return ttk.Radiobutton(parent,text="Radio")
        def p_ttk_Combo(ph): from tkinter import ttk; w=ttk.Combobox(ph,values=["One","Two","Three"],state="readonly"); w.current(0); return w
        def m_ttk_Combo(parent): from tkinter import ttk; return ttk.Combobox(parent,values=["One","Two","Three"])
        def p_ttk_Progress(ph): from tkinter import ttk; return ttk.Progressbar(ph,mode="determinate",value=50,length=90)
        def m_ttk_Progress(parent): from tkinter import ttk; return ttk.Progressbar(parent,mode="determinate",value=25,length=120)
        def p_ttk_Sep(ph): from tkinter import ttk; return ttk.Separator(ph,orient="horizontal")
        def m_ttk_Sep(parent): from tkinter import ttk; return ttk.Separator(parent,orient="horizontal")
        def p_ttk_Scale(ph): from tkinter import ttk; return ttk.Scale(ph,from_=0,to=100)
        def m_ttk_Scale(parent): from tkinter import ttk; return ttk.Scale(parent,from_=0,to=100)
        def p_ttk_Tree(ph): from tkinter import ttk; t=ttk.Treeview(ph,height=4); r=t.insert("", "end", text="Item"); t.insert(r,"end",text="Child"); t.item(r, open=True); return t
        def m_ttk_Tree(parent): from tkinter import ttk; t=ttk.Treeview(parent,height=6); t.insert("", "end", text="Item"); return t
        def p_ttk_Frame(ph): from tkinter import ttk; f=ttk.Frame(ph); ttk.Label(f,text="Frame").pack(); return f
        def m_ttk_Frame(parent): from tkinter import ttk; return ttk.Frame(parent,width=140,height=70)
        def p_ttk_LabFrame(ph): from tkinter import ttk; lf=ttk.Labelframe(ph,text="Group"); ttk.Label(lf,text="...").pack(); return lf
        def m_ttk_LabFrame(parent): from tkinter import ttk; return ttk.Labelframe(parent,text="Group")
        def p_ttk_Notebook(ph): from tkinter import ttk; nb=ttk.Notebook(ph); nb.add(ttk.Frame(nb),text="Tab1"); nb.add(ttk.Frame(nb),text="Tab2"); return nb
        def m_ttk_Notebook(parent): from tkinter import ttk; nb=ttk.Notebook(parent); nb.add(ttk.Frame(nb),text="Tab1"); nb.add(ttk.Frame(nb),text="Tab2"); return nb
        def p_ttk_Paned(ph): from tkinter import ttk; pw=ttk.Panedwindow(ph,orient="horizontal"); pw.add(ttk.Frame(pw,width=40,height=30)); pw.add(ttk.Frame(pw,width=40,height=30)); return pw
        def m_ttk_Paned(parent): from tkinter import ttk; return ttk.Panedwindow(parent,orient="horizontal")
        def p_ttk_Spin(ph): from tkinter import ttk; sp=ttk.Spinbox(ph,from_=0,to=10); sp.state(["readonly"]); return sp
        def m_ttk_Spin(parent): from tkinter import ttk; return ttk.Spinbox(parent,from_=0,to=10)
        def p_ttk_Sizegrip(ph): from tkinter import ttk; return ttk.Sizegrip(ph)
        def m_ttk_Sizegrip(parent): from tkinter import ttk; return ttk.Sizegrip(parent)

        tk_defs = [
            ("tk","Button",p_tk_Button,m_tk_Button), ("tk","Label",p_tk_Label,m_tk_Label),
            ("tk","Entry",p_tk_Entry,m_tk_Entry), ("tk","Checkbutton",p_tk_Check,m_tk_Check),
            ("tk","Radiobutton",p_tk_Radio,m_tk_Radio), ("tk","Spinbox",p_tk_Spin,m_tk_Spin),
            ("tk","Scale",p_tk_Scale,m_tk_Scale), ("tk","Listbox",p_tk_List,m_tk_List),
            ("tk","Text",p_tk_Text,m_tk_Text), ("tk","Frame",p_tk_Frame,m_tk_Frame),
        ]
        ttk_defs = [
            ("ttk","Button",p_ttk_Button,m_ttk_Button), ("ttk","Label",p_ttk_Label,m_ttk_Label),
            ("ttk","Entry",p_ttk_Entry,m_ttk_Entry), ("ttk","Checkbutton",p_ttk_Check,m_ttk_Check),
            ("ttk","Radiobutton",p_ttk_Radio,m_ttk_Radio), ("ttk","Combobox",p_ttk_Combo,m_ttk_Combo),
            ("ttk","Progressbar",p_ttk_Progress,m_ttk_Progress), ("ttk","Separator",p_ttk_Sep,m_ttk_Sep),
            ("ttk","Scale",p_ttk_Scale,m_ttk_Scale), ("ttk","Treeview",p_ttk_Tree,m_ttk_Tree),
            ("ttk","Frame",p_ttk_Frame,m_ttk_Frame), ("ttk","Labelframe",p_ttk_LabFrame,m_ttk_LabFrame),
            ("ttk","Notebook",p_ttk_Notebook,m_ttk_Notebook), ("ttk","Panedwindow",p_ttk_Paned,m_ttk_Paned),
            ("ttk","Spinbox",p_ttk_Spin,m_ttk_Spin), ("ttk","Sizegrip",p_ttk_Sizegrip,m_ttk_Sizegrip),
        ]
        self.palette_panel = PalettePanel(self.body_palette, tk_defs, ttk_defs,
                                          on_tile_select=lambda t: self._set_status(f"Selected: {t.family}.{t.name} — kliknij w okno, aby wstawić"))
        self.palette_panel.pack(fill=tk.BOTH, expand=True)

        self.palette_lookup = {}
        for fam, name, _p, m in tk_defs + ttk_defs:
            self.palette_lookup[(fam, name)] = m

    def _get_selected_place_builder(self):
        t = self.palette_panel.selected_tile
        if not t:
            return None
        builder = t.place_builder
        # one-shot: po pierwszym wstawieniu trzeba ponownie wybrać kafelek
        self.palette_panel.clear_selection()
        self._set_status("Tryb wstawiania rozbrojony — wybierz z palety, aby dodać kolejny element")
        return builder

    # INSPECTOR
    def _build_inspector(self):
        self.inspector = InspectorPanel(
            self.body_inspector,
            on_apply_widget=lambda w: self.designer.refresh_handles_for(w),
            on_apply_form=lambda **kw: self.designer.apply_form_settings(**kw),
            get_form_state=lambda: self.designer.get_form_state()
        )
        self.inspector.pack(fill=tk.BOTH, expand=True)

    def _on_selection_changed(self, w):
        if w == FORM_SENTINEL:
            self.inspector.show_widget(FORM_SENTINEL)
        else:
            self.inspector.show_widget(w)

    # STATUS
    def _build_statusbar(self):
        sb = ttk.Frame(self, padding=(10,4), style="Status.TFrame"); sb.pack(side=tk.BOTTOM, fill=tk.X)
        self.status_var = tk.StringVar(value="Ready"); ttk.Label(sb, textvariable=self.status_var, style="Status.TLabel").pack(side=tk.LEFT)
    def _set_status(self, msg): self.status_var.set(msg)

    # Delegaty Edit
    def _undo(self): self.designer.undo()
    def _redo(self): self.designer.redo()
    def _delete_selected(self): self.designer.delete_selected()
    def _duplicate_selected(self): self.designer.duplicate_selected()

    # View
    def _toggle_snap(self):
        SETTINGS.snap_on = bool(self.snap_var.get()); self.designer._redraw()
    def _set_grid_step(self, step: int):
        SETTINGS.grid_step = int(step); self.designer._redraw()

    # File
    def _save_project(self):
        if not self._widgets: messagebox.showinfo("Save","Brak widżetów do zapisania."); return
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("Project JSON","*.json")])
        if not path: return
        try: save_project(path, self._widgets); self._set_status(f"Saved: {path}")
        except Exception as e: messagebox.showerror("Save", str(e))

    def _load_project(self):
        path = filedialog.askopenfilename(filetypes=[("Project JSON","*.json")])
        if not path: return
        try:
            for w in list(self._widgets):
                try: w.destroy()
                except: pass
            self._widgets.clear()
            created = load_project(path, self.palette_lookup, self.designer.client_frame)
            for w in created:
                self._widgets.append(w)
                self.designer._make_draggable(w); self.designer._bind_select(w); self.designer._attach_live_monitors(w)
            self._set_status(f"Loaded: {path}")
        except Exception as e:
            messagebox.showerror("Load", str(e))

    def _export_py(self):
        if not self._widgets: messagebox.showinfo("Export","Brak widżetów do eksportu."); return
        path = filedialog.asksaveasfilename(defaultextension=".py", filetypes=[("Python file","*.py")])
        if not path: return
        try: export_to_py(path, self._widgets); self._set_status(f"Exported: {path}")
        except Exception as e: messagebox.showerror("Export", str(e))


if __name__ == "__main__":
    app = App()
    app.mainloop()
