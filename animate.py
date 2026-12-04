"""Makes the floating avatar feel alive.

  * idle bobbing, and a little hop when your cursor is over it
  * eyes that follow your cursor, with clean eyelid blinks
  * the mouth opens and moves while Gabo is replying
  * the eyes look around while Gabo is thinking, and droop when you've been away a while
  * optional "Follow my cursor" mode (right-click menu, or GABO_FOLLOW=1 in .env)

Hooked in from ui.py with one line:  animate.attach(self)
Needs dot_base.png, dot_eyes.json (+ dot_lid_*.png and dot_mouth_*.png) next to main.py. If anything is missing it quietly does nothing.
Turn it all off with GABO_ANIMATE=0 in .env.
"""
import json
import logging
import math
import os
import random
import time
import tkinter as tk

import config

log = logging.getLogger(__name__)

FRAME_MS = 33          # ~30 frames per second
RANGE_X = 2.1          # how far the pupils may move (in sprite pixels)
RANGE_UP = 0.6
RANGE_DOWN = 1.7
FOLLOW_GAP = 140       # follow mode: stays about this far from the cursor
FOLLOW_SPEED = 0.07
BLINK_SEQ = (1, 2, 3, 2, 1)   # eyelid frames, 40 ms each
SLEEPY_AFTER = 90             # seconds without mouse movement


def _flag(name, default):
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "on")


def attach(ui):
    if not _flag("GABO_ANIMATE", "1"):
        return
    # wait a moment so the window and its right-click menu exist
    ui.root.after(300, lambda: _start(ui))


def _start(ui):
    try:
        ui._animator = _Animator(ui)
    except Exception:
        log.exception("avatar animation disabled")


