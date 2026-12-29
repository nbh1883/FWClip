from app import *
import app

root = TkinterDnD.Tk()
root.tk.call("tk", "scaling", 1.32)
with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    app.CONFIG = d / "test.json"
    s = Studio(root)
    s.vars["preset"].set("Game Review")
    s.preset()
    s.vars["project"].set("Project Aurora")
    for name in [
        "01 Opening cinematic",
        "02 Character overview",
        "03 Gameplay capture",
        "04 Boss battle",
        "05 Inventory",
        "06 Exploration",
    ]:
        run(
            "-f",
            "lavfi",
            "-i",
            "testsrc2=s=320x180:r=24:d=1",
            "-c:v",
            "libx264",
            d / (name + ".mp4"),
        )
    s.add([d])
    assert len(s.paths) == 6
    s.list.selection_set(1)
    s.remove()
    assert len(s.paths) == 5
    s.add([d])
    app.filedialog.askdirectory = lambda **kw: str(d)
    s.review.invoke()

    def walk(w):
        for child in w.winfo_children():
            yield child
            yield from walk(child)

    passed = []

    def inspect():
        if not s.busy:
            print(s.status["text"])
            assert len(list(d.glob("*/*/*.mp4"))) == 5
            assert list(d.glob("*/Other/*.mp4"))
            passed.append(True)
            root.destroy()
            return
        wins = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
        if wins:
            w = wins[0]
            w.update_idletasks()
            children = list(walk(w))
            print(w.winfo_width(), w.winfo_height())
            next(c for c in children if isinstance(c, tk.Checkbutton)).invoke()
            box = [c for c in children if isinstance(c, ttk.Combobox)][1]
            box.set("Other")
            box.event_generate("<<ComboboxSelected>>")
            next(
                c
                for c in children
                if isinstance(c, tk.Button) and c["text"] == "Export selected"
            ).invoke()
        root.after(100, inspect)

    root.after(100, inspect)
    root.after(30000, root.destroy)
    root.mainloop()
    assert passed, "UI check failed or timed out"
