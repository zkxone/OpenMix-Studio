# OpenMix Studio 0.3.0 · Windows MVP

[中文](README.md)

Local audio analysis, preview and set planning. Files stay on your machine. Exports contain absolute paths. Review them before sharing.

## 0.3 Transition preview

[Windows releases](https://github.com/zkxone/OpenMix-Studio/releases/latest). Install FFmpeg on PATH and restart for transition previews. Select A in the library and single-click B in the shortlist. Previewable pairs come first, then raw compatibility within each group. Double-clicking changes the main track. Preview mix plays the overlap only. Stop ends it.

The footer gives A and B source start positions in seconds, target BPM, B speed change (negative slows down), semitones and bars. Every 16 beats, compare peak envelopes and edge distance in the latter half of A and first 35% of B. Try 16/8/4/2/1 bars in 4/4. Half/double time is allowed with ±8% speed and ±2 semitones. Missing grids, unusable sections and excessive shifts in speed disable preview. FFmpeg resampling and atempo feed an equal-power fade. No downbeat, drift or vocal clash detection. Transient artifacts are possible.

Exports add mix_out_previous_s, mix_in_s, speed_pct, shift_st and mix_bars for each adjacent pair. Original start_s and overlap_s remain independent full-track estimates.


## Use the Windows build

Extract the whole x64 archive and run OpenMix.exe beside _internal. Python is unnecessary. SoundFile handles common WAV, FLAC and MP3 files. Install FFmpeg separately on PATH and restart for fallback decoding, including many M4A, AAC and WMA files.

1. Drop files or folders, or select multiple files with Import. Folders are scanned one level deep. Duplicate paths are skipped. First analysis can take tens of seconds. Check the pending count and error log.
2. Switch to English. Select a track and wait for Play. Click the waveform or drag the slider to seek. Use the wheel or plus/minus to zoom up to 64×. Brighter grid lines mark estimated phrases.
3. Pause and press ± Cue. Press again within 80 ms to remove a cue. Next cue wraps around. Double-click one of up to eight ranked candidates to select it. Changing tracks stops playback.
4. Wait for analysis to finish, choose Auto order and export CSV or JSON. Only completed rows are included. Save before closing. Cues live in memory and exports. Timeline reload, full-set stretching and rendering are outside this version.

## Source and tests

Use Python 3.11 x64 in PowerShell from the repository root.

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    python -m openmix
    python -m openmix "D:\Music" -o timeline.csv
    python -m unittest discover -s tests -v
    .\build.ps1

CLI defaults to timeline.csv and overwrites existing exports. The build goes to dist/OpenMix. AAC testing requires FFmpeg.

## Interpretation and limits

- Mono 12 kHz spectral flux at 10 ms intervals feeds autocorrelation and local peak tracking. A fixed 40 ms correction approximates window delay. Search covers roughly 60–188 BPM. Syncopation, tempo changes and octave errors can shift the grid. Zero means undetermined. Every 32nd beat from the first estimate is a phrase hypothesis. Downbeats and actual sections are unknown.
- Global energy-weighted Librosa chroma is correlated with major/minor profiles. Correlations below 0.45 yield Unknown. Modulation, percussion, relative keys and phase cancellation can mislead it. Camelot uses sharp spellings and rewards identical codes, relative keys and same-letter neighbors including 12/1.
- Integrated LUFS uses pyloudnorm. Silence and clips below 400 ms may have missing loudness. Peak is sample dBFS, without true-peak oversampling. RMS floors at −200 dBFS. Up to 12,000 absolute peak bins limit zoom precision. Multichannel files are measured after stereo conversion.
- Scores weight tempo 40%, harmony 30%, energy 20% and remaining tail versus incoming phrase length 10%. Half/double tempo is allowed. RMS substitutes for missing LUFS. Missing phrases redistribute their weight. Unknown tempo scores zero. Greedy ordering starts at the lowest known BPM. Neither global optimality nor musical quality is guaranteed.
- start_s is global. overlap_s takes the shortest of eight beats per track and half of each duration, or zero for missing tempo. beats_s, phrases_s and cues_s are track-relative seconds, represented as JSON arrays within CSV. Cues leave timing unchanged.
- Two workers decode whole tracks. Preview holds another PCM buffer. Long recordings may exhaust memory. Synthetic tests provide regression checks only. No annotated music benchmark has been run.

MIT for project code. See THIRD_PARTY.md for dependencies.
