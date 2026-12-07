import json
import os
import sys
import time
import tkinter as tk

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

DEFAULT_CONFIG = {
    "crosshair": {
        "enabled": True,
        "style": "cross",
        "size": 24,
        "gap": 6,
        "thickness": 2,
        "color": "#00FF00",
        "dot": True,
        "dot_size": 2,
    },
    "fps": {"enabled": True, "update_ms": 500, "color": "#FFFFFF", "font_size": 16},
    "apps": [
        {"label": "YouTube", "package": "com.google.android.youtube"},
        {"label": "Chrome", "package": "com.android.chrome"},
    ],
    "hotkeys": {
        "toggle_crosshair": "c",
        "toggle_fps": "f",
        "exit": "Escape",
    },
}


def load_config():
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            user = json.load(f)
    except (OSError, json.JSONDecodeError):
        return DEFAULT_CONFIG
    merged = json.loads(json.dumps(DEFAULT_CONFIG))
    for section, values in user.items():
        if isinstance(values, dict) and isinstance(merged.get(section), dict):
            merged[section].update(values)
        else:
            merged[section] = values
    return merged


class AndroidApps:
    def __init__(self):
        self.available = False
        try:
            from jnius import autoclass

            ActivityThread = autoclass("android.app.ActivityThread")
            self.context = ActivityThread.currentApplication().getApplicationContext()
            self.pm = self.context.getPackageManager()
            self.Intent = autoclass("android.content.Intent")
            self.available = True
        except Exception as e:
            self.error = str(e)

    def launch(self, package):
        if not self.available:
            return False, "pyjnius недоступен (запуск только внутри Pydroid 3)"
        try:
            intent = self.pm.getLaunchIntentForPackage(package)
            if intent is None:
                return False, "Приложение не найдено: " + package
            intent.setAction(self.Intent.ACTION_MAIN)
            intent.addCategory(self.Intent.CATEGORY_LAUNCHER)
            intent.addFlags(self.Intent.FLAG_ACTIVITY_NEW_TASK)
            self.context.startActivity(intent)
            return True, "Запущено: " + package
        except Exception as e:
            return False, "Ошибка запуска: " + str(e)


