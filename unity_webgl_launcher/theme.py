"""Dark launcher theme. Keep native ttk controls for keyboard and focus handling."""
from __future__ import annotations

import sys
import tkinter as tk
from tkinter import font, ttk

from PIL import Image, ImageDraw, ImageTk

BG = "#11141d"
SURFACE = "#1c2130"
LINE = "#323b50"
TEXT = "#f4f6fd"
MUTED = "#a2adc4"
ACCENT = "#a3b8ff"
INK = "#101b39"
GREEN = "#6bdcb6"
ROSE = "#ffadb5"


class Theme:
    def __init__(self, window: tk.Tk):
        self.window = window
        scale = max(1, window.winfo_fpixels("1i") / 96) if sys.platform == "win32" else 1
        # Leave space for the taskbar, title bar and the expanded phone view.
        self.scale = max(0.9, min(scale, (window.winfo_screenheight() - 105) / 695,
                                  (window.winfo_screenwidth() - 36) / 604))
        self.images = {}
        self.style = ttk.Style(window)
        self.style.theme_use("clam")
        window.configure(bg=BG)
        family = "Segoe UI" if sys.platform == "win32" else font.nametofont("TkDefaultFont").actual("family")
        self.body = (family, -self.px(14))
        self.bold = (family, -self.px(14), "bold")
        self.small = (family, -self.px(13))
        self.title = (family, -self.px(22), "bold")
        self.style.configure(".", font=self.body, background=BG, foreground=TEXT, focuscolor=ACCENT)
        self.style.configure("TLabel", padding=0)
        self._buttons()
        self._fields()
        self._checkbox()

    def px(self, n):
        return round(n * self.scale)

    def _photo(self, key, size, paint):
        if key not in self.images:
            length = self.px(size)
            image = Image.new("RGBA", (length * 4, length * 4))
            draw = ImageDraw.Draw(image)
            paint(draw, lambda x: round(x * length * 4 / size))
            self.images[key] = ImageTk.PhotoImage(
                image.resize((length, length), Image.Resampling.LANCZOS), master=self.window
            )
        return self.images[key]

    def _tile(self, fill, border):
        # ttk stretches the centre only, preserving the rounded corners at any width.
        def paint(draw, u):
            draw.rounded_rectangle((0, 0, u(28) - 1, u(28) - 1), radius=u(8),
                                   fill=fill, outline=border, width=u(1))
        return self._photo((fill, border), 28, paint)

    def icon(self, name, color):
        def paint(draw, u):
            def points(*coords):
                return [u(v) for v in coords]

            def line(*coords):
                draw.line(points(*coords), fill=color, width=u(1.6), joint="curve")

            def box(x, y, w, h):
                draw.rounded_rectangle(points(x, y, w, h), radius=u(2), outline=color, width=u(1.6))

            if name == "play":
                draw.polygon(points(5, 2, 18, 10, 5, 18), fill=color)
            elif name == "stop":
                draw.rounded_rectangle(points(4, 4, 16, 16), radius=u(2), fill=color)
            elif name == "file":
                line(5, 2, 11, 2, 16, 7, 16, 18, 4, 18, 4, 2, 5, 2)
                line(11, 2, 11, 7, 16, 7)
                line(7, 11, 13, 11)
                line(7, 14, 11, 14)
            elif name == "folder":
                line(2, 6, 2, 4, 8, 4, 10, 6, 18, 6, 18, 16, 2, 16, 2, 6)
                line(2, 8, 18, 8)
            elif name == "local":
                box(1, 3, 19, 15)
                line(10, 15, 10, 18)
                line(6, 18, 14, 18)
            elif name == "lan":
                box(4.5, 1, 15.5, 19)
                line(8, 16, 12, 16)
            elif name == "copy":
                box(7, 7, 18, 18)
                line(5, 13, 2, 13, 2, 2, 13, 2, 13, 5)
            elif name == "open":
                line(9, 4, 3, 4, 3, 17, 16, 17, 16, 11)
                line(8, 12, 17, 3)
                line(10, 3, 17, 3, 17, 10)
            elif name == "check":
                line(3, 10, 8, 15, 17, 5)
            elif name == "dot":
                draw.ellipse(points(5, 5, 15, 15), fill=color)

        return self._photo((name, color), 20, paint)

    def _buttons(self):
        # name, fill, border, text, hover, pressed
        choices = [
            ("Normal", SURFACE, LINE, TEXT, "#293249", "#303b57"),
            ("Start", ACCENT, ACCENT, INK, "#b7c8ff", "#879fee"),
            ("Stop", "#37232e", "#6a394a", ROSE, "#4b2b38", "#582e3c"),
            ("Mode", SURFACE, LINE, MUTED, "#252e42", "#303b57"),
        ]
        style, p = self.style, self.px
        for key, fill, edge, fg, hover, pressed in choices:
            mode = key == "Mode"
            widget = "Radiobutton" if mode else "Button"
            name = f"{key}.T{widget}"
            selected = ("#253354", "#7d97f7")
            states = []
            if mode:
                states.extend([
                    ("selected", "focus", self._tile(selected[0], TEXT)),
                    ("selected", self._tile(*selected)),
                ])
            states.extend([
                ("disabled", self._tile("#191e2a", "#292f3e")),
                ("pressed", self._tile(pressed, edge)),
                ("focus", self._tile(hover, TEXT)),
                ("active", self._tile(hover, "#677598" if key != "Start" else hover)),
            ])
            element = key + ".surface"
            style.element_create(element, "image", self._tile(fill, edge), *states,
                                 border=p(10), padding=0, sticky="nsew")
            style.layout(name, [(element, {"sticky": "nsew", "children": [
                (widget + ".padding", {"sticky": "nsew", "children": [
                    (widget + ".label", {"sticky": "nsew"})
                ]})
            ]})])
            style.configure(name, foreground=fg, anchor="center", width=0, compound="left",
                            font=self.bold if key != "Mode" else self.body,
                            padding=(p(13), p(12 if key in ("Start", "Stop") else 10)))
            colors = [("selected", "#cedaff")] if mode else []
            style.map(name, foreground=colors + [("disabled", "#7c889f"), ("active", fg)])

    def _fields(self):
        style, p = self.style, self.px
        style.element_create("Path.field", "image", self._tile("#161b27", LINE),
                             ("focus", self._tile("#161b27", ACCENT)), border=p(10), padding=0)
        style.layout("Path.TEntry", [("Path.field", {"sticky": "nsew", "children": [
            ("Entry.padding", {"sticky": "nsew", "children": [("Entry.textarea", {"sticky": "nsew"})]})
        ]})])
        style.configure("Path.TEntry", padding=(p(12), p(8)), foreground=TEXT, fieldbackground="#161b27",
                        insertcolor=TEXT, selectbackground="#4460ac", selectforeground=TEXT)
        style.map("Path.TEntry", foreground=[("disabled", MUTED), ("readonly", TEXT)],
                  fieldbackground=[("disabled", "#161b27"), ("readonly", "#161b27")])
        style.configure("TCombobox", padding=p(8), foreground=TEXT, fieldbackground=SURFACE,
                        background=SURFACE, arrowcolor=ACCENT, arrowsize=p(14),
                        bordercolor=LINE, lightcolor=SURFACE, darkcolor=SURFACE)
        style.map("TCombobox", fieldbackground=[("readonly", SURFACE)], foreground=[("readonly", TEXT)],
                  selectbackground=[("readonly", SURFACE)], selectforeground=[("readonly", TEXT)],
                  background=[("active", "#293249")], bordercolor=[("focus", ACCENT)])
        for option, value in (("background", SURFACE), ("foreground", TEXT), ("selectBackground", "#365191"),
                              ("selectForeground", TEXT), ("font", self.body)):
            self.window.option_add("*TCombobox*Listbox." + option, value)

    def _checkbox(self):
        def indicator(checked, edge):
            def paint(draw, u):
                draw.rounded_rectangle((u(1), u(1), u(19), u(19)), radius=u(4),
                                       fill=ACCENT if checked else SURFACE, outline=edge, width=u(1.5))
                if checked:
                    draw.line([u(v) for v in (5, 10, 9, 14, 15, 6)], fill=INK, width=u(2.2), joint="curve")
            return self._photo(("tick", checked, edge), 20, paint)

        style = self.style
        style.element_create("Auto.indicator", "image", indicator(False, "#78849e"),
                             ("selected", "focus", indicator(True, TEXT)),
                             ("selected", indicator(True, ACCENT)), ("focus", indicator(False, TEXT)),
                             ("active", indicator(False, ACCENT)))
        style.layout("Auto.TCheckbutton", [
            ("Auto.indicator", {"side": "left"}),
            ("Checkbutton.padding", {"side": "left", "children": [("Checkbutton.label", {"side": "left"})]})
        ])
        style.configure("Auto.TCheckbutton", padding=(self.px(9), self.px(3)), foreground="#d7dded")
        style.map("Auto.TCheckbutton", background=[("active", BG)], foreground=[("focus", ACCENT), ("active", TEXT)])
