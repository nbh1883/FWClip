import unittest, threading, shutil, tempfile, csv
from pathlib import Path
from unittest.mock import patch
import engine as E
import app


class StudioTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.stop = threading.Event()
        self.o = app.options(app.DEFAULT)
        self.src = self.root / "Character demo.mp4"
        self.cb = lambda *a: None

    def video(self, duration=9, rate=24):
        E.run(
            "-f",
            "lavfi",
            "-i",
            f"color=red:d={duration}:r={rate}:s=160x90",
            "-c:v",
            "libx264",
            self.src,
        )

    def scan(self, *paths):
        return E.analyze(paths or [self.src], self.o, self.cb, self.stop)

    def write(self, clips, log):
        return E.export(clips, log, self.root, self.o, self.cb, self.stop)

    def test_presets(self):
        self.assertEqual(app.PRESETS["Anime Review"], (1, 4))
        self.assertEqual(app.PRESETS["Game Review"], (15, 30))
        for a, b in [(-1, 4), (5, 2), (0, 0), (1, float("nan"))]:
            with self.assertRaises(ValueError):
                app.options(dict(app.DEFAULT, low=a, high=b))

    def test_anime_limits(self):
        self.video(12.3, "24000/1001")
        clips, log = self.scan()
        self.assertEqual(self.write(clips, log), 4)
        for file in self.root.glob("FW*.mp4"):
            fps, data, _ = E.detect(file)
            self.assertTrue(1 <= len(data) / fps <= 4)

    def test_short(self):
        self.video(0.5)
        self.o.update(continuous=True)
        self.assertFalse(self.scan()[0])

    def test_custom_trim(self):
        self.video(5)
        self.o.update(low=1, high=2, trim=12)
        clips, _ = self.scan()
        self.assertEqual([c.duration for c in clips], [2, 2])
        self.assertEqual(clips[0].start, 12)

    def test_categories(self):
        for label, result in [
            ("gameplay", "Gameplay"),
            ("boss battle", "Combat"),
            ("CUTSCENE", "Story"),
            ("unknown", "Unsorted"),
            ("UI", "Menus"),
            ("portrait", "Character"),
        ]:
            self.assertEqual(E.category(label), result)
        self.assertEqual(E.safe("CON"), "_CON")
        self.assertNotIn("/", E.safe("../a/b"))

    def test_output_and_errors(self):
        self.video()
        bad = self.root / "broken.mp4"
        bad.write_bytes(b"bad")
        self.o.update(project="FW Demo", groups=True, sources=True)
        clips, log = self.scan(bad, self.src)
        self.assertEqual(clips[0].group, "Character")
        clips[0].group = "Story"
        clips[1].keep = False
        self.assertEqual(self.write(clips, log), 2)
        self.assertTrue(
            (
                self.root / "Story/Character_demo/FW_Demo_Character_demo_0001.mp4"
            ).exists()
        )
        self.assertEqual(len(list((self.root / "Character").rglob("*.mp4"))), 1)
        self.assertIn(
            "ERROR", (self.root / "sources.csv").read_text(encoding="utf-8-sig")
        )

    def test_markers(self):
        self.video()
        self.src.with_suffix(".markers.csv").write_text(
            "seconds,label\n1,story\n8,combat\n11,ignore\n"
        )
        self.o.update(markers=True)
        clips, _ = self.scan()
        self.assertEqual(
            [(c.start, c.end, c.group) for c in clips],
            [(0, 96, "Story"), (120, 216, "Combat")],
        )

    def test_chapters(self):
        self.video()
        meta = self.root / "ch.txt"
        meta.write_text(
            ";FFMETADATA1\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=0\nEND=9000\ntitle=Story\n"
        )
        dest = self.root / "out.mkv"
        E.run("-i", self.src, "-i", meta, "-map_chapters", "1", "-c", "copy", dest)
        self.assertEqual(E.markers(dest, self.stop), [(0, "Story")])

    def test_cancel_scan(self):
        self.video()
        self.cb = lambda *a: self.stop.set()
        with self.assertRaises(E.Cancelled):
            self.scan()

    def test_cancel_export(self):
        self.video()
        clips, log = self.scan()
        self.cb = lambda x, m: self.stop.set() if x > 0 else None
        with self.assertRaises(E.Cancelled):
            self.write(clips, log)
        self.assertEqual(len(list(self.root.glob("FW*.mp4"))), 1)
        self.assertFalse((self.root / "encoding.mp4").exists())

    def test_gpu_fallback(self):
        self.video(2)
        self.o["encoder"] = "Auto"
        clips, log = self.scan()
        real = E.run

        def fake(*a, **kw):
            if "libx264" not in a:
                raise RuntimeError("Unavailable")
            return real(*a, **kw)

        with patch.object(E, "run", fake):
            self.assertEqual(self.write(clips, log), 1)
        self.assertEqual(self.o["_failed"], {"AMD", "Intel", "NVIDIA"})

    def test_save(self):
        with patch.object(app, "CONFIG", self.root / "settings.json"):
            app.save(dict(app.DEFAULT, project="Game", custom={"Mine": {"high": "3"}}))
            d, c = app.settings()
            self.assertEqual((d["project"], c["Mine"]["high"]), ("Game", "3"))

    def test_copy(self):
        self.video(3)
        self.o.update(encoder="Copy if safe", strict=False)
        self.assertEqual(self.write(*self.scan()), 1)
        self.assertIn(
            "Stream copy", (self.root / "sources.csv").read_text(encoding="utf-8-sig")
        )

    def test_sensitivity(self):
        E.run(
            "-f",
            "lavfi",
            "-i",
            "color=0x606060:d=2:r=24:s=160x90[a];color=0x808080:d=2:r=24:s=160x90[b];[a][b]concat=n=2:v=1:a=0",
            "-c:v",
            "libx264",
            self.src,
        )
        self.o.update(sensitivity="Low")
        self.assertEqual(len(self.scan()[0]), 1)
        self.o.update(sensitivity="High")
        self.assertEqual(len(self.scan()[0]), 2)
