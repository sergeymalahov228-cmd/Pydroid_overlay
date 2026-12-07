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
        "bg": "#101014",
        "panel": "#181820",
        "accent": "#00E5A0",
        "text": "#E8E8E8",
        "muted": "#9AA0A6",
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
        self.root.title("Gutierrez")
        self.root.attributes("-fullscreen", True)
        self.root.configure(bg=ui["bg"])

        header = tk.Frame(root, bg=ui["panel"])
        header.pack(fill=tk.X)
        tk.Label(
            header, text="Gutierrez", bg=ui["panel"], fg=ui["accent"],
            font=("Monospace", 20, "bold"),
        ).pack(side=tk.LEFT, padx=14, pady=10)
        tk.Button(
            header, text="✕", command=root.destroy, bg=ui["panel"], fg=ui["muted"],
            relief=tk.FLAT, width=3,
        ).pack(side=tk.RIGHT, padx=8)

        searchbar = tk.Frame(root, bg=ui["bg"])
        searchbar.pack(fill=tk.X, padx=12, pady=10)
        self.entry = tk.Entry(
            searchbar, bg=ui["panel"], fg=ui["text"], insertbackground=ui["text"],
            relief=tk.FLAT, font=("Monospace", ui["font_size"] + 2),
        )
        self.entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=8, padx=(0, 8))
        self.entry.bind("<Return>", lambda e: self.search())
        tk.Button(
            searchbar, text="🔍", command=self.search, bg=ui["accent"], fg="#001210",
            relief=tk.FLAT, font=("Monospace", ui["font_size"] + 2), width=4,
        ).pack(side=tk.RIGHT)

        engines_bar = tk.Frame(root, bg=ui["bg"])
        engines_bar.pack(fill=tk.X, padx=12)
        for name in config["engines"]:
            tk.Button(
                engines_bar, text=name.capitalize(), relief=tk.FLAT,
                bg=ui["panel"], fg=ui["text"], font=("Monospace", ui["font_size"] - 1),
                command=lambda n=name: self.search(n),
            ).pack(side=tk.LEFT, padx=(0, 6), pady=4)

        self.status = tk.Label(
            root, text="", bg=ui["bg"], fg=ui["muted"], font=("Monospace", ui["font_size"] - 1)
        )
        self.status.pack(fill=tk.X, padx=14, pady=(6, 0))

        listframe = tk.Frame(root, bg=ui["bg"])
        listframe.pack(fill=tk.BOTH, expand=True, padx=12, pady=8)
        self.listbox = tk.Listbox(
            listframe, bg=ui["bg"], fg=ui["text"], relief=tk.FLAT,
            font=("Monospace", ui["font_size"]), selectbackground=ui["accent"],
            selectforeground="#001210", activestyle="none",
        )
        self.listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.listbox.bind("<Double-Button-1>", self.open_selected)
        scrollbar = tk.Scrollbar(listframe, command=self.listbox.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.listbox.config(yscrollcommand=scrollbar.set)

        open_btn = tk.Button(
            root, text="Открыть", command=self.open_selected, bg=ui["panel"],
            fg=ui["accent"], relief=tk.FLAT, font=("Monospace", ui["font_size"]),
        )
        open_btn.pack(fill=tk.X, padx=12, pady=(0, 10), ipady=6)

        root.after(100, self.poll_queue)
        self.entry.focus()

    def search(self, engine=None):
        query = self.entry.get().strip()
        if not query:
            return
        engine = engine or self.config["search"]["default_engine"]
        if urllib.parse.urlparse(query).scheme in ("http", "https"):
            self.browser.open(query)
            return
        if engine != "gutierrez":
            url = self.config["engines"][engine].format(query=urllib.parse.quote_plus(query))
            self.browser.open(url)
            return
        self.status.config(text="Поиск: " + query + " ...")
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
                results.append((data["AbstractText"], data["AbstractURL"]))
            for topic in data.get("RelatedTopics", []):
                if "Topics" in topic:
                    for sub in topic["Topics"]:
                        if sub.get("FirstURL") and sub.get("Text"):
                            results.append((sub["Text"], sub["FirstURL"]))
                elif topic.get("FirstURL") and topic.get("Text"):
                    results.append((topic["Text"], topic["FirstURL"]))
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
        self.results = results
        self.listbox.delete(0, tk.END)
        if error:
            self.status.config(text=error)
        else:
            self.status.config(text="Gutierrez: %d результатов по «%s»" % (len(results), query))
            for i, (text, url) in enumerate(results, 1):
                self.listbox.insert(tk.END, "%d. %s" % (i, text.split(" - ")[0][:120]))
        self.root.after(100, self.poll_queue)

    def open_selected(self, event=None):
        selection = self.listbox.curselection()
        if not selection or not self.results:
            return
        index = selection[0]
        if index < len(self.results):
            self.browser.open(self.results[index][1])

    def run(self):
        self.root.mainloop()


def main():
    root = tk.Tk()
    GutierrezApp(root, load_config()).run()


if __name__ == "__main__":
    main()
