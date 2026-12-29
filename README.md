# FWClip

A local Windows shot cutter for Final Weapon editors. Turn batches of trailers into numbered H.264 MP4s, JPEG contact sheets and a source timing CSV. No uploads or account needed to edit.

## Get the Windows app

Open [Windows builds](https://github.com/nbh1883/FWClip/actions/workflows/windows.yml) while signed in to GitHub. Choose a successful run and download **FWClip-Windows-x64** under Artifacts. Extract the ZIP and run **FWClip.exe**. The executable is unsigned. Only use a build you trust.

If there is no successful run, a maintainer can install 64-bit Python 3.12 with the Windows launcher and Tk, extract the source ZIP, and double-click **Build-Windows.cmd**. Building requires internet. The script opens the dist folder after testing the EXE. Editors only need the resulting executable.

## Cut a batch

1. Drop local videos into the list or click **Add trailers**.
2. Pick a preset or change the minimum and maximum seconds directly. Anime Review defaults to 1–4 seconds. Use 0 and 0 for whole detected shots.
3. Audio is off by default. Enable near-duplicate filtering only if you can review the results. Similar compositions may be skipped.
4. Click **Generate clips** and select a destination. Each job gets a fresh folder. Keep the app open until it finishes.
5. Use **Open output folder**. Check the preview sheets and import the MP4 files into your editor. The CSV records approximate times and skipped segments. Originals stay untouched.

## Limits

Designed for short constant-frame-rate SDR trailers. The detector compares adjacent downscaled frames. Flashes can create false cuts and fades may be missed. Long shots are divided evenly, then short segments and nearly black shots are skipped. Variable-frame-rate inputs can drift. Review every export. CPU encoding only. No automatic title card recognition, saved preferences or ETA yet.

Use footage you have rights to use. Clip durations are editing preferences and do not guarantee copyright clearance. Before redistributing binaries, review the bundled FFmpeg build and other dependency licenses and source distribution requirements.

## Development

Use Python 3.12. Run `python -m pip install -r requirements.txt`, then `python -m unittest -v` and `python app.py`. The smoke test synthesizes footage locally and checks clip length, black removal, duplicate filtering, audio options and preview output.

## Game Review

Choose **Game Review** for 15–30 second clips. Continuous footage is enabled automatically. Cuts, flashes and loading screens stay inside the clip. Each source is split independently into the fewest evenly sized pieces that fit the maximum. For example, 65 seconds gives three clips of about 21.7 seconds. A source shorter than 15 seconds stays intact. Leave duplicate filtering off to keep all footage.

Continuous mode also works with custom durations. The maximum controls splitting and the minimum is a target only. In scene mode the minimum is a hard filter. Selecting a new preset resets the continuous checkbox. Long captures still need a full scan but continuous mode keeps only two preview samples per second at typical frame rates.
