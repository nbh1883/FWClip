"""FWClip desktop application."""

import json
import os
import sys
import tempfile
import threading
import time
import subprocess
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinterdnd2 import DND_FILES, TkinterDnD
from PIL import Image, ImageTk
from engine import Path, CATEGORIES, analyze, export, Cancelled, safe, run

PRESETS = {
    "Anime Review": (1, 4),
    "Game Review": (15, 30),
    "YouTube Shorts": (1, 3),
    "General B-Roll": (3, 10),
    "Scene Detection Only": (0, 0),
    "Custom": (1, 4),
}
DEFAULT = dict(
    preset="Anime Review",
    low="1",
    high="4",
    trim="0",
    project="",
    encoder="CPU",
    quality="High",
    sensitivity="Adaptive",
    audio=False,
    dedup=False,
    groups=False,
    sources=False,
    continuous=False,
    markers=False,
)
CONFIG = Path(os.getenv("APPDATA") or Path.home()) / "FWClip" / "settings.json"
BG = "#10141c"
PANEL = "#1b2330"
FIELD = "#293448"
FG = "#f2f5fb"
DIM = "#afbdd2"
RED = "#dc3856"
MINT = "#66dec5"


def settings():
    try:
        d = json.loads(CONFIG.read_text(encoding="utf8"))
        return {k: d.get(k, v) for k, v in DEFAULT.items()}, d.get("custom", {})
    except (ValueError, OSError, AttributeError):
        return DEFAULT.copy(), {}


def save(o):
    CONFIG.parent.mkdir(exist_ok=True, parents=True)
    tmp = CONFIG.with_suffix(".tmp")
    tmp.write_text(json.dumps(o), encoding="utf8")
    tmp.replace(CONFIG)


def options(values):
    o = dict(values)
    o.update(low=float(o["low"]), high=float(o["high"]), trim=int(o["trim"]))
    if not (
        0 <= o["low"] <= o["high"] <= 3600
        and (o["high"] >= 0.1 or o["high"] == 0)
        and 0 <= o["trim"] <= 120
    ):
        raise ValueError("Check duration or trim values.")
    o["strict"] = o["preset"] == "Anime Review"
    if o["strict"] and not o["low"]:
        raise ValueError(
            "Anime needs a positive minimum. Use Custom for unrestricted clips."
        )
    if o["markers"] and (not o["high"] or o["trim"]):
        raise ValueError("Markers require a maximum and zero trim.")
    return o


def openfile(path):
    if os.name == "nt":
        os.startfile(path)
    else:
        subprocess.Popen(["xdg-open", str(path)])


def frame(parent, color=PANEL, **kw):
    return tk.Frame(parent, bg=color, **kw)


def label(p, t, fg=FG, size=10, bold=False, **kw):
    return tk.Label(
        p,
        text=t,
        bg=p["bg"],
        fg=fg,
        font=(FONT, size, "bold" if bold else "normal"),
        anchor="w",
        **kw,
    )


def button(p, t, fn, accent=False):
    return tk.Button(
        p,
        text=t,
        command=fn,
        relief="flat",
        bd=0,
        padx=13,
        pady=7,
        bg=RED if accent else FIELD,
        fg=FG,
        activebackground="#465775",
        activeforeground=FG,
        cursor="hand2",
        disabledforeground="#8190a6",
    )


def combo(p, var, values, width):
    return ttk.Combobox(
        p, textvariable=var, values=values, width=width, state="readonly"
    )


def field(p, var, width):
    return tk.Entry(
        p,
        textvariable=var,
        width=width,
        bg=FIELD,
        fg=FG,
        insertbackground=FG,
        relief="flat",
        highlightthickness=1,
        highlightbackground="#38465a",
        highlightcolor=MINT,
    )


