# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Mixed In AI is an Electron desktop app for DJs: a React renderer plus a Python analysis backend that detects BPM, key, energy and cue points, manages a track library, and plans harmonically compatible sets.

## Commands

```bash
npm install                        # also runs electron-builder install-app-deps
pip install -r requirements.txt    # a venv/ at the repo root is used locally
npm start                          # production webpack build, then electron
npm run dev                        # npm start + webpack --watch concurrently (reload the window manually)
npm run build                      # webpack → dist/
npm run dist:mac | dist:win | dist:linux   # electron-builder → release/
```

### Testing

No test runner (pytest is not installed in `venv/`) and no linter or formatter. Tests are standalone scripts:

```bash
venv/bin/python test_harmonic_mixing.py
venv/bin/python test_batch_isolation.py
venv/bin/python test_analyzer_stage.py
venv/bin/python src/backend/tools/test_mix_scorecard.py
venv/bin/python src/backend/test_analyzer.py    # generates a sine wave and analyzes it
venv/bin/python test_stems_cli.py
venv/bin/python test_exports_cli.py             # hardcodes an old repo path (~/Downloads/MixedInKey); fix before trusting

# single test function
venv/bin/python -c "import test_harmonic_mixing as t; t.test_energy_analysis()"
```

### Environment variables

- `MIXEDIN_PYTHON`: override the interpreter main.js discovers
- `ANALYSIS_TIMEOUT_MS` (180000), `QUICK_ANALYSIS_TIMEOUT_MS` (30000), `BATCH_ANALYSIS_TIMEOUT_MS` (600000)

## Architecture

```
React (src/renderer/) ⇄ window.electronAPI (src/preload.js) ⇄ src/main.js ⇄ python subprocess (src/backend/)
```

- Python contract: **stdout is only the final JSON**; logs and batch progress (`{type:'progress', current, total, file}`) go to stderr. A stray `print` breaks parsing.
- main.js sets thread-limit env vars (`OMP_NUM_THREADS=1` etc.) on analysis subprocesses to avoid native threading conflicts.
- CLIs spawned by main.js: `analyzer.py <path> [--quick]`, `batch_analyzer.py <paths...>`, `export_manager.py <serato|traktor>`, `stems/separator.py` (Demucs). Rekordbox XML is the exception: built in JS inside main.js.
- Packaging: `src/backend` is copied to `resources/backend` (`extraResources`). The analyzer scripts have fallback path resolution for this; the export and stems handlers build `../src/backend/...` paths, so check them in a packaged build.

### Analysis flow

`AudioAnalyzer.analyze_audio()` (`analyzer.py`, ~3600 lines) loads audio, precomputes shared features (HPSS, STFT), runs `CuePipeline`, merges pipeline cues with its own, adds energy/structure/mix scorecard, and returns the JSON.

- **It writes tags (key, BPM, energy, cues) into the user's audio file** via `tools/id3_tagger.py`. Run it on copies when experimenting.
- `CuePipeline` (`pipeline/pipeline.py`) runs its stages **in parallel** on a thread pool (autocue, aubio, pyaudio, analyzer, chorus_hook, bridge_energy_gap, structure), then merges, filters, beat/bar-snaps and de-duplicates (BPM-adaptive spacing, 3–10s), and finally runs `HotCueStage` (up to 8 hot cues, 6s spacing).
- `AnalyzerStage` calls back into `analyze_audio()` on its own `AudioAnalyzer` with `run_pipeline = False` to stop recursion, so each track gets a second analysis pass. `analyzer.py` and `pipeline/` import each other: keep the stage's `from analyzer import ...` inside `__init__`.
- `analyze_audio()` stores per-track state on the instance (`self._features`); batch creates one `AudioAnalyzer` per file.
- `cue_points` is the field the UI and exporters read (`cues` is an alias); `hotcues` is separate.

### Caching

`CacheManager` (SQLite, `~/.mixed_in_ai_cache.db`, mtime-invalidated, waveform as a BLOB) is used **only by batch analysis** (`analyze_batch_parallel`). Single-file analysis always recomputes. There is no algorithm version in the key, so after changing analysis logic delete the DB or batch runs return stale results. Entries without `rgb_waveform_data` are treated as misses.

### Frontend

- `App.jsx` (~60KB) holds nearly all state and switches `currentView` (`analyze`, `set-planner`, `library`, `dj-mix`, `settings`).
- The library lives in localStorage (`analyzedTracks`, 2s debounced save plus save on unload). Hot cues and loops are stored separately by `cuePersistence.js`.
- Set planning weights are in `setPlanner.js` (key .55, energy target .2, energy delta .15, BPM .1).
- Playback and effects go through `audioEngine.js` (Web Audio).
- Several components in `src/renderer/` are not imported anywhere (e.g. `StemsPanel`, `EffectRack`, `MixerControls`, `StackedWaveformView`). Check a component is mounted before editing it.

## Adding features

- **Export format:** `tools/export_<format>.py` → register in `export_manager.py` → `ipcMain.handle` in `main.js` → expose in `preload.js` → UI trigger.
- **Pipeline stage:** plain class (no base class) with `run(file_path, y=None, sr=None, features=None)` returning a dict such as `{"cues": [...]}`. Stages run concurrently and cannot see each other's output. Wire it into `CuePipeline.__init__`, `run()` (submit and collect) and the merge; new cue types also need `PRIORITY_ORDER`.

## Conventions

- Functional React components, one CSS file per component, theme variables in `theme.css`.
- Python uses type hints and docstrings. Log prefixes: `[MAIN]`, `[PYTHON]`, `[PRELOAD]`.
