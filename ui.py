"""The floating dot and its chat panel (tkinter, ships with Python on Windows).

Click the dot (or press the hotkey) to open the chat. Drag it anywhere.
Right-click for the menu. The dot pulses orange when Dot has something for you.
"""
import animate
import math
import queue
import threading
import tkinter as tk
from tkinter import messagebox

import config
import memory

BG = "#14161b"
FIELD = "#1f232b"
FG = "#e8eaed"
MUTED = "#9aa0a6"
ACCENT = "#7c9cff"
ALERT = "#ff9f5a"
TRANSPARENT = "#010203"  # painted-out colour around the dot (Windows only)

DOT = 72          # fallback circle size if dot.png is missing
MARGIN = 12       # room around the picture for the pulse ring
RADIUS = 20
PANEL_W, PANEL_H = 380, 540

BRIEF_PROMPT = ("Give me a brief for today: my meetings (with times), important unread emails "
                "that need attention, and anything I should prepare for. Keep it short.")


def _bmp_only(text: str) -> str:
    """Old Tk builds crash on characters above U+FFFF (most emoji)."""
    return "".join(ch for ch in text if ord(ch) <= 0xFFFF)


class DotUI:
    def __init__(self):
        self.q = queue.Queue()
        self.agent = None
        self.on_quit = []
        self.alert = False
        self.busy = False
        self.phase = 0.0
        self._moved = False

        self.root = tk.Tk()
        try:
            self.root.iconbitmap(default=str(config.APP_DIR / "dot.ico"))
        except Exception:
            pass
        self.root.title("Gabo")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        try:
            self.root.attributes("-transparentcolor", TRANSPARENT)
        except tk.TclError:
            pass
        self.root.configure(bg=TRANSPARENT)
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.img = None
        try:  # your avatar: put any PNG named dot.png next to main.py (transparent background works best)
            self.img = tk.PhotoImage(file=str(config.APP_DIR / "dot.png"))
        except Exception:
            self.img = None
        if self.img:
            self.dw, self.dh = self.img.width() + 2 * MARGIN, self.img.height() + 2 * MARGIN
        else:
            self.dw = self.dh = DOT
        self.root.geometry(f"{self.dw}x{self.dh}+{sw - self.dw - 40}+{sh - self.dh - 120}")

        cx, cy = self.dw // 2, self.dh // 2
        self.canvas = tk.Canvas(self.root, width=self.dw, height=self.dh, bg=TRANSPARENT, highlightthickness=0, cursor="hand2")
        self.canvas.pack()
        self.ring = self.canvas.create_oval(0, 0, 1, 1, outline="", width=4)
        if self.img:
            self.dot = self.canvas.create_image(cx, cy, image=self.img)
        else:
            self.dot = self.canvas.create_oval(cx - RADIUS, cy - RADIUS, cx + RADIUS, cy + RADIUS, fill=ACCENT, outline="")
        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._release)
        self.canvas.bind("<Button-3>", self._menu)
        animate.attach(self)

        self.menu = tk.Menu(self.root, tearoff=0)
        self.menu.add_command(label="Open chat", command=self.show)
        self.menu.add_command(label="Brief me now", command=self.brief_now)
        self.menu.add_command(label="What do you remember?", command=self.show_memories)
        self.menu.add_separator()
        self.menu.add_command(label="Quit Gabo :(", command=self.quit)

        self._build_panel()
        self._animate()
        self._poll()

    # ------------------------------------------------------------------ panel
    def _build_panel(self):
        p = tk.Toplevel(self.root)
        p.title("Gabo")
        try:
            p.attributes("-toolwindow", True)  # no taskbar button; chat is a small popup
        except tk.TclError:
            pass
        p.configure(bg=BG)
        p.attributes("-topmost", True)
        p.geometry(f"{PANEL_W}x{PANEL_H}")
        p.minsize(300, 260)
        p.protocol("WM_DELETE_WINDOW", self.hide)
        p.withdraw()
        self.panel = p

        self.text = tk.Text(p, bg=BG, fg=FG, wrap="word", bd=0, padx=14, pady=12, relief="flat",
                            font=("Segoe UI", 10), state="disabled", spacing3=6, cursor="arrow", height=1)
        self.text.tag_configure("user", foreground=ACCENT)
        self.text.tag_configure("bot", foreground=FG)
        self.text.tag_configure("sys", foreground=MUTED, font=("Segoe UI", 9, "italic"))
        # input bar is packed FIRST (at the bottom) so it can never be squeezed off-screen
        bar = tk.Frame(p, bg=BG)
        bar.pack(side="bottom", fill="x", padx=10, pady=(0, 10))
        self.text.pack(side="top", fill="both", expand=True)
        self.entry = tk.Entry(bar, bg=FIELD, fg=FG, insertbackground=FG, bd=0, relief="flat", font=("Segoe UI", 10))
        self.entry.pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 8))
        self.entry.bind("<Return>", self.send)
        # Windows can refuse keyboard focus to this borderless-app window, so grab it on every click
        self.entry.bind("<Button-1>", lambda e: self._focus_entry())
        self.text.bind("<Button-1>", lambda e: self._focus_entry())
        p.bind("<Button-1>", lambda e: self._focus_entry(), add="+")
        tk.Button(bar, text="Send", command=self.send, bg=ACCENT, fg="#0b0d12", bd=0, relief="flat",
                  font=("Segoe UI", 9, "bold"), padx=14, pady=5, activebackground=ACCENT).pack(side="right")

    def _place_panel(self):
        self.root.update_idletasks()
        x, y = self.root.winfo_x(), self.root.winfo_y()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        px = min(max(0, x + self.dw - PANEL_W), sw - PANEL_W)
        py = y - PANEL_H - 8
        if py < 0:
            py = y + self.dh + 8
        py = max(0, min(py, sh - PANEL_H - 50))
        ph = min(PANEL_H, sh - 120)  # shrink on short screens instead of overflowing
        py = max(0, min(py, sh - ph - 50))
        self.panel.geometry(f"{PANEL_W}x{ph}+{px}+{py}")

    def visible(self) -> bool:
        return self.panel.state() == "normal"

    def show(self):
        self._place_panel()
        self.panel.deiconify()
        self.panel.lift()
        self.alert = False
        self._focus_entry()
        for ms in (60, 200, 500):  # Windows sometimes steals focus back right after opening
            self.root.after(ms, self._focus_entry)

    def _focus_entry(self):
        try:
            self.panel.lift()
            self.panel.focus_force()
            self.entry.focus_force()
        except tk.TclError:
            pass

    def hide(self):
        self.panel.withdraw()

    def toggle(self):
        self.hide() if self.visible() else self.show()

    def append(self, text: str, tag: str = "bot"):
        text = _bmp_only(text)
        self.text.configure(state="normal")
        self.text.insert("end", text + "\n", tag)
        self.text.see("end")
        self.text.configure(state="disabled")

    # ------------------------------------------------------------------- dot
    def _press(self, e):
        self._dx = e.x_root - self.root.winfo_x()
        self._dy = e.y_root - self.root.winfo_y()
        self._start = (e.x_root, e.y_root)
        self._moved = False

    def _drag(self, e):
        if abs(e.x_root - self._start[0]) + abs(e.y_root - self._start[1]) > 4:
            self._moved = True
        if self._moved:
            self.root.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")
            if self.visible():
                self._place_panel()

    def _release(self, _e):
        if not self._moved:
            self.toggle()

    def _menu(self, e):
        self.menu.tk_popup(e.x_root, e.y_root)

    def _animate(self):
        self.phase += 0.25
        cx, cy = self.dw // 2, self.dh // 2
        if self.alert or self.busy:
            grow = 3 + 3 * math.sin(self.phase)
            if self.img:
                rx, ry = self.img.width() / 2 + grow, self.img.height() / 2 + grow
            else:
                rx = ry = RADIUS + 6 + grow
            self.canvas.coords(self.ring, cx - rx, cy - ry, cx + rx, cy + ry)
            self.canvas.itemconfig(self.ring, outline=ALERT if self.alert else ACCENT)
        else:
            self.canvas.itemconfig(self.ring, outline="")
        self.root.after(60, self._animate)

    # ------------------------------------------------------------------ chat
    def send(self, _event=None):
        text = self.entry.get().strip()
        if not text or self.busy:
            return
        self.entry.delete(0, "end")
        self.append("You: " + text, "user")
        self._ask(text)

    def _ask(self, prompt: str):
        if self.agent is None:
            return
        self.busy = True

        def work():
            answer = self.agent.ask(prompt)
            self.q.put(("reply", answer))

        threading.Thread(target=work, daemon=True).start()

    def brief_now(self):
        self.show()
        if not self.busy:
            self.append("Preparing your brief...", "sys")
            self._ask(BRIEF_PROMPT)

    def show_memories(self):
        self.show()
        facts = memory.list_facts()
        if not facts:
            self.append("I haven't saved anything about you yet.", "sys")
        else:
            self.append("What I remember:\n" + "\n".join(f"- {f}" for _i, f in facts), "sys")

    # ---------------------------------------------- thread-safe entry points
    def notify(self, text: str):
        """Background alert: pulse the dot and log it in the chat."""
        self.q.put(("notify", text))

    def deliver(self, text: str):
        """Background message from Dot (e.g. the morning brief)."""
        self.q.put(("proactive", text))

    def confirm(self, message: str) -> bool:
        """Called from the agent thread. Blocks until you click Yes or No (5 min timeout = No)."""
        holder, done = {}, threading.Event()
        self.q.put(("confirm", message, holder, done))
        done.wait(timeout=300)
        return bool(holder.get("ok", False))

    def request_toggle(self):
        self.q.put(("toggle",))

    # ------------------------------------------------------------ main loop
    def _poll(self):
        try:
            while True:
                item = self.q.get_nowait()
                kind = item[0]
                if kind == "reply":
                    self.busy = False
                    self.append(item[1], "bot")
                    if not self.visible():
                        self.alert = True
                elif kind == "proactive":
                    self.append(item[1], "bot")
                    self.alert = True
                elif kind == "notify":
                    self.append(item[1], "sys")
                    self.alert = True
                elif kind == "toggle":
                    self.toggle()
                elif kind == "confirm":
                    _, message, holder, done = item
                    self.show()
                    holder["ok"] = messagebox.askyesno("Gabo needs your OK", message, parent=self.panel)
                    done.set()
        except queue.Empty:
            pass
        self.root.after(100, self._poll)

    def quit(self):
        for fn in self.on_quit:
            try:
                fn()
            except Exception:
                pass
        self.root.destroy()

    def run(self):
        if not config.HAS_LLM:
            self.append("No API key found. Open the .env file in the Dot folder, add LLM_API_KEY (free Gemini key) or ANTHROPIC_API_KEY, then restart me.", "sys")
        else:
            self.append("Wushaname!, ako 'to si Gabo. tanong ka lang sagot kita! e.g. \"what's on tomorrow?\" or "
                        "\"what emails need a reply?\". Right-click the dot for more.", "sys")
        self.root.mainloop()
