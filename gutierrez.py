import json
import os
import queue
import threading
import tkinter as tk
import urllib.parse
import urllib.request

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

DEFAULT_CONFIG = {
    "search": {"default_engine": "gutierrez", "results_limit": 15, "timeout_sec": 10},
    "engines": {
        "gutierrez": "https://api.duckduckgo.com/?q={query}&format=json&no_html=1&skip_disambig=1",
        "google": "https://www.google.com/search?q={query}",
        "youtube": "https://www.youtube.com/results?search_query={query}",
        "wikipedia": "https://ru.wikipedia.org/w/index.php?search={query}",
    },
    "ui": {
        "bg": "#0d1117",
        "panel": "#161b22",
        "header_bg": "#010409",
        "border": "#30363d",
        "accent": "#fb8532",
        "link": "#f78166",
        "text": "#e6edf3",
        "muted": "#8b949e",
        "font_size": 13,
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


class Browser:
    def __init__(self):
        self.android = False
        try:
            from jnius import autoclass

            ActivityThread = autoclass("android.app.ActivityThread")
            self.context = ActivityThread.currentApplication().getApplicationContext()
            self.Intent = autoclass("android.content.Intent")
            self.Uri = autoclass("android.net.Uri")
            self.android = True
        except Exception:
            import webbrowser

            self._webbrowser = webbrowser

    def open(self, url):
        if self.android:
            intent = self.Intent(self.Intent.ACTION_VIEW, self.Uri.parse(url))
            intent.addFlags(self.Intent.FLAG_ACTIVITY_NEW_TASK)
            self.context.startActivity(intent)
        else:
            self._webbrowser.open(url)


class GutierrezApp:
    def __init__(self, root, config):
        self.root = root
        self.config = config
        self.browser = Browser()
        self.results = []
        self.queue = queue.Queue()

        ui = config["ui"]
        self.ui = ui
        self.root.title("Gutierrez")
        self.root.attributes("-fullscreen", True)
        self.root.configure(bg=ui["bg"])

        header = tk.Frame(root, bg=ui["header_bg"])
        header.pack(fill=tk.X)

        logo = tk.Canvas(header, width=30, height=30, bg=ui["header_bg"], highlightthickness=0)
        logo.pack(side=tk.LEFT, padx=(16, 8), pady=8)
        logo.create_rectangle(3, 3, 27, 27, fill=ui["accent"], outline="")
        logo.create_text(15, 15, text="G", fill="#0d1117", font=("Monospace", 14, "bold"))

        tk.Label(
            header, text="Gutierrez", bg=ui["header_bg"], fg=ui["text"],
            font=("Monospace", 16, "bold"),
        ).pack(side=tk.LEFT)

        exit_btn = tk.Button(
            header, text="✕", command=root.destroy, bg=ui["header_bg"], fg=ui["muted"],
            relief=tk.FLAT, font=("Monospace", 12), width=3, activebackground=ui["header_bg"],
            activeforeground=ui["text"], bd=0,
        )
        exit_btn.pack(side=tk.RIGHT, padx=10)

        search_wrap = tk.Frame(root, bg=ui["bg"])
        search_wrap.pack(fill=tk.X, padx=16, pady=(14, 0))

        search_box = tk.Frame(
            search_wrap, bg=ui["bg"], highlightbackground=ui["border"],
            highlightcolor=ui["accent"], highlightthickness=1,
        )
        search_box.pack(fill=tk.X)

        self.entry = tk.Entry(
            search_box, bg=ui["panel"], fg=ui["text"], insertbackground=ui["text"],
            relief=tk.FLAT, font=("Monospace", ui["font_size"] + 2), bd=0,
        )
        self.entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=9, padx=(12, 8))
        self.entry.bind("<Return>", lambda e: self.search())
        self.entry.bind("<FocusIn>", self._clear_placeholder)
        self.entry.bind("<FocusOut>", self._set_placeholder)
        self._set_placeholder()

        search_btn = tk.Button(
            search_box, text="Search", command=self.search, bg=ui["accent"], fg="#0d1117",
            relief=tk.FLAT, font=("Monospace", ui["font_size"], "bold"),
            activebackground="#ff9d54", activeforeground="#0d1117", bd=0,
        )
        search_btn.pack(side=tk.RIGHT, padx=8, pady=6, ipadx=12, ipady=3)

        engines_bar = tk.Frame(root, bg=ui["bg"])
        engines_bar.pack(fill=tk.X, padx=16, pady=(10, 0))
        tk.Label(
            engines_bar, text="Искать в:", bg=ui["bg"], fg=ui["muted"],
            font=("Monospace", ui["font_size"] - 1),
        ).pack(side=tk.LEFT, padx=(0, 8))
        for name in config["engines"]:
            btn = tk.Button(
                engines_bar, text=name.capitalize(), relief=tk.FLAT,
                bg=ui["panel"], fg=ui["text"], font=("Monospace", ui["font_size"] - 1),
                activebackground=ui["panel"], activeforeground=ui["link"],
                highlightbackground=ui["border"], highlightcolor=ui["border"],
                highlightthickness=1, bd=0,
                command=lambda n=name: self.search(n),
            )
            btn.pack(side=tk.LEFT, padx=(0, 8), ipadx=8, ipady=2)

        self.count_label = tk.Label(
            root, text="", bg=ui["bg"], fg=ui["muted"],
            font=("Monospace", ui["font_size"] - 1),
        )
        self.count_label.pack(fill=tk.X, padx=16, pady=(12, 4))

        divider = tk.Frame(root, bg=ui["border"], height=1)
        divider.pack(fill=tk.X, padx=16)

        listframe = tk.Frame(root, bg=ui["bg"])
        listframe.pack(fill=tk.BOTH, expand=True, padx=16, pady=0)

        self.canvas = tk.Canvas(listframe, bg=ui["bg"], highlightthickness=0, bd=0)
        self.scroll = tk.Scrollbar(listframe, orient=tk.VERTICAL, command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.results_frame = tk.Frame(self.canvas, bg=ui["bg"])
        self._inner = self.canvas.create_window((0, 0), window=self.results_frame, anchor="nw")
        self.results_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.canvas.bind(
            "<Configure>",
            lambda e: self.canvas.itemconfig(self._inner, width=e.width),
        )
        self.canvas.bind_all("<MouseWheel>", self._on_wheel)

        footer = tk.Frame(root, bg=ui["header_bg"])
        footer.pack(fill=tk.X, side=tk.BOTTOM)
        tk.Label(
            footer, text="Gutierrez — быстрый поиск", bg=ui["header_bg"], fg=ui["muted"],
            font=("Monospace", 10),
        ).pack(pady=4)

        root.after(100, self.poll_queue)
        self.entry.focus()

    def _on_wheel(self, event):
        self.canvas.yview_scroll(-1 * (event.delta // 120), "units")

    def _set_placeholder(self, event=None):
        if not self.entry.get():
            self.entry.insert(0, "Search or jump to…")
            self.entry.config(fg=self.ui["muted"])

    def _clear_placeholder(self, event=None):
        if self.entry.get() == "Search or jump to…":
            self.entry.delete(0, tk.END)
            self.entry.config(fg=self.ui["text"])

    def search(self, engine=None):
        query = self.entry.get().strip()
        if not query or query == "Search or jump to…":
            return
        engine = engine or self.config["search"]["default_engine"]
        if urllib.parse.urlparse(query).scheme in ("http", "https"):
            self.browser.open(query)
            return
        if engine != "gutierrez":
            url = self.config["engines"][engine].format(query=urllib.parse.quote_plus(query))
            self.browser.open(url)
            return
        self.count_label.config(text="Поиск «%s»…" % query)
        threading.Thread(target=self._fetch, args=(query,), daemon=True).start()

    def _fetch(self, query):
        limit = self.config["search"]["results_limit"]
        timeout = self.config["search"]["timeout_sec"]
        url = self.config["engines"]["gutierrez"].format(query=urllib.parse.quote_plus(query))
        results, error = [], None
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Gutierrez/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if data.get("AbstractText") and data.get("AbstractURL"):
                results.append((data["Heading"] or query, data["AbstractText"], data["AbstractURL"]))
            for topic in data.get("RelatedTopics", []):
                if "Topics" in topic:
                    for sub in topic["Topics"]:
                        if sub.get("FirstURL") and sub.get("Text"):
                            title, _, snippet = sub["Text"].partition(" - ")
                            results.append((title, snippet, sub["FirstURL"]))
                elif topic.get("FirstURL") and topic.get("Text"):
                    title, _, snippet = topic["Text"].partition(" - ")
                    results.append((title, snippet, topic["FirstURL"]))
                if len(results) >= limit:
                    break
            if not results:
                error = "Ничего не найдено. Попробуйте Google, YouTube или Wikipedia."
        except Exception as e:
            error = "Ошибка сети: " + str(e)
        self.queue.put((query, results, error))

    def poll_queue(self):
        try:
            query, results, error = self.queue.get_nowait()
        except queue.Empty:
            self.root.after(100, self.poll_queue)
            return
        self.render_results(query, results, error)
        self.root.after(100, self.poll_queue)

    def render_results(self, query, results, error):
        ui = self.ui
        for child in self.results_frame.winfo_children():
            child.destroy()
        self.results = results
        self.canvas.yview_moveto(0)
        if error:
            self.count_label.config(text=error)
            return
        self.count_label.config(text="%d результатов по «%s»" % (len(results), query))
        for i, (title, snippet, url) in enumerate(results):
            item = tk.Frame(self.results_frame, bg=ui["bg"])
            item.pack(fill=tk.X, pady=6)
            btn = tk.Button(
                item, text=title[:90], anchor="w", justify=tk.LEFT,
                bg=ui["bg"], fg=ui["link"], relief=tk.FLAT, bd=0,
                activebackground=ui["bg"], activeforeground=ui["accent"],
                font=("Monospace", ui["font_size"] + 1, "bold"),
                command=lambda u=url: self.browser.open(u),
            )
            btn.pack(fill=tk.X)
            if snippet:
                tk.Label(
                    item, text=snippet[:200], anchor="w", justify=tk.LEFT, wraplength=900,
                    bg=ui["bg"], fg=ui["text"], font=("Monospace", ui["font_size"] - 1),
                ).pack(fill=tk.X)
            tk.Label(
                item, text=url[:100], anchor="w", bg=ui["bg"], fg=ui["muted"],
                font=("Monospace", ui["font_size"] - 2),
            ).pack(fill=tk.X)
            if i < len(results) - 1:
                tk.Frame(self.results_frame, bg=ui["border"], height=1).pack(fill=tk.X, pady=2)

    def run(self):
        self.root.mainloop()


def main():
    root = tk.Tk()
    GutierrezApp(root, load_config()).run()


if __name__ == "__main__":
    main()