class _Animator:
    def __init__(self, ui):
        self.ui = ui
        folder = config.APP_DIR
        with open(folder / "dot_eyes.json", encoding="utf-8") as f:
            eyes = json.load(f)
        self.base = tk.PhotoImage(file=str(folder / "dot_base.png"))   # same picture, pupils erased
        if (self.base.width(), self.base.height()) != tuple(eyes["size"]):
            raise ValueError("dot_base.png and dot_eyes.json do not match")
        c = ui.canvas
        c.itemconfigure(ui.dot, image=self.base)

        self.w, self.h = eyes["size"]
        self.r = eyes["r"]
        self.eye_pts = [eyes["left"], eyes["right"]]
        self.cx, self.cy = ui.dw / 2, ui.dh / 2
        self.left0, self.top0 = self.cx - self.w / 2, self.cy - self.h / 2

        self.pupils = [c.create_oval(0, 0, 1, 1, fill="#000000", outline="") for _ in self.eye_pts]
        # eyelid frames (1 = a little down ... 3 = closed) and mouth frames (1 = small ... 3 = wide)
        self.lid_imgs, self.lid_items = self._overlay("dot_lid", 3)
        self.mouth_imgs, self.mouth_items = self._overlay("dot_mouth", 3)
        self.lid = 0
        self.mouth = 0
        self.blink_start = None
        self.talk_until = 0.0
        self.mouth_next = 0.0
        self.last_ptr = None
        self.last_move = time.time()

        self.ox = self.oy = 0.0
        self.next_blink = time.time() + random.uniform(2.5, 5)
        self.dragging = False
        self.follow = tk.BooleanVar(value=_flag("GABO_FOLLOW", "0"))

        c.bind("<ButtonPress-1>", lambda e: setattr(self, "dragging", True), add="+")
        c.bind("<ButtonRelease-1>", lambda e: setattr(self, "dragging", False), add="+")
        try:
            ui.menu.insert_checkbutton(3, label="Follow my cursor", variable=self.follow)
        except tk.TclError:
            ui.menu.add_checkbutton(label="Follow my cursor", variable=self.follow)

        # make the mouth move whenever a reply from Gabo is shown in the chat
        original_append = ui.append

        def append(text, tag="bot"):
            original_append(text, tag)
            if tag == "bot":
                self.talk(text)
        ui.append = append

        self._frame()

    def _overlay(self, prefix, n):
        imgs, items = [], []
        for i in range(1, n + 1):
            path = config.APP_DIR / f"{prefix}_{i}.png"
            if not path.exists():
                return [], []
            img = tk.PhotoImage(file=str(path))
            imgs.append(img)
            items.append(self.ui.canvas.create_image(self.cx, self.cy, image=img, state="hidden"))
        return imgs, items

    def talk(self, text):
        self.talk_until = time.time() + min(5.0, 0.7 + len(text) * 0.03)

    # ------------------------------------------------------------------
    def _frame(self):
        ui = self.ui
        try:
            self._tick(time.time())
        except tk.TclError:
            return                      # window was closed
        except Exception:
            log.exception("animation frame failed")
        ui.root.after(FRAME_MS, self._frame)

    def _tick(self, t):
        ui, c = self.ui, self.ui.canvas
        mx, my = ui.root.winfo_pointerxy()
        wx, wy = ui.root.winfo_x(), ui.root.winfo_y()
        dx, dy = mx - (wx + ui.dw / 2), my - (wy + ui.dh / 2)
        dist = math.hypot(dx, dy) or 1.0
        hover = abs(dx) < self.w / 2 and abs(dy) < self.h / 2

        # --- where the pupils want to look
        if ui.busy:                                     # thinking: eyes wander
            tx, ty = math.cos(t * 3.0) * RANGE_X, math.sin(t * 3.0) * RANGE_DOWN * 0.7
        else:                                           # otherwise: follow the cursor
            k = min(1.0, dist / 250.0)
            tx = dx / dist * k * RANGE_X
            ty = dy / dist * k * (RANGE_DOWN if dy > 0 else RANGE_UP)
        self.ox += (tx - self.ox) * 0.35
        self.oy += (ty - self.oy) * 0.35

        # --- bobbing (and a hop when hovered); a livelier bounce while talking
        talking = t < self.talk_until
        if hover:
            bob = -abs(math.sin(t * 7.0)) * 4.0
        else:
            bob = math.sin(t * 2.2) * 1.6
        if talking:
            bob -= abs(math.sin(t * 11.0)) * 1.2

        # --- sleepy when the mouse has not moved for a while
        if (mx, my) != self.last_ptr:
            self.last_ptr, self.last_move = (mx, my), t
        sleepy = (t - self.last_move) > SLEEPY_AFTER and not ui.busy and not talking

        # --- eyelids: a clean blink every few seconds
        if self.blink_start is None and t >= self.next_blink:
            self.blink_start = t
        lid = 0
        if self.blink_start is not None:
            i = int((t - self.blink_start) / 0.04)
            if i < len(BLINK_SEQ):
                lid = BLINK_SEQ[i]
            else:
                self.blink_start = None
                self.next_blink = t + random.uniform(2.5, 6)
                if random.random() < 0.2:             # sometimes a quick double blink
                    self.next_blink = t + 0.25
        if lid == 0 and sleepy:
            lid = 1
        self._set_lid(lid)

        # --- mouth: opens and closes while talking
        if talking:
            if t >= self.mouth_next:
                self.mouth = random.choice((1, 2, 2, 3, 1, 0))
                self.mouth_next = t + random.uniform(0.09, 0.15)
        else:
            self.mouth = 0
        self._set_mouth(self.mouth)

        # --- place everything (pupils are hidden once the lid is past halfway)
        c.coords(ui.dot, self.cx, self.cy + bob)
        for item in self.lid_items + self.mouth_items:
            c.coords(item, self.cx, self.cy + bob)
        for i, (sx, sy) in enumerate(self.eye_pts):
            px = self.left0 + sx + self.ox
            py = self.top0 + sy + self.oy + bob
            r = self.r
            c.coords(self.pupils[i], px - r, py - r, px + r, py + r)
            c.itemconfigure(self.pupils[i], state="hidden" if self.lid >= 2 else "normal")

        # --- optional: drift after the cursor
        if self.follow.get() and not self.dragging and not hover and not ui.visible():
            sw, sh = ui.root.winfo_screenwidth(), ui.root.winfo_screenheight()
            gx = min(max(0, mx + 40), sw - ui.dw)
            gy = min(max(0, my + 30), sh - ui.dh - 40)
            ddx, ddy = gx - wx, gy - wy
            d = math.hypot(ddx, ddy)
            if d > FOLLOW_GAP:
                move = (d - FOLLOW_GAP) * FOLLOW_SPEED / d
                ui.root.geometry(f"+{int(wx + ddx * move)}+{int(wy + ddy * move)}")

    def _set_lid(self, n):
        if n == self.lid or not self.lid_items:
            return
        c = self.ui.canvas
        for i, item in enumerate(self.lid_items, 1):
            c.itemconfigure(item, state="normal" if i == n else "hidden")
        self.lid = n

    def _set_mouth(self, n):
        if not self.mouth_items or n == getattr(self, "_mouth_shown", 0):
            return
        c = self.ui.canvas
        for i, item in enumerate(self.mouth_items, 1):
            c.itemconfigure(item, state="normal" if i == n else "hidden")
        self._mouth_shown = n
