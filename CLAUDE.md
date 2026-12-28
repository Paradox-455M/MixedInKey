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
venv/bin/python test_single_pass.py     # real analysis of a generated tone, ~1 min
venv/bin/python test_bpm_key.py
venv/bin/python test_traktor_export.py
node test_rekordbox_xml.js
node test_main_support.js
npx electron test_library_store.js      # needs real browser storage
venv/bin/python src/backend/tools/test_mix_scorecard.py
venv/bin/python src/backend/test_analyzer.py    # generates a sine wave and analyzes it
venv/bin/python test_stems_cli.py
venv/bin/python test_exports_cli.py             # hardcodes an old repo path (~/Downloads/MixedInKey); fix before trusting

# single test function
venv/bin/python -c "import test_harmonic_mixing as t; t.test_energy_analysis()"
```

### Accuracy benchmark

```bash
venv/bin/python benchmark.py <audio_folder> <truth.csv> [--quick]   # truth.csv: file,bpm,key (Camelot)
```

Run it before and after any change to analysis. It works on temporary copies with a temporary HOME.

### Environment variables

- `MIXEDIN_PYTHON`: override the interpreter main.js discovers (order: this, `venv/`, system; `findPython()` in `mainSupport.js`)
- `ANALYSIS_TIMEOUT_MS` (180000), `QUICK_ANALYSIS_TIMEOUT_MS` (30000), `BATCH_ANALYSIS_TIMEOUT_MS` (600000; time without a progress message, not total)

## Architecture

```
React (src/renderer/) ⇄ window.electronAPI (src/preload.js) ⇄ src/main.js ⇄ python subprocess (src/backend/)
```

- Python contract: **stdout is only the final JSON**; logs and batch progress (`{type:'progress', current, total, file}`) go to stderr. A stray `print` breaks parsing.
- main.js sets thread-limit env vars (`OMP_NUM_THREADS=1` etc.) on analysis subprocesses to avoid native threading conflicts.
- CLIs spawned by main.js: `analyzer.py <path> [--quick | --write-tags]`, `batch_analyzer.py <paths...>`, `export_manager.py <serato|traktor>`, `stems/separator.py` (Demucs). Rekordbox XML is the exception: built in JS (`src/rekordboxXml.js`).
- Packaging: `src/backend` is copied to `resources/backend` (`extraResources`). Always locate scripts with `backendScript()` (`src/mainSupport.js`): the copy inside `app.asar` passes `fs.existsSync` but Python cannot open it.

### Exports

- Rekordbox XML positions are seconds and `POSITION_MARK` types are numbers. The beat grid comes from `grid_bpm` / `beat_offset` in the analysis.
- Traktor NML: cue positions are milliseconds, folders are written `/:a/:b/:`, and playlists refer to tracks by volume + folder + file.

### Analysis flow

`AudioAnalyzer.analyze_audio()` (`analyzer.py`, ~3600 lines) loads audio, precomputes shared features (HPSS, STFT), then finds BPM and its own cues, passes both to `CuePipeline` through `features`, adds key/energy/structure/mix scorecard, merges the cues and returns the JSON.

- **Analysis does not modify the audio file.** Tags are written only by `analyzer.py <file> --write-tags` (analysis JSON on stdin), reached from the UI's "Write Tags" buttons via the `write-tags` IPC handler.
- `CuePipeline` (`pipeline/pipeline.py`) runs its stages **in parallel** on a thread pool (autocue, aubio, pyaudio, chorus_hook, bridge_energy_gap, structure), adds the analyzer's cues, then merges, filters, beat/bar-snaps and de-duplicates (BPM-adaptive spacing, 3–10s), and finally runs `HotCueStage` (up to 8 hot cues, 6s spacing). `pipeline/` must not import `analyzer.py`.
- BPM is a line fit through the tracked beat times; the weighted vote between estimators is only a fallback. Key confidence is the winner's share of the vote.
- HPSS is the slowest DSP step: reuse `features['y_harm']` / `features['y_perc']` instead of separating again.
- `analyze_audio()` stores per-track state on the instance (`self._features`); batch creates one `AudioAnalyzer` per file.
- `cue_points` is the field the UI and exporters read (`cues` is an alias); `hotcues` is separate.

### Caching

`CacheManager` (SQLite, `~/.mixed_in_ai_cache.db`, mtime-invalidated, waveform as a BLOB) serves single-file (not `--quick`) and batch analysis. **Bump `ANALYSIS_VERSION` in `analyzer.py` whenever analysis results change**, or old results keep being returned. Entries without `rgb_waveform_data` are also misses.

### Frontend

- `App.jsx` (~60KB) holds nearly all state and switches `currentView` (`analyze`, `set-planner`, `library`, `dj-mix`, `settings`).
- The library lives in IndexedDB (`libraryStore.js`, 500ms debounced save plus save on unload); an older localStorage copy is moved over on first load. Hot cues and loops are stored separately by `cuePersistence.js`.
- Set planning weights are in `setPlanner.js` (key .55, energy target .2, energy delta .15, BPM .1).
- Playback and effects go through `audioEngine.js` (Web Audio).
- Several components in `src/renderer/` are not imported anywhere (e.g. `StemsPanel`, `EffectRack`, `MixerControls`, `StackedWaveformView`). Check a component is mounted before editing it.

## Adding features

- **Export format:** `tools/export_<format>.py` → register in `export_manager.py` → `ipcMain.handle` in `main.js` → expose in `preload.js` → UI trigger.
- **Pipeline stage:** plain class (no base class) with `run(file_path, y=None, sr=None, features=None)` returning a dict such as `{"cues": [...]}`. Stages run concurrently and cannot see each other's output. Wire it into `CuePipeline.__init__`, `run()` (submit and collect) and the merge; new cue types also need `PRIORITY_ORDER`.

## Conventions

- Functional React components, one CSS file per component, theme variables in `theme.css`.
- Python uses type hints and docstrings. Log prefixes: `[MAIN]`, `[PYTHON]`, `[PRELOAD]`.
