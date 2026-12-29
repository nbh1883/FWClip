# FWClip

**New to FWClip? [Follow the editor walkthrough](WALKTHROUGH.md)** for setup, anime and game review settings, category folders and Premiere export.

A local Windows shot cutter for Final Weapon editors. Turn batches of trailers into numbered H.264 MP4s, JPEG contact sheets and a source timing CSV. No uploads or account needed to edit.

## Get the Windows app

Open [Windows builds](https://github.com/nbh1883/FWClip/actions/workflows/windows.yml) while signed in to GitHub. Choose a successful run and download **FWClip-Windows-x64** under Artifacts. Extract the ZIP and run **FWClip.exe**. The executable is unsigned. Only use a build you trust.

If there is no successful run, a maintainer can install 64-bit Python 3.12 with the Windows launcher and Tk, extract the source ZIP, and double-click **Build-Windows.cmd**. Building requires internet. The script opens the dist folder after testing the EXE. Editors only need the resulting executable.

## Cut a batch

1. Drop local videos into the list or click **Add trailers**.
2. Pick a preset or change the minimum and maximum seconds directly. Anime Review defaults to 1–4 seconds. Select Scene Detection Only for whole detected shots.
3. Audio is off by default. Enable near-duplicate filtering only if you can review the results. Similar compositions may be skipped.
4. Click **Generate clips** and select a destination. Each job gets a fresh folder. Keep the app open until it finishes.
5. Use **Open output folder**. Check the preview sheets and import the MP4 files into your editor. The CSV records approximate times and skipped segments. Originals stay untouched.

## Limits

Designed for short constant-frame-rate SDR trailers. The detector compares adjacent downscaled frames. Flashes can create false cuts and fades may be missed. Long shots are divided evenly, then short segments and nearly black shots are skipped. Variable-frame-rate inputs can drift. Review every export. Review static flags and duplicate suggestions before delivery.

Use footage you have rights to use. Clip durations are editing preferences and do not guarantee copyright clearance. Before redistributing binaries, review the bundled FFmpeg build and other dependency licenses and source distribution requirements.

## Development

Use Python 3.12. Run `python -m pip install -r requirements.txt`, then `python -m unittest -v` and `python app.py`. The smoke test synthesizes footage locally and checks clip length, black removal, duplicate filtering, audio options and preview output.

## Game Review

Choose **Game Review** for 15–30 second clips. Continuous footage is enabled automatically. Cuts, flashes and loading screens stay inside the clip. Each source is split independently into the fewest evenly sized pieces that fit the maximum. For example, 65 seconds gives three clips of about 21.7 seconds. A source shorter than 15 seconds stays intact. Leave duplicate filtering off to keep all footage.

Continuous mode also works with custom durations. The maximum controls splitting and the minimum is a target only outside Anime Review. In scene mode the minimum is a hard filter. Selecting a new preset resets the continuous checkbox. Long captures still need a full scan but continuous mode keeps only two preview samples per second at typical frame rates.

## Editor beta

Drop a folder to include its subfolders. Use **Review clips** to inspect the contact grid before encoding. Click a thumbnail to open a silent preview of up to eight seconds in your default player. Uncheck unwanted shots or change a category to enable category folders. **Generate clips** skips review. Each run uses an independent folder. Project, source and batch index make up each filename. The CSV maps output to source times and lists filtered shots and errors.

Game Review enables **By category**. The first recognized keyword from a chapter or marker label, then the filename, suggests Character, Story, Gameplay, Combat, Exploration or Menus. Ambiguous recordings need manual review. Unrecognized names go to Unsorted. This is not visual AI. Enable **By source video** to nest source folders. Static? flags possible stills and title cards. Similar marks a suspected duplicate when duplicate filtering is on. Both use sampled frames and can be wrong.

**Anime Review** starts at 1–4 seconds. Edit both limits as needed. This preset checks encoded duration and rejects out-of-range clips even when continuous mode is selected. Choosing the preset again restores its defaults. Trim removes frames at both edges of each detected shot before splitting. Adaptive sensitivity uses recent motion to adjust cut thresholds. High detects more cuts. Preferences and named presets live under %APPDATA%/FWClip/settings.json on Windows.

**Highlights** takes priority over normal cutting. Use embedded chapter starts or a companion file named capture.markers.csv next to capture.mp4. CSV takes priority and uses seconds from the start. Each window is centered around a marker and shifted inside the source at either edge. Maximum duration controls window size. Use zero trim.

```csv
seconds,label
42.5,Combat
120,Story
```

CPU is the default. Auto tries NVIDIA, AMD and Intel H.264 encoders before CPU. Hardware availability depends on drivers and the bundled encoder build. Check sources.csv for the actual encoder. Copy if safe copies video only for whole H.264 sources outside Anime Review. Other cuts use CPU encoding to avoid keyframe drift. Audio, if requested, uses AAC. Progress weights analysis and export separately. Export ETA and the source-bitrate storage estimate are approximate. Cancel leaves finished clips in place. A damaged input may be partially decodable. Verify outputs before editing.

Run `python check_ui.py` with a display for a synthetic six-source review and export test. The Windows workflow also checks the packaged executable.
