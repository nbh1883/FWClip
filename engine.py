"""Offline shot detection and export for constant-frame-rate footage."""

import csv
import re
import time
import threading

from collections import deque
from dataclasses import dataclass
from statistics import median
import math
import subprocess
from pathlib import Path
import imageio_ffmpeg as ff
import numpy as np
from PIL import Image, ImageDraw


class Cancelled(Exception):
    pass


def check(stop):
    if stop and stop.is_set():
        raise Cancelled()


def run(*args, stop=None):
    check(stop)
    with subprocess.Popen(
        [ff.get_ffmpeg_exe(), "-nostdin", "-loglevel", "error", *map(str, args)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    ) as p:
        while True:
            try:
                out, err = p.communicate(timeout=0.2)
                break
            except subprocess.TimeoutExpired:
                if stop and stop.is_set():
                    p.kill()
                    p.communicate()
                    raise Cancelled()
        if p.returncode:
            raise RuntimeError(err.decode(errors="replace")[-500:] or "Encoder failed")
        return out


class SparseFrames:
    """Keep a preview every half-second for long gameplay recordings."""

    def __init__(self, fps):
        self.step = max(1, round(fps / 2))
        self.samples = []
        self.size = 0

    def append(self, frame):
        if self.size % self.step == 0:
            self.samples.append(frame)
        self.size += 1

    def __len__(self):
        return self.size

    def __getitem__(self, i):
        return self.samples[i // self.step]


def detect(
    path, continuous=False, sensitivity="Adaptive", stop=None, progress=lambda x: None
):
    frames = ff.read_frames(
        str(path), pix_fmt="rgb24", output_params=["-vf", "scale=64:36"]
    )
    meta = next(frames)
    fps = meta["fps"]
    data, cuts, prev = [], [0], None
    if continuous:
        data = SparseFrames(fps)
    history = deque(maxlen=12)
    total = (
        max(1, round(meta.get("duration", 0) * fps))
        if math.isfinite(meta.get("duration", 0))
        else 1
    )
    for i, raw in enumerate(frames):
        if stop and stop.is_set():
            frames.close()
            raise Cancelled()
        if i % 60 == 0:
            progress(min(0.99, i / total))
        frame = np.frombuffer(raw, np.uint8).reshape(36, 64, 3)
        if continuous:
            data.append(frame)
            continue
        dark = frame.mean() < 9 and frame.std() < 8
        if prev is not None:
            score = np.abs(frame.astype("i2") - prev).mean()
            threshold = {"Low": 52, "Standard": 35, "High": 20}.get(
                sensitivity, max(28, min(75, median(history) * 2.4)) if history else 35
            )
            if dark != black or score > threshold:
                cuts.append(i)
            history.append(score)
        prev, black = frame, dark
        data.append(frame)
    if not data or fps <= 0:
        raise ValueError("No readable video")
    return fps, data, cuts + [len(data)]


CATEGORIES = (
    "Unsorted",
    "Character",
    "Story",
    "Gameplay",
    "Combat",
    "Exploration",
    "Menus",
    "Other",
)


def category(label):
    for name, pattern in zip(
        CATEGORIES[1:],
        [
            "characters?|portraits?|party",
            "story|cutscenes?|dialogue|cinematics?",
            "gameplay",
            "combat|boss|battles?",
            "exploration|traversal",
            "menus?|inventory|ui",
            "other",
        ],
    ):
        if re.search(r"\b(" + pattern + r")\b", label.lower().replace("_", " ")):
            return name
    return "Unsorted"


def safe(label):
    value = re.sub(r"[^\w-]+", "_", label).strip("_")[:45] or "FW"
    if re.fullmatch("CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9]", value, re.I):
        value = "_" + value
    return value


@dataclass
class Clip:
    src: Path
    start: int
    end: int
    fps: float
    sample: np.ndarray
    group: str
    note: str = ""
    keep: bool = True
    source_duration: float = 0

    @property
    def duration(self):
        return (self.end - self.start) / self.fps


def markers(src, stop):
    side = src.with_suffix(".markers.csv")
    if side.exists():
        with side.open(encoding="utf-8-sig", newline="") as f:
            return [
                (float(row["seconds"]), row.get("label") or "")
                for row in csv.DictReader(f)
            ]
    raw = run("-i", src, "-f", "ffmetadata", "-", stop=stop).decode(errors="replace")
    result = []
    for section in raw.split("[CHAPTER]")[1:]:
        fields = dict(
            line.split("=", 1) for line in section.splitlines() if "=" in line
        )
        a, b = map(int, fields["TIMEBASE"].split("/"))
        result.append((int(fields["START"]) * a / b, fields.get("title", "")))
    return result


def analyze(paths, o, report, stop):
    clips, log, seen = [], [], []
    for idx, src in enumerate(paths):
        check(stop)
        try:
            timed = o.get("continuous") or o.get("markers")
            fps, data, cuts = detect(
                src,
                timed,
                o.get("sensitivity", "Adaptive"),
                stop,
                lambda x: report((idx + x) / len(paths), "Scanning " + src.name),
            )
            minimum = max(1, math.ceil(o["low"] * fps))
            maximum = max(1, math.floor(o["high"] * fps)) if o["high"] else len(data)
            trim = int(o.get("trim", 0))
            spans = []
            if o.get("markers"):
                width = min(len(data), maximum)
                for sec, label in markers(src, stop):
                    if 0 <= sec < len(data) / fps:
                        a = max(
                            0, min(len(data) - width, round(sec * fps) - width // 2)
                        )
                        spans.append((a, a + width, label))
                if not spans:
                    raise ValueError("No valid markers or chapters")
            else:
                for a, b in zip(cuts, cuts[1:]):
                    a, b = a + trim, b - trim
                    if b <= a:
                        log.append([str(src), "", "", "trimmed away"])
                        continue
                    n = math.ceil((b - a) / maximum)
                    spans.extend(
                        (a + (b - a) * i // n, a + (b - a) * (i + 1) // n, "")
                        for i in range(n)
                    )
            for start, end, label in spans:
                check(stop)
                sample = np.stack(
                    [data[start + (end - start) * k // 4] for k in (1, 2, 3)]
                )
                if end - start < minimum and (not timed or o.get("strict")):
                    log.append([str(src), start / fps, end / fps, "short"])
                    continue
                if not timed and sample.mean() < 9 and sample.std() < 8:
                    log.append([str(src), start / fps, end / fps, "black"])
                    continue
                duplicate = False
                if o.get("dedup"):
                    signed = sample.astype("i2")
                    duplicate = any(np.abs(signed - s).mean() < 1.5 for s in seen)
                    if not duplicate:
                        seen.append(sample)
                static = (
                    np.abs(sample[0].astype("i2") - sample[2]).mean() < 2
                    and sample.std() > 15
                )
                group = category(label)
                if group == "Unsorted":
                    group = category(src.stem)
                note = "Similar" if duplicate else ("Static?" if static else label)
                clips.append(
                    Clip(
                        src,
                        start,
                        end,
                        fps,
                        sample,
                        group,
                        note,
                        not duplicate,
                        len(data) / fps,
                    )
                )
            del data
        except Cancelled:
            raise
        except Exception as e:
            log.append([str(src), "", "", "ERROR " + str(e)])
    return clips, log


def encode(c, temp, o, stop):
    modes = {
        "NVIDIA": "h264_nvenc",
        "AMD": "h264_amf",
        "Intel": "h264_qsv",
        "CPU": "libx264",
    }
    quality = {"High": 17, "Balanced": 21, "Compact": 26}[o.get("quality", "High")]
    mode = o.get("encoder", "CPU")
    if mode == "Copy if safe":
        # Only copy complete H.264 streams. Partial GOP copies risk extra frames.
        if c.start == 0 and c.duration == c.source_duration and not o.get("strict"):
            reader = ff.read_frames(str(c.src))
            try:
                if next(reader)["codec"] == "h264":
                    run(
                        "-y",
                        "-i",
                        c.src,
                        "-map",
                        "0:v:0",
                        *(
                            ["-map", "0:a:0?", "-c:a", "aac"]
                            if o.get("audio")
                            else ["-an"]
                        ),
                        "-c:v",
                        "copy",
                        "-movflags",
                        "+faststart",
                        temp,
                        stop=stop,
                    )
                    return "Stream copy"
            except RuntimeError:
                pass
            finally:
                reader.close()
        mode = "CPU"
    attempts = ["NVIDIA", "AMD", "Intel", "CPU"] if mode == "Auto" else [mode]
    if "CPU" not in attempts:
        attempts.append("CPU")
    for m in attempts:
        check(stop)
        if m in o.setdefault("_failed", set()):
            continue
        params = {
            "CPU": ["-preset", "veryfast", "-crf", quality],
            "NVIDIA": ["-cq", quality, "-b:v", "0"],
            "Intel": ["-global_quality", quality],
            "AMD": ["-rc", "cqp", "-qp_i", quality, "-qp_p", quality],
        }[m]
        try:
            run(
                "-y",
                "-ss",
                c.start / c.fps,
                "-i",
                c.src,
                "-t",
                c.duration,
                "-map",
                "0:v:0",
                *(["-map", "0:a:0?", "-c:a", "aac"] if o.get("audio") else ["-an"]),
                "-map_chapters",
                "-1",
                "-vf",
                "pad=ceil(iw/2)*2:ceil(ih/2)*2",
                "-pix_fmt",
                "yuv420p",
                "-c:v",
                modes[m],
                *params,
                "-movflags",
                "+faststart",
                temp,
                stop=stop,
            )
            if not temp.stat().st_size:
                raise RuntimeError("Empty video")
            if o.get("strict"):
                frames = ff.read_frames(str(temp))
                try:
                    seconds = next(frames)["duration"]
                    if not o["low"] <= seconds <= o["high"]:
                        raise RuntimeError("Outside duration limits")
                finally:
                    frames.close()
            return m
        except RuntimeError:
            if m == "CPU":
                raise
            o["_failed"].add(m)


def export(clips, log, folder, o, report, stop):
    chosen = [c for c in clips if c.keep]
    count = 0
    project = safe(o.get("project", "FW"))
    temp = folder / "encoding.mp4"
    with (folder / "sources.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["source", "start_seconds", "end_seconds", "result", "encoder"])
        w.writerows(log)
        for c in clips:
            if not c.keep:
                w.writerow(
                    [str(c.src), c.start / c.fps, c.end / c.fps, "skipped " + c.note]
                )
        try:
            for i, c in enumerate(chosen):
                check(stop)
                dest = folder
                if o.get("groups"):
                    dest /= c.group
                if o.get("sources"):
                    dest /= safe(c.src.stem)
                name = f"{project}_{safe(c.src.stem)}_{i+1:04}.mp4"
                report(i / len(chosen), f"Exporting {i+1} / {len(chosen)}")
                row = [str(c.src), round(c.start / c.fps, 6), round(c.end / c.fps, 6)]
                try:
                    dest.mkdir(parents=True, exist_ok=True)
                    mode = encode(c, temp, o, stop)
                    check(stop)
                    temp.rename(dest / name)
                except Cancelled:
                    raise
                except Exception as e:
                    log.append(row + ["ERROR " + str(e)])
                    w.writerow(log[-1])
                    continue
                w.writerow(row + [str((dest / name).relative_to(folder)), mode])
                f.flush()
                page, slot = divmod(count, 24)
                if not slot:
                    sheet = Image.new("RGB", (960, 870), "#15171d")
                x, y = slot % 4 * 240, slot // 4 * 145
                sheet.paste(Image.fromarray(c.sample[1]).resize((224, 126)), (x, y))
                ImageDraw.Draw(sheet).text(
                    (x + 2, y + 126),
                    f"{i+1:04}   {c.group}   {c.duration:.1f}s",
                    fill="white",
                )
                count += 1
                if slot == 23:
                    sheet.save(folder / f"preview-{page+1}.jpg", quality=92)
        finally:
            temp.unlink(missing_ok=True)
            if count % 24:
                sheet.save(folder / f"preview-{page+1}.jpg", quality=92)
    return count


def process(paths, folder, low, high, audio, dedup, report, continuous=False):
    o = dict(low=low, high=high, audio=audio, dedup=dedup, continuous=continuous)
    stop = threading.Event()
    cb = lambda x, msg: report(msg)
    return export(*analyze(paths, o, cb, stop), folder, o, cb, stop)
