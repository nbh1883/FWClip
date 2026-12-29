from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from engine import run, process, detect


def smoke():
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        src = root / 'test footage.mp4'
        run('-f','lavfi','-i','color=red:d=2:r=24:s=160x90[a];color=black:d=1:r=24:s=160x90[b];color=blue:d=6:r=24:s=160x90[c];[a][b][c]concat=n=3:v=1:a=0',
            '-f','lavfi','-i','anullsrc','-shortest','-c:v','libx264','-c:a','aac',src)
        for dedup, expected in [(False,3),(True,2)]:
            folder = root / str(dedup)
            folder.mkdir()
            total = process([src], folder, 1, 4, dedup, dedup, lambda _: None)
            assert total == expected, total
            assert (folder / 'preview-1.jpg').exists()
            assert 'black' in (folder / 'sources.csv').read_text(encoding='utf-8-sig')
            for file in folder.glob('*.mp4'):
                fps, data, _ = detect(file)
                assert 1 <= len(data)/fps <= 4
                from imageio_ffmpeg import read_frames
                frames = read_frames(str(file))
                assert bool(next(frames).get('audio_codec')) == dedup
                frames.close()


class TestClips(unittest.TestCase):
    def test_pipeline(self):
        smoke()
