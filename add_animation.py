"""One-time helper: wires animate.py into your ui.py (makes ui.py.bak first). Safe to run twice."""
from pathlib import Path

p = Path(__file__).with_name("ui.py")
s = p.read_text(encoding="utf-8")
if "animate.attach" in s:
    print("Already added. Nothing to do.")
    raise SystemExit
anchor = 'self.canvas.bind("<Button-3>", self._menu)'
if anchor not in s or "\nimport " not in s:
    print("Could not find the right spot in ui.py. Add these two lines by hand:")
    print("  at the top, with the other imports:   import animate")
    print("  after the line that binds <Button-3>:  animate.attach(self)")
    raise SystemExit(1)
Path(str(p) + ".bak").write_text(s, encoding="utf-8")
s = s.replace("\nimport ", "\nimport animate\nimport ", 1)
s = s.replace(anchor, anchor + "\n        animate.attach(self)", 1)
p.write_text(s, encoding="utf-8")
print("Done. Restart Gabo.")
