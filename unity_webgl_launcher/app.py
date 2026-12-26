"""Single-window Unity WebGL preview launcher."""
from __future__ import annotations

from pathlib import Path
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import webbrowser

from PIL import Image, ImageTk
import qrcode

from .preferences import read_auto_open, save_auto_open, settings_path
from .server import Preview
from .theme import ACCENT, GREEN, INK, LINE, MUTED, ROSE, TEXT, Theme


class Launcher:
    def __init__(self, window: tk.Tk, settings: Path | None = None):
        self.window = window
        self.preview = Preview()
        self.settings = settings if settings is not None else settings_path()
        self.auto_open = tk.BooleanVar(window, value=read_auto_open(self.settings))
        self.path = tk.StringVar(window)
        self.mode = tk.StringVar(window, value="local")
        self.address = tk.StringVar(window)
        self.note = tk.StringVar(window)
        self.qr_photo = None
        self.copy_timer = None
        self.theme = Theme(window)
        p = self.theme.px
        window.title("Unity WebGL Launcher")
        window.protocol("WM_DELETE_WINDOW", self.close)
        window.resizable(True, False)
        assets = Path(__file__).with_name("assets")
        with Image.open(assets / "launcher.png") as icon:
            self.logo = ImageTk.PhotoImage(icon.resize((p(46), p(46)), Image.Resampling.LANCZOS), master=window)
        if sys.platform == "win32":
            window.iconbitmap(default=str(assets / "launcher.ico"))
        else:
            self.icon = tk.PhotoImage(file=str(assets / "launcher.png"))
            window.iconphoto(True, self.icon)

        self.body = ttk.Frame(window, padding=(p(26), p(20), p(26), p(24)))
        self.body.pack(fill="both", expand=True)
        self.body.columnconfigure(0, weight=1)
        self._header()
        self._build_picker()
        self._controls()
        self._connection()
        self._refresh()
        self.path.trace_add("write", self._path_changed)
        self._path_changed()
        window.update_idletasks()
        window.minsize(max(p(604), window.winfo_reqwidth()), 1)

    def _header(self):
        theme, p = self.theme, self.theme.px
        header = ttk.Frame(self.body)
        header.grid(row=0, sticky="ew")
        ttk.Label(header, image=self.logo).pack(side="left")
        ttk.Label(header, text="Unity WebGL Launcher", font=theme.title).pack(side="left", padx=p(10))
        self.status = ttk.Label(header, font=theme.small, compound="left")
        self.status.pack(side="right", padx=(p(12), 0))
        tk.Frame(self.body, height=1, bg=LINE).grid(row=1, sticky="ew", pady=(p(17), p(19)))

    def _button(self, parent, text, glyph, command, style="Normal", color=TEXT):
        return ttk.Button(parent, text="  " + text, image=self.theme.icon(glyph, color),
                          command=command, style=style + ".TButton", cursor="hand2", compound="left")

    def _build_picker(self):
        theme, p = self.theme, self.theme.px
        ttk.Label(self.body, text="WebGL-билд", font=theme.bold).grid(row=2, sticky="w")
        picker = ttk.Frame(self.body)
        picker.grid(row=3, sticky="ew", pady=(p(9), p(20)))
        picker.columnconfigure(0, weight=1)
        self.path_entry = ttk.Entry(picker, textvariable=self.path, width=32, style="Path.TEntry", font=theme.body)
        self.path_entry.grid(row=0, column=0, sticky="nsew")
        self.path_entry.bind("<Return>", lambda _: self.toggle())
        self.placeholder = tk.Label(self.path_entry, text="Путь к index.html или папке",
                                    fg=MUTED, bg="#161b27", bd=0, font=theme.body, cursor="xterm")
        self.placeholder.bind("<Button-1>", lambda _: self.path_entry.focus_set())
        self.path_entry.bind("<FocusIn>", self._path_changed)
        self.path_entry.bind("<FocusOut>", self._path_changed)
        self.file_button = self._button(picker, "Файл", "file", self.choose_file)
        self.file_button.grid(row=0, column=1, padx=p(8))
        self.folder_button = self._button(picker, "Папка", "folder", self.choose_folder)
        self.folder_button.grid(row=0, column=2)

    def _controls(self):
        theme, p = self.theme, self.theme.px
        ttk.Label(self.body, text="Доступ", font=theme.bold).grid(row=4, sticky="w")
        modes = ttk.Frame(self.body)
        modes.grid(row=5, sticky="ew", pady=(p(9), 0))
        self.radios = []
        for i, (value, label) in enumerate([("local", "Только этот компьютер"), ("lan", "Телефон по Wi-Fi")]):
            modes.columnconfigure(i, weight=1, uniform="mode")
            radio = ttk.Radiobutton(modes, text="  " + label, variable=self.mode, value=value,
                                    image=theme.icon(value, MUTED), compound="left",
                                    command=self._refresh, style="Mode.TRadiobutton", cursor="hand2")
            radio.grid(row=0, column=i, sticky="ew", padx=(p(5) if i else 0, 0 if i else p(5)))
            self.radios.append(radio)
        self.sharing = ttk.Label(self.body, text="Пока сервер работает, папка билда доступна всей локальной сети.",
                                 font=theme.small, foreground=MUTED, wraplength=p(488))
        self.sharing.grid(row=6, sticky="w", pady=(p(9), 0))
        self.auto_check = ttk.Checkbutton(self.body, text="Открывать в браузере при запуске", variable=self.auto_open,
                                          command=self._save_preference, style="Auto.TCheckbutton", cursor="hand2")
        self.auto_check.grid(row=7, sticky="w", pady=(p(16), p(19)))
        self.actions = ttk.Frame(self.body)
        self.actions.grid(row=8, sticky="ew")
        self.actions.columnconfigure(0, weight=1)
        self.toggle_button = self._button(self.actions, "Запустить", "play", self.toggle, "Start", INK)
        self.toggle_button.grid(row=0, column=0, sticky="nsew")
        self.browser_button = self._button(self.actions, "Открыть в браузере", "open", self.open_browser)
        self.browser_button.grid(row=0, column=1, sticky="nsew", padx=(p(10), 0))

    def _connection(self):
        theme, p = self.theme, self.theme.px
        self.connection = ttk.Frame(self.body)
        self.connection.grid(row=9, sticky="ew", pady=(p(20), 0))
        self.connection.columnconfigure(0, weight=1)
        tk.Frame(self.connection, height=1, bg=LINE).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, p(17)))
        self.details = ttk.Frame(self.connection)
        self.details.grid(row=1, column=0, sticky="ew")
        self.details.columnconfigure(0, weight=1)
        self.address_title = ttk.Label(self.details, font=theme.bold)
        self.address_title.grid(row=0, sticky="w")
        self.address_box = ttk.Combobox(self.details, textvariable=self.address, state="readonly", width=22,
                                        font=theme.body, cursor="hand2")
        self.address_box.grid(row=1, sticky="ew", pady=(p(8), 0))
        self.address_box.bind("<<ComboboxSelected>>", self.update_qr)
        self.single_url = ttk.Entry(self.details, textvariable=self.address, width=22, state="readonly",
                                    font=theme.body, style="Path.TEntry")
        self.single_url.grid(row=1, sticky="nsew", pady=(p(8), 0))
        self.copy_button = self._button(self.details, "Копировать", "copy", self.copy)
        self.copy_button.grid(row=1, column=1, sticky="nsew", padx=(p(8), 0), pady=(p(8), 0))
        self.note_label = ttk.Label(self.details, textvariable=self.note, justify="left",
                                    wraplength=p(300), font=theme.small, foreground=MUTED)
        self.note_label.grid(row=2, column=0, columnspan=2, sticky="w", pady=(p(9), 0))
        self.qr_image_label = tk.Label(self.connection, bg="white", bd=0, padx=0, pady=0)
        self.qr_image_label.grid(row=1, column=1, sticky="e", padx=(p(18), 0))

    def _save_preference(self):
        try:
            save_auto_open(self.settings, self.auto_open.get())
        except OSError:
            messagebox.showwarning("Настройка не сохранена", "Выбор действует до закрытия лаунчера. "
                                   "Не удалось записать настройки на диск.", parent=self.window)

    def _path_changed(self, *_):
        if self.path.get() or self.window.focus_get() == self.path_entry:
            self.placeholder.place_forget()
        else:
            self.placeholder.place(x=self.theme.px(12), rely=0.5, anchor="w")

    def _choose(self, value):
        if value:
            self.path.set(value)
            self.path_entry.xview_moveto(1)
            self.toggle_button.focus_set()

    def choose_file(self):
        self._choose(filedialog.askopenfilename(parent=self.window, title="Выберите HTML-файл WebGL-билда",
                                               filetypes=[("HTML", "*.html *.htm")]))

    def choose_folder(self):
        self._choose(filedialog.askdirectory(parent=self.window, title="Папка с index.html"))

    def toggle(self):
        if self.preview.running:
            self.preview.stop()
            self._refresh()
            return
        if not self.path.get().strip():
            self.choose_file()
            if not self.path.get().strip():
                return
        try:
            self.preview.start(self.path.get(), lan=self.mode.get() == "lan")
        except (OSError, ValueError) as error:
            messagebox.showerror("Не удалось запустить", str(error), parent=self.window)
            return
        self._refresh()
        if self.auto_open.get():
            self.open_browser()

    def _refresh(self):
        theme = self.theme
        running, lan = self.preview.running, self.mode.get() == "lan"
        self.status.configure(text=" Работает" if running else " Остановлен",
                              image=theme.icon("dot", GREEN if running else MUTED),
                              foreground=GREEN if running else MUTED)
        for option, radio in zip(("local", "lan"), self.radios):
            radio.configure(image=theme.icon(option, ACCENT if option == self.mode.get() else MUTED))
        for widget in (self.path_entry, self.file_button, self.folder_button, *self.radios):
            widget.configure(state="disabled" if running else "normal")
        if lan:
            self.sharing.grid()
        else:
            self.sharing.grid_remove()
        self.toggle_button.configure(
            text="  Остановить" if running else "  Запустить",
            image=theme.icon("stop", ROSE) if running else theme.icon("play", INK),
            style="Stop.TButton" if running else "Start.TButton",
        )
        self.browser_button.configure(state="normal" if running else "disabled")
        self.address_box.grid_remove()
        self.single_url.grid_remove()
        self.copy_button.grid_remove()
        self.note_label.grid_remove()
        self.note.set("")
        addresses = (self.preview.phone_urls if lan else [self.preview.local_url]) if running else []
        self.address_box.configure(values=addresses)
        self.address.set(addresses[0] if addresses else "")
        if running:
            self.browser_button.grid()
            self.connection.grid()
            self.address_title.configure(text="Адрес для телефона" if lan else "Адрес на компьютере")
            if addresses:
                if len(addresses) > 1:
                    self.address_box.grid()
                else:
                    self.single_url.grid()
                if lan:
                    self.copy_button.grid(row=3, column=0, columnspan=2, sticky="w", padx=0, pady=(theme.px(9), 0))
                else:
                    self.copy_button.grid(row=1, column=1, columnspan=1, sticky="nsew",
                                          padx=(theme.px(8), 0), pady=(theme.px(8), 0))
            if lan:
                self.note_label.grid()
                if not addresses:
                    self.address_title.configure(text="Сетевой адрес не найден")
                    self.note.set("Подключитесь к Wi-Fi и перезапустите сервер. На компьютере билд уже доступен.")
                elif len(addresses) > 1:
                    self.note.set("Все ссылки открывают один билд. Если QR-код не сработал, выберите другой адрес.")
                else:
                    self.note.set("Подключите телефон к той же сети и отсканируйте QR-код.")
        else:
            self.browser_button.grid_remove()
            self.connection.grid_remove()
        self.update_qr()
        self._fit_window()

    def _fit_window(self):
        self.window.update_idletasks()
        width = max(self.theme.px(604), self.window.winfo_width(), self.window.winfo_reqwidth())
        height = self.window.winfo_reqheight()
        size = f"{width}x{height}"
        x, y = self.window.winfo_x(), self.window.winfo_y()
        screen_height = self.window.winfo_screenheight()
        if (self.window.winfo_ismapped() and 0 <= x < self.window.winfo_screenwidth()
                and 0 <= y < screen_height and y + height > screen_height - 90):
            size += f"+{x}+{max(0, screen_height - height - 90)}"
        self.window.geometry(size)

    def update_qr(self, event=None):
        self._reset_copy()
        self.qr_image_label.configure(image="")
        self.qr_image_label.grid_remove()
        self.qr_photo = None
        if not self.preview.running or self.mode.get() != "lan" or not self.address.get():
            return
        try:
            qr = qrcode.QRCode(border=4)
            qr.add_data(self.address.get())
            qr.make(fit=True)
            qr.box_size = max(1, self.theme.px(208) // (qr.modules_count + 2 * qr.border))
            image = qr.make_image(fill_color="black", back_color="white").convert("RGB")
            self.qr_photo = ImageTk.PhotoImage(image, master=self.window)
            self.qr_image_label.configure(image=self.qr_photo)
            self.qr_image_label.grid()
        except (ValueError, OSError, tk.TclError):
            self.note.set("Не удалось показать QR-код. Откройте ссылку на телефоне вручную.")
        if event is not None:
            self._fit_window()

    def open_browser(self):
        if self.preview.running:
            try:
                opened = webbrowser.open(self.preview.local_url)
            except (OSError, webbrowser.Error):
                opened = False
            if not opened:
                messagebox.showinfo("Адрес билда", "Откройте в браузере\n" + self.preview.local_url, parent=self.window)

    def _reset_copy(self):
        if self.copy_timer is not None:
            self.window.after_cancel(self.copy_timer)
            self.copy_timer = None
        self.copy_button.configure(text="  Копировать", image=self.theme.icon("copy", TEXT))

    def copy(self):
        if self.address.get():
            self._reset_copy()
            self.window.clipboard_clear()
            self.window.clipboard_append(self.address.get())
            self.copy_button.configure(text="  Скопировано", image=self.theme.icon("check", GREEN))
            self.copy_timer = self.window.after(1800, self._reset_copy)

    def close(self):
        self.preview.stop()
        self.window.destroy()


def main():
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("CodeWizaard.UnityWebGLLauncher")
    window = tk.Tk()
    Launcher(window)
    window.mainloop()
