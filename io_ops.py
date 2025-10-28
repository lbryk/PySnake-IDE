# io_ops.py
import json
import tkinter as tk
from tkinter import ttk

def _is_ttk(widget):
    try:
        return widget.__class__.__module__.endswith("ttk") or isinstance(widget, ttk.Widget)
    except Exception:
        return False

def _font_tuple(widget):
    try:
        f = widget.cget("font")
        if not f:
            return None
        import tkinter.font as tkfont
        ff = tkfont.Font(root=widget, font=f)
        return (ff.cget("family"), int(ff.cget("size")))
    except Exception:
        return None

def _get(widget, names):
    for n in names:
        try:
            return widget.cget(n)
        except Exception:
            pass
    return None

def serialize_widget(widget):
    info = widget.place_info()
    props = {}
    if hasattr(widget, "cget"):
        for k in ("text","state","anchor","justify"):
            try:
                props[k] = widget.cget(k)
            except Exception:
                pass
        bg = _get(widget, ["bg","background"])
        if bg is not None:
            props["bg"] = bg
        fg = _get(widget, ["fg","foreground"])
        if fg is not None:
            props["fg"] = fg
        f = _font_tuple(widget)
        if f:
            props["font_family"], props["font_size"] = f
    if isinstance(widget, ttk.Progressbar):
        try: props["value"] = float(widget["value"])
        except Exception: pass
        try: props["maximum"] = float(widget["maximum"])
        except Exception: pass
        try: props["mode"] = str(widget["mode"])
        except Exception: pass
    if isinstance(widget, tk.Listbox):
        try:
            props["items"] = list(widget.get(0, tk.END))
        except Exception:
            props["items"] = []
    if isinstance(widget, ttk.Combobox):
        try:
            props["values"] = list(widget.cget("values")) or []
            props["current"] = int(widget.current())
        except Exception:
            pass
    if isinstance(widget, (tk.Scale, ttk.Scale)):
        try: props["from"] = float(widget.cget("from"))
        except Exception: pass
        try: props["to"] = float(widget.cget("to"))
        except Exception: pass
        try: props["orient"] = str(widget.cget("orient"))
        except Exception: pass
    if isinstance(widget, (tk.Spinbox, ttk.Spinbox)):
        for k in ("from","to","increment"):
            try: props[k] = float(widget.cget(k))
            except Exception: pass
    if isinstance(widget, tk.Text):
        try: props["wrap"] = str(widget.cget("wrap"))
        except Exception: pass
        try: props["width_chars"] = int(widget.cget("width"))
        except Exception: pass
        try: props["height_rows"] = int(widget.cget("height"))
        except Exception: pass
    fam = "ttk" if _is_ttk(widget) else "tk"
    typ = widget.__class__.__name__
    w = int(float(info.get("width", widget.winfo_width())))
    h = int(float(info.get("height", widget.winfo_height())))
    return {
        "family": fam,
        "type": typ,
        "x": int(float(info.get("x", 0))),
        "y": int(float(info.get("y", 0))),
        "w": w,
        "h": h,
        "props": props
    }