def tick(p, t, v):
    return tk.Checkbutton(
        p,
        text=t,
        variable=v,
        bg=p["bg"],
        fg=FG,
        activebackground=p["bg"],
        activeforeground=FG,
        selectcolor=FIELD,
        anchor="w",
        bd=0,
        highlightthickness=0,
    )


FONT = "Segoe UI" if os.name == "nt" else "DejaVu Sans"


class Studio:
    def __init__(self, root):
        self.root = root
        root.title("FWClip   /   Final Weapon")
        root.configure(bg=BG, padx=24, pady=18)
        root.option_add("*Font", (FONT, 10))
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "TCombobox", padding=5, arrowcolor=FG, background=FIELD, bordercolor=FIELD
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", FIELD)],
            foreground=[("readonly", FG)],
            selectbackground=[("readonly", FIELD)],
            selectforeground=[("readonly", FG)],
        )
        style.configure(
            "Horizontal.TProgressbar",
            background=MINT,
            troughcolor=FIELD,
            borderwidth=0,
            thickness=5,
        )
        initial, self.custom = settings()
        self.vars = {
            k: (tk.BooleanVar if isinstance(v, bool) else tk.StringVar)(
                value=initial[k]
            )
            for k, v in DEFAULT.items()
        }
        self.paths = []
        self.stop = threading.Event()
        self.busy = False
        self.previewdir = tempfile.TemporaryDirectory()
        top = frame(root, BG)
        top.pack(fill="x", pady=(0, 15))
        label(top, "FW", "#ff5472", 21, True).pack(side="left")
        label(top, "Clip", FG, 21, True).pack(side="left")
        label(top, "    /    FINAL WEAPON", DIM, 9, True).pack(side="left")
        label(top, "●   LOCAL PROCESSING", MINT, 9, True).pack(side="right")
        body = frame(root, BG)
        body.pack(fill="both", expand=True)
        left = frame(body, padx=16, pady=13)
        left.pack(side="left", fill="both", expand=True, padx=(0, 12))
        right = frame(body, padx=16, pady=13)
        right.pack(side="right", fill="y")
        label(left, "Source queue", FG, 13, True).pack(fill="x")
        label(left, "Drop videos or folders here", DIM).pack(fill="x", pady=(2, 10))
        self.list = tk.Listbox(
            left,
            bg=BG,
            fg=FG,
            selectbackground="#674255",
            width=36,
            height=11,
            activestyle="none",
            highlightthickness=0,
            bd=8,
            relief="flat",
            selectmode="extended",
        )
        self.list.pack(fill="both", expand=True)
        self.list.drop_target_register(DND_FILES)
        self.list.dnd_bind("<<Drop>>", lambda e: self.add(root.tk.splitlist(e.data)))
        self.list.bind("<Delete>", lambda e: self.remove())
        row = frame(left)
        row.pack(fill="x", pady=10)
        for t, fn in [
            ("Add files", lambda: self.add(filedialog.askopenfilenames())),
            ("Folder", lambda: self.add([filedialog.askdirectory()])),
            ("Remove", self.remove),
            ("Clear", lambda: self.remove(True)),
        ]:
            button(row, t, fn).pack(side="left", padx=(0, 4))
        label(left, "Project name", DIM).pack(fill="x")
        field(left, self.vars["project"], 25).pack(fill="x", ipady=5, pady=(3, 10))
        label(left, "Output folders", FG, 11, True).pack(fill="x")
        for k, t in [("groups", "By category"), ("sources", "By source video")]:
            tick(left, t, self.vars[k]).pack(fill="x", pady=2)
        label(left, "Review clips to change folder assignments.", DIM, 9).pack(
            fill="x", pady=4
        )
        label(right, "Clip settings", FG, 13, True).pack(fill="x")
        v = self.vars
        line = frame(right)
        line.pack(fill="x", pady=(10, 6))
        self.menu = combo(line, v["preset"], list(PRESETS) + list(self.custom), 22)
        self.menu.pack(side="left", fill="x", expand=True)
        self.menu.bind("<<ComboboxSelected>>", self.preset)
        button(line, "Save preset", self.savepreset).pack(side="right", padx=(8, 0))
        line = frame(right)
        line.pack(fill="x", pady=5)
        for k, t in [
            ("low", "Min (sec)"),
            ("high", "Max (sec)"),
            ("trim", "Trim / edge (fr)"),
        ]:
            col = frame(line)
            col.pack(side="left", expand=True, fill="x", padx=(0, 6))
            label(col, t, DIM, 9).pack(fill="x")
            field(col, v[k], 10).pack(fill="x", ipady=4, pady=3)
        self.hint = label(right, "", MINT, 9)
        self.hint.pack(fill="x", pady=4)
        for k, t in [
            ("continuous", "Continuous footage"),
            ("markers", "Highlights from chapters or marker CSV"),
            ("audio", "Keep original audio"),
            ("dedup", "Skip near-duplicates"),
        ]:
            tick(right, t, v[k]).pack(fill="x", pady=3)
        for k, t, items in [
            ("sensitivity", "Cut sensitivity", ["Adaptive", "Low", "Standard", "High"]),
            (
                "encoder",
                "Encoder",
                ["CPU", "Auto", "NVIDIA", "AMD", "Intel", "Copy if safe"],
            ),
            ("quality", "Quality", ["High", "Balanced", "Compact"]),
        ]:
            line = frame(right)
            line.pack(fill="x", pady=5)
            label(line, t, DIM).pack(side="left")
            combo(line, v[k], items, 19).pack(side="right")
        v["continuous"].trace_add("write", self.hints)
        v["markers"].trace_add("write", self.hints)
        self.hints()
        self.status = label(root, "Ready   •   Add a video to begin", DIM, 9)
        self.status.pack(fill="x", pady=(14, 6))
        self.bar = ttk.Progressbar(root, maximum=100)
        self.bar.pack(fill="x")
        row = frame(root, BG)
        row.pack(fill="x", pady=(14, 0))
        self.open = button(row, "Open output", None)
        self.open.pack(side="left")
        self.open.config(state="disabled")
        self.cancel = button(row, "Cancel", self.stop.set)
        self.cancel.pack(side="left", padx=8)
        self.cancel.config(state="disabled")
        self.go = button(row, "Generate clips", lambda: self.start(False), True)
        self.go.pack(side="right")
        self.review = button(row, "Review clips", lambda: self.start(True))
        self.review.pack(side="right", padx=8)
        root.protocol("WM_DELETE_WINDOW", self.close)

    def hints(self, *args):
        t = "Scene cuts • short shots are skipped"
        if self.vars["continuous"].get():
            t = "Continuous • scene cuts ignored"
        if self.vars["markers"].get():
            t = "Markers • max sets window length"
        self.hint.config(text=t)

    def values(self):
        return {k: v.get() for k, v in self.vars.items()}

    def preset(self, event=None):
        p = self.vars["preset"].get()
        if p in self.custom:
            d = self.custom[p]
        else:
            a, b = PRESETS[p]
            d = dict(
                low=a,
                high=b,
                continuous=p == "Game Review",
                groups=p == "Game Review",
                markers=False,
                trim=0,
            )
        for k, val in d.items():
            self.vars[k].set(val)

    def savepreset(self):
        from tkinter.simpledialog import askstring

        name = (askstring("Save preset", "New preset name") or "").strip()
        if not name:
            return
        if name in PRESETS or name in self.custom:
            return messagebox.showerror("Preset", "Choose a unique name.")
        self.custom[name] = {
            k: v for k, v in self.values().items() if k not in ("preset", "project")
        }
        self.menu.config(values=list(PRESETS) + list(self.custom))
        self.vars["preset"].set(name)
        self.persist()

    def persist(self):
        try:
            save(dict(self.values(), custom=self.custom))
        except OSError as e:
            messagebox.showwarning("Could not save preferences", str(e))

    def close(self):
        if self.busy:
            self.stop.set()
            self.status.config(text="Stopping… Close after cancellation.")
            return
        self.persist()
        self.root.destroy()

    def add(self, files):
        if self.busy:
            return
        for f in files:
            if not f:
                continue
            src = Path(f)
            for p in sorted(src.rglob("*")) if src.is_dir() else [src]:
                if (
                    p.is_file()
                    and p.suffix.lower()
                    in (".mp4", ".mkv", ".mov", ".webm", ".avi", ".m4v", ".ts", ".mxf")
                    and p not in self.paths
                ):
                    self.paths.append(p)
                    self.list.insert("end", p.name)
        self.status.config(text=f"{len(self.paths)} sources queued   /   H.264 MP4")

    def remove(self, all=False):
        if self.busy:
            return
        for i in reversed(range(len(self.paths)) if all else self.list.curselection()):
            del self.paths[i]
            self.list.delete(i)
        self.add([])

    def setbusy(self, b):
        self.busy = b
        for btn in (self.go, self.review):
            btn.config(state="disabled" if b else "normal")
        self.cancel.config(state="normal" if b else "disabled")

    def start(self, review):
        if not self.paths:
            return messagebox.showinfo("Queue", "Add videos first.")
        try:
            self.o = options(self.values())
        except ValueError as e:
            return messagebox.showerror("Settings", str(e))
        self.persist()
        self.stop.clear()
        self.setbusy(True)
        paths = self.paths.copy()

        def job():
            self.clips, self.log = analyze(
                paths, self.o, lambda x, m: self.progress(x * 0.45, m), self.stop
            )
            self.root.after(0, self.choose if review and self.clips else self.write)

        self.task(job)

    def task(self, fn):
        def work():
            try:
                fn()
            except Cancelled:
                self.root.after(
                    0, self.finish, "Cancelled • completed files retained", False
                )
            except Exception as e:
                self.root.after(0, self.finish, str(e)[:110], False)

        threading.Thread(target=work, daemon=True).start()

    def progress(self, x, msg):
        self.root.after(0, self.bar.config, {"value": x * 100})
        self.root.after(0, self.status.config, {"text": f"{x:.0%}   /   {msg[:78]}"})

    def finish(self, msg, ok=True):
        self.setbusy(False)
        self.status.config(text=msg)
        if ok:
            self.bar.config(value=100)
            self.root.bell()

    def write(self):
        if self.stop.is_set():
            return self.finish("Cancelled", False)
        dest = filedialog.askdirectory(title="Create output folder here")
        if not dest:
            return self.finish("Cancelled", False)
        try:
            out = Path(tempfile.mkdtemp(prefix=safe(self.o["project"]) + "-", dir=dest))
        except OSError as e:
            return self.finish(str(e), False)
        self.open.config(state="normal", command=lambda: openfile(out))

        def job():
            t = time.monotonic()

            def progress(x, m):
                eta = (
                    f"   /   ~{round((time.monotonic()-t)*(1-x)/x)}s left" if x else ""
                )
                self.progress(0.45 + 0.55 * x, m + eta)

            n = export(self.clips, self.log, out, self.o, progress, self.stop)
            errors = sum(str(row[3]).startswith("ERROR") for row in self.log)
            msg = f"{n} clips exported   /   {errors} errors   /   See sources.csv"
            if self.o.get("_failed"):
                msg += "   /   Encoder fallback used"
            self.root.after(0, self.finish, msg)

        self.task(job)

    def choose(self):
        win = tk.Toplevel(self.root, bg=BG, padx=16, pady=16)
        win.title("Review clips")
        win.grab_set()
        top = frame(win, BG)
        top.pack(fill="x")
        title = label(top, "", FG, 12, True)
        title.pack(side="left")
        grid = frame(win, BG)
        grid.pack(pady=8)
        foot = frame(win, BG)
        foot.pack(fill="x")
        summary = label(foot, "", DIM, 9)
        summary.pack(side="left")
        page = 0

        def update():
            chosen = [c for c in self.clips if c.keep]
            # Approximate output from source average bitrate.
            mb = sum(self.rates.get(c.src, 0) * c.duration for c in chosen) / 1e6
            summary.config(
                text=f"{len(chosen)} selected   /   ~{mb:.1f} MB at source bitrate"
            )

        self.rates = {}
        for c in self.clips:
            self.rates[c.src] = c.source_duration
        self.rates = {
            p: p.stat().st_size / d for p, d in self.rates.items() if p.exists()
        }

        def select(b):
            for c in self.clips:
                c.keep = b
            show(page)

        def preview(c):
            path = Path(self.previewdir.name) / f"{id(c)}.mp4"
            try:
                run(
                    "-y",
                    "-ss",
                    c.start / c.fps,
                    "-i",
                    c.src,
                    "-t",
                    min(8, c.duration),
                    "-vf",
                    "scale=480:-2",
                    "-an",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "ultrafast",
                    path,
                )
                openfile(path)
            except Exception as e:
                messagebox.showerror("Preview", str(e), parent=win)

        def show(n):
            nonlocal page
            page = max(0, min(n, (len(self.clips) - 1) // 6))
            title.config(text=f"Review   /   {page+1} of {(len(self.clips)+5)//6}")
            for widget in grid.winfo_children():
                widget.destroy()
            for i, c in enumerate(self.clips[page * 6 : page * 6 + 6]):
                card = frame(grid, padx=8, pady=6)
                card.grid(row=i // 3, column=i % 3, padx=4, pady=4)
                photo = ImageTk.PhotoImage(
                    Image.fromarray(c.sample[1]).resize((224, 126))
                )
                btn = tk.Button(
                    card,
                    image=photo,
                    command=lambda c=c: preview(c),
                    bd=0,
                    cursor="hand2",
                )
                btn.image = photo
                btn.pack()
                label(card, c.src.name[:26], DIM, 9).pack(fill="x")
                v = tk.BooleanVar(value=c.keep)
                box = tick(
                    card, f"{c.start/c.fps:.1f}s  +{c.duration:.1f}s  {c.note[:9]}", v
                )
                box.config(
                    command=lambda v=v, c=c: (setattr(c, "keep", v.get()), update())
                )
                box.pack(fill="x")
                group = tk.StringVar(value=c.group)
                cb = combo(card, group, CATEGORIES, 20)
                cb.var = group
                cb.bind(
                    "<<ComboboxSelected>>",
                    lambda e, c=c: (
                        setattr(c, "group", e.widget.get()),
                        self.o.update(groups=True),
                        self.vars["groups"].set(True),
                    ),
                )
                cb.pack(fill="x")
            update()

        def leave(go):
            win.destroy()
            if go:
                self.write()
            else:
                self.finish("Review closed", False)

        for t, f in [
            ("Next", lambda: show(page + 1)),
            ("Previous", lambda: show(page - 1)),
            ("None", lambda: select(False)),
            ("All", lambda: select(True)),
        ]:
            button(top, t, f).pack(side="right", padx=2)
        button(foot, "Export selected", lambda: leave(True), True).pack(side="right")
        button(foot, "Back", lambda: leave(False)).pack(side="right", padx=6)
        win.protocol("WM_DELETE_WINDOW", lambda: leave(False))
        show(0)


if __name__ == "__main__":
    root = TkinterDnD.Tk()
    studio = Studio(root)
    if "--self-test" in sys.argv:
        root.withdraw()
        from test_engine import smoke

        try:
            studio.vars["preset"].set("Game Review")
            studio.preset()
            assert studio.vars["groups"].get()
            smoke()
        except Exception:
            sys.exit(1)
        sys.exit(0)
    root.mainloop()
