#!/usr/bin/env python3
"""Tests for BPM estimation, key confidence and benchmark scoring."""

import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'src', 'backend'))

from analyzer import AudioAnalyzer
from benchmark import score_bpm, score_key


def _beats(bpm, count=200, hop_seconds=512 / 22050):
    """Beat times as the beat tracker reports them: rounded to analysis frames."""
    return np.round(np.arange(count) * 60.0 / bpm / hop_seconds) * hop_seconds


def test_bpm_comes_from_beat_times():
    for true in (100.0, 122.0, 126.0, 127.5, 174.0):
        found = AudioAnalyzer().detect_bpm_rekordbox_algorithm(None, 22050, {'beat_times': _beats(true)})
        assert abs(found - true) <= 0.1, f"{true} BPM detected as {found}"


def test_bpm_survives_missed_beats():
    beats = np.delete(_beats(126.0), [10, 11, 50, 90])
    found = AudioAnalyzer().detect_bpm_rekordbox_algorithm(None, 22050, {'beat_times': beats})
    assert abs(found - 126.0) <= 0.1, f"detected {found}"


def test_beat_grid_gives_tempo_and_first_beat():
    for true, first in ((126.0, 0.2), (127.5, 0.05), (122.0, 0.4)):
        bpm, offset = AudioAnalyzer()._beat_grid(_beats(true) + first)
        assert abs(bpm - true) <= 0.02, f"{true} BPM gridded as {bpm}"
        assert abs(offset - first) <= 0.015, f"first beat {first} found at {offset}"


def test_beat_grid_starts_at_first_beat_position():
    # Tracking that starts a few beats in still anchors the grid near the file start
    bpm, offset = AudioAnalyzer()._beat_grid(_beats(120.0)[8:] + 0.1)
    assert abs(offset - 0.1) <= 0.015, f"offset {offset}"


def test_beat_grid_needs_enough_beats():
    assert AudioAnalyzer()._beat_grid(_beats(126.0, count=5)) is None


def test_bpm_vote_weights_follow_names():
    estimates = {'tempo': 140.0, 'spectral': 96.0, 'percussive': 118.0}
    assert AudioAnalyzer()._weighted_bpm_voting(estimates) == 118.0


def test_key_confidence_reflects_disagreement():
    analyzer = AudioAnalyzer()
    split = [('a', 'minor', 0.8)] * 3 + [('C', 'major', 0.8)] * 2
    assert 0.5 < analyzer._weighted_key_voting(split)[2] < 1.0
    assert abs(analyzer._weighted_key_voting([('a', 'minor', 0.8)] * 5)[2] - 1.0) < 1e-9


def test_benchmark_scoring():
    assert score_bpm(126.3, 126) == 'exact'
    assert score_bpm(63.0, 126) == 'octave'
    assert score_bpm(95, 126) == 'wrong'
    assert score_key('8a', '8A') == 'exact'
    assert score_key('9A', '8A') == 'neighbor'
    assert score_key('1A', '12A') == 'neighbor'
    assert score_key('8B', '8A') == 'neighbor'
    assert score_key('3A', '8A') == 'wrong'


if __name__ == "__main__":
    failed = 0
    for name, test in list(globals().items()):
        if not name.startswith('test_'):
            continue
        try:
            test()
            print(f"PASS {name}")
        except Exception as e:
            failed += 1
            print(f"FAIL {name}: {e}")
    sys.exit(1 if failed else 0)