def save_project(path, widgets):
    data = [serialize_widget(w) for w in widgets]
    with open(path,"w",encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def _esc(s):
    return str(s).replace("\\","\\\\").replace("'","\\'")

def export_to_py(path, widgets):
    ds = [serialize_widget(w) for w in widgets]
    max_right = 0
    max_bottom = 0
    for d in ds:
        max_right = max(max_right, d["x"] + d["w"])
        max_bottom = max(max_bottom, d["y"] + d["h"])
    client_w = max(400, max_right + 40)
    client_h = max(300, max_bottom + 40)

    lines = []
    lines.append("import tkinter as tk")
    lines.append("from tkinter import ttk")
    lines.append("")
    lines.append("root = tk.Tk()")
    lines.append("root.geometry('900x600')")
    lines.append("")
    lines.append("canvas = tk.Canvas(root)")
    lines.append("canvas.pack(fill='both', expand=True)")
    lines.append("client = ttk.Frame(canvas, width=%d, height=%d)" % (client_w, client_h))
    lines.append("win = canvas.create_window(20,20,anchor='nw',window=client,width=%d,height=%d)" % (client_w, client_h))
    lines.append("client.update_idletasks()")
    lines.append("")

    for i, d in enumerate(ds):
        name = f"w{i}"
        ctor = "ttk" if d["family"] == "ttk" else "tk"
        lines.append(f"{name} = {ctor}.{d['type']}(client)")
        p = d["props"]
        if "text" in p: lines.append(f"{name}.configure(text='{_esc(p['text'])}')")
        if "state" in p:
            if d["family"] == "ttk":
                if p["state"] == "disabled":
                    lines.append(f"{name}.state(['disabled'])")
                elif p["state"] == 'readonly':
                    lines.append(f"{name}.state(['readonly'])")
                else:
                    lines.append(f"{name}.state(['!disabled'])")
            else:
                lines.append(f"{name}.configure(state='{_esc(p['state'])}')")
        if "bg" in p: lines.append(f"{name}.configure(bg='{_esc(p['bg'])}')")
        if "fg" in p: lines.append(f"{name}.configure(fg='{_esc(p['fg'])}')")
        if "font_family" in p and "font_size" in p:
            lines.append(f"{name}.configure(font=('{_esc(p['font_family'])}', {int(p['font_size'])}))")
        if "anchor" in p: lines.append(f"{name}.configure(anchor='{_esc(p['anchor'])}')")
        if "justify" in p: lines.append(f"{name}.configure(justify='{_esc(p['justify'])}')")
        if d["type"] == "Progressbar":
            if "maximum" in p: lines.append(f"{name}['maximum'] = {float(p['maximum'])}")
            if "value" in p: lines.append(f"{name}['value'] = {float(p['value'])}")
            if "mode" in p: lines.append(f"{name}['mode'] = '{_esc(p['mode'])}'")
        if d["type"] == "Listbox" and "items" in p:
            for it in p["items"]:
                lines.append(f"{name}.insert(tk.END, '{_esc(it)}')")
        if d["type"] == "Combobox":
            if "values" in p:
                joined = "|".join(str(x) for x in p["values"])
                lines.append(f"{name}.configure(values=[x for x in '{_esc(joined)}'.split('|') if x!=''])")
            if "current" in p and int(p["current"]) >= 0:
                lines.append(f"{name}.current({int(p['current'])})")
        if d["type"] == "Scale":
            if "from" in p: lines.append(f"{name}.configure(from_={float(p['from'])})")
            if "to" in p: lines.append(f"{name}.configure(to={float(p['to'])})")
            if "orient" in p: lines.append(f"{name}.configure(orient='{_esc(p['orient'])}')")
        if d["type"] == "Spinbox":
            if "from" in p: lines.append(f"{name}.configure(from_={float(p['from'])})")
            if "to" in p: lines.append(f"{name}.configure(to={float(p['to'])})")
            if "increment" in p: lines.append(f"{name}.configure(increment={float(p['increment'])})")
        if d["type"] == "Text":
            if "wrap" in p: lines.append(f"{name}.configure(wrap='{_esc(p['wrap'])}')")
            if "width_chars" in p: lines.append(f"{name}.configure(width={int(p['width_chars'])})")
            if "height_rows" in p: lines.append(f"{name}.configure(height={int(p['height_rows'])})")
        lines.append(f"{name}.place(x={d['x']}, y={d['y']}, width={d['w']}, height={d['h']})")

    lines.append("")
    lines.append("canvas.itemconfigure(win, width=%d, height=%d)" % (client_w, client_h))
    lines.append("root.mainloop()")

    with open(path,"w",encoding="utf-8") as f:
        f.write("\n".join(lines))

def load_project(path, palette_lookup, parent_frame):
    with open(path,"r",encoding="utf-8") as f:
        data = json.load(f)
    created = []
    for d in data:
        key = (d["family"], d["type"])
        builder = palette_lookup.get(key)
        if not builder:
            continue
        w = builder(parent_frame)
        p = d.get("props", {})
        if "text" in p:
            try: w.configure(text=p["text"])
            except Exception: pass
        if "state" in p:
            try:
                if d["family"] == "ttk":
                    if p["state"] == "disabled":
                        w.state(["disabled"])
                    elif p["state"] == "readonly":
                        w.state(["readonly"])
                else:
                    w.configure(state=p["state"])
            except Exception:
                pass
        if "bg" in p:
            try: w.configure(bg=p["bg"])
            except Exception: pass
        if "fg" in p:
            try: w.configure(fg=p["fg"])
            except Exception: pass
        if "font_family" in p and "font_size" in p:
            try: w.configure(font=(p["font_family"], int(p["font_size"])))
            except Exception: pass
        if "anchor" in p:
            try: w.configure(anchor=p["anchor"])
            except Exception: pass
        if "justify" in p:
            try: w.configure(justify=p["justify"])
            except Exception: pass
        if d["type"] == "Progressbar":
            try:
                if "maximum" in p: w["maximum"] = p["maximum"]
                if "value" in p: w["value"] = p["value"]
                if "mode" in p: w["mode"] = p["mode"]
            except Exception:
                pass
        if d["type"] == "Listbox" and "items" in p:
            try:
                for it in p["items"]:
                    w.insert(tk.END, it)
            except Exception:
                pass
        if d["type"] == "Combobox":
            try:
                if "values" in p: w.configure(values=p["values"])
                if "current" in p and int(p["current"]) >= 0: w.current(int(p["current"]))
            except Exception:
                pass
        if d["type"] == "Scale":
            try:
                if "from" in p: w.configure(from_=p["from"])
                if "to" in p: w.configure(to=p["to"])
                if "orient" in p: w.configure(orient=p["orient"])
            except Exception:
                pass
        if d["type"] == "Spinbox":
            try:
                if "from" in p: w.configure(from_=p["from"])
                if "to" in p: w.configure(to=p["to"])
                if "increment" in p: w.configure(increment=p["increment"])
            except Exception:
                pass
        if d["type"] == "Text":
            try:
                if "wrap" in p: w.configure(wrap=p["wrap"])
                if "width_chars" in p: w.configure(width=int(p["width_chars"]))
                if "height_rows" in p: w.configure(height=int(p["height_rows"]))
            except Exception:
                pass
        w.place(x=d["x"], y={d['y']}, width={d['w']}, height={d['h']})
        created.append(w)
    return created
