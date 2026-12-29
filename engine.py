"""Offline shot detection and export for constant-frame-rate footage."""
import csv
import math
import subprocess
from pathlib import Path
import imageio_ffmpeg as ff
import numpy as np
from PIL import Image, ImageDraw


def run(*args):
    p = subprocess.run([ff.get_ffmpeg_exe(), '-nostdin', '-loglevel', 'error',
                        *map(str, args)], capture_output=True,
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if p.returncode:
        raise RuntimeError(p.stderr.decode(errors='replace')[-500:] or 'Encoder failed')


def detect(path):
    frames = ff.read_frames(str(path), pix_fmt='rgb24', output_params=['-vf', 'scale=64:36'])
    meta = next(frames)
    fps = meta['fps']
    data, cuts, prev = [], [0], None
    for i, raw in enumerate(frames):
        frame = np.frombuffer(raw, np.uint8).reshape(36, 64, 3)
        dark = frame.mean() < 9 and frame.std() < 8
        if prev is not None and (dark != black or
                                 np.abs(frame.astype('i2') - prev).mean() > 35):
            cuts.append(i)
        prev, black = frame, dark
        data.append(frame)
    if not data or fps <= 0:
        raise ValueError('No readable video')
    return fps, data, cuts + [len(data)]


def process(paths, folder, low, high, audio, dedup, report):
    seen, count = [], 0
    with (folder / 'sources.csv').open('w', newline='', encoding='utf-8-sig') as log:
        writer = csv.writer(log)
        writer.writerow(['source', 'start_seconds', 'end_seconds', 'result'])
        for index, src in enumerate(paths, 1):
            report(f'Analyzing {index}/{len(paths)}   {src.name}')
            fps, data, cuts = detect(src)
            minimum = max(1, math.ceil(low * fps))
            maximum = max(1, math.floor(high * fps)) if high else len(data)
            for a, b in zip(cuts, cuts[1:]):
                parts = math.ceil((b-a)/maximum)
                for j in range(parts):
                    start = a + (b-a)*j//parts
                    end = a + (b-a)*(j+1)//parts
                    sample = np.stack([data[start+(end-start)*k//4] for k in (1,2,3)])
                    reason = None
                    if sample.mean() < 9 and sample.std() < 8:
                        reason = 'black'
                    elif end-start < minimum:
                        reason = 'short'
                    elif dedup and any(np.abs(sample.astype('i2')-s).mean() < 1.5 for s in seen):
                        reason = 'similar'
                    if not reason:
                        count += 1
                        name = f'FW_{count:04}.mp4'
                        report(f'Source {index}/{len(paths)}   {start/len(data):.0%}   {name}')
                        temp = folder / 'encoding.mp4'
                        run('-ss', start/fps, '-i', src, '-t', (end-start)/fps,
                            '-map', '0:v:0', *(['-map','0:a:0?','-c:a','aac'] if audio else ['-an']),
                            '-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-pix_fmt','yuv420p',
                            '-c:v','libx264','-preset','veryfast','-crf','17','-movflags','+faststart',temp)
                        temp.rename(folder / name)
                        seen.append(sample)
                        page, slot = divmod(count-1, 24)
                        if not slot:
                            sheet = Image.new('RGB', (800, 840), '#15171d')
                        x, y = slot%4*200, slot//4*140
                        sheet.paste(Image.fromarray(sample[1]).resize((192,108)), (x,y))
                        ImageDraw.Draw(sheet).text((x+4,y+111), name, fill='white')
                        if slot == 23:
                            sheet.save(folder / f'preview-{page+1}.jpg', quality=92)
                    writer.writerow(['./'+src.name, round(start/fps,5), round(end/fps,5), reason or name])
            del data
        if count and slot != 23:
            sheet.save(folder / f'preview-{page+1}.jpg', quality=92)
    return count
