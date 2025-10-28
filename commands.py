# commands.py
from dataclasses import dataclass

class Command:
    def do(self): ...
    def undo(self): ...

class UndoRedo:
    def __init__(self):
        self._undo = []; self._redo = []

    def run(self, cmd: Command):
        res = cmd.do(); self._undo.append(cmd); self._redo.clear(); return res

    def undo(self):
        if not self._undo: return
        c = self._undo.pop(); c.undo(); self._redo.append(c)

    def redo(self):
        if not self._redo: return
        c = self._redo.pop(); c.do(); self._undo.append(c)

@dataclass
class Geometry:
    x: int; y: int; w: int; h: int

class MoveResizeCmd(Command):
    def __init__(self, widget, apply_geom, before: Geometry, after: Geometry):
        self.widget = widget; self.apply = apply_geom
        self.before = before; self.after = after
    def do(self): self.apply(self.widget, self.after)
    def undo(self): self.apply(self.widget, self.before)