class OverlayApp:
    def __init__(self, root, config):
        self.root = root
        self.config = config
        self.android = AndroidApps()

        self.root.title("Overlay")
        self.root.attributes("-fullscreen", True)
        self.root.configure(bg="#101014")

        self.canvas = tk.Canvas(self.root, bg="#101014", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", lambda e: self.redraw())

        self.topbar = tk.Frame(self.root, bg="#181820")
        self.topbar.place(relx=0, rely=0, relwidth=1, height=44)

        self.status = tk.Label(
            self.topbar, text="", bg="#181820", fg="#9aa0a6", font=("Monospace", 11)
        )
        self.status.pack(side=tk.LEFT, padx=10)

        exit_btn = tk.Button(
            self.topbar, text="✕", command=self.root.destroy,
            bg="#2a2a33", fg="#ffffff", relief=tk.FLAT, width=3,
        )
        exit_btn.pack(side=tk.RIGHT, padx=6, pady=6)

        self.build_launcher_buttons()

        self.fps_label = tk.Label(
            self.root, text="", bg="#101014", fg=self.config["fps"]["color"],
            font=("Monospace", self.config["fps"]["font_size"], "bold"),
        )
        self.fps_label.place(relx=0.0, rely=1.0, anchor="sw", x=10, y=-10)

        self.crosshair_items = []
        self._frames = 0
        self._fps_t0 = time.time()

        hk = self.config["hotkeys"]
        self.root.bind("<" + hk["toggle_crosshair"] + ">", lambda e: self.toggle_crosshair())
        self.root.bind("<" + hk["toggle_fps"] + ">", lambda e: self.toggle_fps())
        self.root.bind("<" + hk["exit"] + ">", lambda e: self.root.destroy())
        self.root.bind("<F11>", lambda e: self.toggle_fullscreen())

        if self.config["crosshair"]["enabled"]:
            self.draw_crosshair()
        self.update_fps()
        self.show_status(
            "pyjnius OK — запуск приложений включён"
            if self.android.available
            else "pyjnius недоступен: " + self.android.error
        )

    def build_launcher_buttons(self):
        apps = self.config.get("apps", [])
        if not apps:
            return
        bar = tk.Frame(self.root, bg="#101014")
        bar.place(relx=0.5, rely=1.0, anchor="s", y=-40)
        for app in apps:
            btn = tk.Button(
                bar,
                text=app.get("label", app.get("package", "?")),
                command=lambda p=app.get("package"): self.launch_app(p),
                bg="#23232c",
                fg="#e8e8e8",
                activebackground="#33333f",
                relief=tk.FLAT,
                padx=12,
                pady=6,
                font=("Monospace", 11),
            )
            btn.pack(side=tk.LEFT, padx=4)

    def launch_app(self, package):
        ok, msg = self.android.launch(package)
        self.show_status(msg)

    def show_status(self, text):
        self.status.config(text=text)
        self.root.after(3000, lambda: self.status.config(text=""))

    def draw_crosshair(self):
        c = self.config["crosshair"]
        self.canvas.delete("crosshair")
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        if w <= 1 or h <= 1:
            self.root.after(50, self.draw_crosshair)
            return
        cx, cy = w // 2, h // 2
        style = c["style"]
        color = c["color"]
        tag = "crosshair"
        if style in ("cross", "dot+cross"):
            s, gap, t = c["size"], c["gap"], c["thickness"]
            lines = [
                (cx, cy - gap - s, cx, cy - gap),
                (cx, cy + gap, cx, cy + gap + s),
                (cx - gap - s, cy, cx - gap, cy),
                (cx + gap, cy, cx + gap + s, cy),
            ]
            for x1, y1, x2, y2 in lines:
                self.canvas.create_line(
                    x1, y1, x2, y2, fill=color, width=t, tags=tag, capstyle=tk.ROUND
                )
        if style in ("dot", "dot+cross") or c.get("dot"):
            r = c.get("dot_size", 2)
            self.canvas.create_oval(
                cx - r, cy - r, cx + r, cy + r, fill=color, outline=color, tags=tag
            )
        self.crosshair_visible = True

    def clear_crosshair(self):
        self.canvas.delete("crosshair")
        self.crosshair_visible = False

    def toggle_crosshair(self):
        if getattr(self, "crosshair_visible", False):
            self.clear_crosshair()
            self.show_status("Прицел: выкл")
        else:
            self.draw_crosshair()
            self.show_status("Прицел: вкл")

    def toggle_fps(self):
        self.fps_on = not getattr(self, "fps_on", self.config["fps"]["enabled"])
        self.fps_label.config(text="" if not self.fps_on else self.fps_label.cget("text"))
        self.show_status("FPS: " + ("вкл" if self.fps_on else "выкл"))

    def toggle_fullscreen(self):
        self.root.attributes("-fullscreen", not self.root.attributes("-fullscreen"))

    def redraw(self):
        if getattr(self, "crosshair_visible", False):
            self.draw_crosshair()

    def update_fps(self):
        self._frames += 1
        now = time.time()
        elapsed = now - self._fps_t0
        if elapsed >= self.config["fps"]["update_ms"] / 1000.0:
            fps = self._frames / elapsed
            self._frames = 0
            self._fps_t0 = now
            if getattr(self, "fps_on", self.config["fps"]["enabled"]):
                self.fps_label.config(text="FPS: %d" % round(fps))
        self.root.after(50, self.update_fps)

    def run(self):
        self.root.mainloop()


def main():
    config = load_config()
    root = tk.Tk()
    app = OverlayApp(root, config)
    try:
        app.run()
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    main()
