#!/usr/bin/env python3
"""
Accuracy and speed benchmark for the analyzer.

Usage: benchmark.py <audio_folder> <truth.csv> [--quick] [--analyzer PATH]

truth.csv has the header `file,bpm,key`, with keys in Camelot notation (e.g. 8A).
Each track is analyzed as a temporary copy, with a temporary HOME, so neither the
originals nor the analysis cache are touched.
"""

import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

BPM_TOLERANCE = 0.5
DEFAULT_ANALYZER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src', 'backend', 'analyzer.py')


def score_bpm(found: float, true: float) -> str:
    """'exact', 'octave' (half or double) or 'wrong'."""
    if abs(found - true) <= BPM_TOLERANCE:
        return 'exact'
    if any(abs(found * factor - true) <= BPM_TOLERANCE for factor in (0.5, 2.0)):
        return 'octave'
    return 'wrong'


def score_key(found: str, true: str) -> str:
    """'exact', 'neighbor' (compatible on the Camelot wheel) or 'wrong'."""
    found, true = found.strip().upper(), true.strip().upper()
    if found == true:
        return 'exact'
    try:
        number_f, letter_f = int(found[:-1]), found[-1]
        number_t, letter_t = int(true[:-1]), true[-1]
    except (ValueError, IndexError):
        return 'wrong'
    distance = min((number_f - number_t) % 12, (number_t - number_f) % 12)
    if (letter_f == letter_t and distance == 1) or (letter_f != letter_t and distance == 0):
        return 'neighbor'
    return 'wrong'


def analyze_copy(path: str, analyzer: str, quick: bool) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        copy = shutil.copy(path, tmp)
        command = [sys.executable, analyzer, copy] + (['--quick'] if quick else [])
        env = dict(os.environ, HOME=tmp, PYTHONDONTWRITEBYTECODE='1')
        done = subprocess.run(command, capture_output=True, text=True, env=env)
        if done.returncode != 0:
            raise RuntimeError(f"analyzer exit {done.returncode}: {done.stderr[-500:]}")
        return json.loads(done.stdout)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument('folder')
    parser.add_argument('truth')
    parser.add_argument('--quick', action='store_true')
    parser.add_argument('--analyzer', default=DEFAULT_ANALYZER)
    args = parser.parse_args()

    with open(args.truth, newline='') as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        print("truth.csv has no rows")
        return 1

    bpm_scores, key_scores, seconds = [], [], []
    print(f"{'file':28} {'bpm':>7} {'true':>6} {'key':>4} {'true':>4} {'conf':>5} {'sec':>6}")
    for row in rows:
        start = time.time()
        try:
            result = analyze_copy(os.path.join(args.folder, row['file']), args.analyzer, args.quick)
        except Exception as error:
            print(f"{row['file']:28} FAILED: {error}")
            bpm_scores.append('wrong')
            key_scores.append('wrong')
            continue
        elapsed = time.time() - start
        seconds.append(elapsed)
        bpm_scores.append(score_bpm(float(result['bpm']), float(row['bpm'])))
        key_scores.append(score_key(result['key'], row['key']))
        print(f"{row['file'][:28]:28} {result['bpm']:>7} {row['bpm']:>6} {result['key']:>4} {row['key']:>4} "
              f"{result.get('key_confidence', 0):>5.2f} {elapsed:>6.1f}")

    total = len(rows)
    print(f"\nBPM  exact {bpm_scores.count('exact')}/{total}  half/double {bpm_scores.count('octave')}  wrong {bpm_scores.count('wrong')}")
    print(f"Key  exact {key_scores.count('exact')}/{total}  neighbor {key_scores.count('neighbor')}  wrong {key_scores.count('wrong')}")
    if seconds:
        print(f"Time {sum(seconds) / len(seconds):.1f}s per track")
    return 0


if __name__ == '__main__':
    sys.exit(main())
