# FWClip walkthrough for Final Weapon editors

FWClip turns local videos into individual MP4s for editing. Your originals stay untouched. For your first batch, try one trailer or a minute of gameplay so you can check the results before processing everything.

[Anime reviews](#anime-reviews) · [Game reviews](#game-reviews) · [Review and export](#review-and-export) · [Troubleshooting](#troubleshooting)

## Get the app

1. Sign in to GitHub and open [Windows builds](https://github.com/nbh1883/FWClip/actions/workflows/windows.yml).
2. Open the latest successful run on **main** with a green check. Scroll to **Artifacts** and download **FWClip-Windows-x64**.
3. Right-click the ZIP in Windows Explorer, choose **Extract All**, then open **FWClip.exe**. The build is unsigned. Only run a copy from a source you trust.

The Windows x64 build includes Python and FFmpeg. Once downloaded, it works offline. To update, close FWClip and extract the new build into a fresh folder.

## Start a batch

1. Drop files or a folder into **Source queue**. Folders include subfolders, so keep previous exports outside the input folder.
2. Select unwanted files and click **Remove**, or use **Clear** to empty the queue.
3. Enter a **Project name** such as `BlueBox_S2`. With a source named `Trailer 01.mp4`, the first output will be `BlueBox_S2_Trailer_01_0001.mp4`.
4. Select the preset for your edit. FWClip remembers settings between sessions. Check audio, duplicates and **By source video** each time you switch projects.

## Anime reviews

For one folder of short, silent clips, select **Anime Review** and check these settings.

| Control | Setting |
|---|---|
| Min / Max | 1 / 4 seconds |
| Cut sensitivity | Adaptive |
| Trim / edge | 0 frames |
| Continuous footage | Off |
| Highlights | Off |
| Keep original audio | Off |
| By category / By source video | Both off |

A six-second shot becomes two three-second clips. A half-second shot is skipped. Edit **Min** and **Max** to change the range. Keep **Anime Review** selected for its extra duration check after encoding. Selecting it again restores 1–4 seconds.

For trailers with repeated footage, enable **Skip near-duplicates** and use **Review clips** to check what was excluded. Leave category dropdowns alone for a flat export. Changing one enables category folders for the batch.

Use footage you have the right to use. Clip length alone does not guarantee copyright clearance.

## Game reviews

Choose **Game Review** for 15–30 second clips. **Continuous footage** keeps camera cuts, menus and loading screens inside each clip. A 65-second recording produces three clips of about 21.7 seconds. A seven-second recording stays intact. Leave duplicate filtering off to preserve every segment.

**By category** turns on automatically. FWClip suggests a folder from a marker label or filename. It does not analyze the action on screen. For a mixed recording named `Capture_01.mp4`, click **Review clips** and assign categories manually.

| Example source | Suggested folder |
|---|---|
| Character overview.mp4 | Character |
| Opening cinematic.mp4 | Story |
| Gameplay capture.mp4 | Gameplay |
| Boss battle.mp4 | Combat |
| Exploration.mp4 | Exploration |
| Inventory.mp4 | Menus |
| Capture_01.mp4 | Unsorted |

Use **Other** for anything else. Only folders with exported clips are created. Turn on **By source video** to nest each recording under its category. Turn both folder options off for a single folder of MP4s.

### Pull highlights from a long recording

Enable **Highlights from chapters or marker CSV**. Set **Max** to the desired window length and **Trim / edge** to 0. FWClip uses embedded chapter starts or a companion CSV. The CSV takes priority.

For `Capture_01.mp4`, save this as `Capture_01.markers.csv` in the same folder.

```csv
seconds,label
90,Combat
245,Story
```

With a 30-second maximum, the first clip covers 1:15–1:45. Windows near the beginning or end shift to fit the recording. Turn Highlights off to return to normal splitting.

## Review and export

1. Click **Review clips** to scan first, or **Generate clips** to export with the current settings and skip the grid.
2. In the grid, click a thumbnail to play up to eight seconds of silent preview in your default player. Use **Previous** and **Next** to move through the pages.
3. Uncheck unwanted clips. **Similar** identifies a suspected duplicate. Check it to restore it. **Static?** flags a possible still or title card for inspection. **All** and **None** affect every page.
4. For game reviews, use the dropdown under each thumbnail to correct folder assignments. Click **Export selected**.
5. Choose a destination when prompted after scanning. FWClip creates a fresh folder inside it. Keep the app open until the completion message appears.
6. Click **Open output**. Review the numbered JPEG contact sheets and check `sources.csv` for original timestamps, skipped shots, errors and the encoder used. Import the MP4s or category folders into Premiere Pro.

**Cancel** stops the current job and keeps completed files. A new run starts a fresh batch.

## Other presets and controls

| Preset | Default | Use |
|---|---|---|
| YouTube Shorts | 1–3 sec | Fast cuts. Does not crop to vertical. |
| General B-Roll | 3–10 sec | Supporting footage for essays and discussions |
| Scene Detection Only | 0 / 0 | Keep whole detected shots without timed splitting |
| Custom | 1–4 sec initially | Set your own range and cutting mode |

- **Save preset** stores the current settings under a new name. The project name is separate. Named presets use the general export rules. Use Anime Review for the strict duration check.
- **Cut sensitivity** controls scene detection. Try Low for too many cuts and High for missed cuts. Continuous footage ignores this control.
- **Trim / edge** removes frames from both ends of a detected shot before splitting. Start at one frame if a neighboring scene flashes at a cut.
- **Encoder** defaults to CPU. Auto tries NVIDIA, AMD and Intel hardware before falling back to CPU. Copy if safe can reuse complete H.264 video streams outside Anime Review. Partial cuts are re-encoded.
- **Quality** defaults to High. Try Balanced or Compact for smaller files. Storage and time estimates are approximate.

## Troubleshooting

| Problem | What to check |
|---|---|
| No download appears | Sign in to GitHub and open a successful run. Older artifacts can expire. |
| No clips exported | Check `sources.csv`. Try a shorter minimum, zero trim or disabling Highlights if there are no markers. |
| Anime clips landed in game folders | Reselect Anime Review, turn both folder options off and leave category dropdowns unchanged. |
| All gameplay went to Unsorted | Use descriptive source names, marker labels or manual assignments in Review clips. |
| A shot is missing | Inspect Similar flags, check the minimum duration and review the CSV for errors. |
| Cuts drift over time | Try a constant-frame-rate source. Variable-frame-rate recordings can drift. |
| A batch reports errors | Find the affected source in the CSV and retry just that file using CPU. |

For a reproducible issue, [open a GitHub issue](https://github.com/nbh1883/FWClip/issues) with the build number, preset, source format and steps. Remove private paths and unreleased footage before sharing anything publicly.
