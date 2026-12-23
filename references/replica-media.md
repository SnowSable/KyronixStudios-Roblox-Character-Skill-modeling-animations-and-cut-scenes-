# Replication media checks

Use this companion to compare a source shot, a clean performance and optional effects. The analysis stays local. Keep both originals. Install FFmpeg and FFprobe on PATH for video. Static PNG, JPEG, BMP, TIFF and WebP stills use Pillow directly.

## Find the lead-in

```text
python studio/replica_media.py times source.mp4
python studio/replica_media.py sync source.mp4 clean.mp4 --max-seconds 3
```

The time list starts at zero and keeps each source frame's presentation time. Repeated drawings retain distinct indices. For two panels in a 1920 × 1080 recording pass the same movie twice with `--source-crop 0 0 960 1080 --candidate-crop 960 0 1920 1080`. Pixel crops use left, top, right, bottom after display rotation, excluding the outer right and bottom edges. Crop bars, captions and other panels consistently before placing marks.

`offsetSeconds` is the amount to **add to source time** to find the candidate frame. A 0.2 second lead-in on the candidate gives +0.2. The estimate compares contrast-adjusted thumbnails on the native time grids. It uses up to 480 probes with at least 60% of the shorter duration in common. The result is a proposal even when `ambiguous` is false. Inspect the alternate offset, event order and two distinct beats. Repetitions, camera changes, large stylistic differences and flashes can mislead it. For long takes sample matching shots first. Confirm the lead-in before using it as an offset in the motion plan. Preserve subsequent timing drift for review. For unrelated visual styles, align on reviewed beats directly.

## Compare named frames

```text
python studio/replica_media.py pairs evidence.json new-review
```

This small **media plan** uses frame indices. The motion comparison plan in `replicate.py` uses seconds. Paths resolve relative to the media plan. Choose a new output folder. Use a few representative moments per shot.

```json
{
  "source": "source.mp4",
  "candidate": "clean.mp4",
  "effects": "finished.mp4",
  "pairs": [
    {
      "label": "First contact",
      "source": 48,
      "candidate": 60,
      "effects": 60,
      "sourceMarks": {"lead.hand": [0.52, 0.48]},
      "candidateMarks": {"lead.hand": [0.54, 0.49]},
      "regions": [
        {"name": "face", "mode": "protect", "box": [0.56, 0.2, 0.64, 0.34], "threshold": 36, "fraction": 0.15},
        {"name": "spark", "mode": "emit", "box": [0.5, 0.44, 0.56, 0.55], "threshold": 30, "fraction": 0.08}
      ]
    }
  ]
}
```

Use zero-based frame IDs, including 0 for a still. Optional top-level `sourceCrop`, `candidateCrop` and `effectsCrop` are pixel crops. Marks and region boxes use fractions of the cropped image measured from top left. Omit an occluded mark or give it a null value. Repeat the row with updated regions immediately before and after the peak. When only comparing the clean performance, omit `effects` and `regions` throughout.

- **Pairs.png** shows the source in cyan, candidate in gold and shared landmark offsets on the candidate. Unmarked pairs show absolute color differences. Different aspect ratios need framing review.
- **Effects.png** compares the clean and finished candidate. Use identical time, lens, grade, sampling and background. The two frames must agree within 1 ms on their respective clocks. Prefer identical dimensions. A resampled effects frame is flagged in the report.
- **Media.json** preserves the source and candidate timestamps and the raw difference. A pixel changes when any RGB channel differs by at least `threshold` on the 0–255 scale. A protected region is flagged above its allowed fraction. An emission region is flagged below the required fraction. Pick thresholds from a quiet control patch. Each box needs at least 16 pixels. Inspect flagged frames by eye.

A color change can indicate a lighting shift, compression or a deliberate impact frame. Inspect the actual face, hand and boot in the clean pass. Use paired motion and contact measurements for performance decisions.
