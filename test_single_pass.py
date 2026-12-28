#!/usr/bin/env python3
"""
analyze_audio must do the expensive work once per track and leave the file untouched.

Runs a real analysis of a short generated tone.
"""

import hashlib
import os
import sys
import tempfile

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src', 'backend'))

from analyzer import AudioAnalyzer


def _digest(path):
    with open(path, 'rb') as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def test_one_pass_and_file_untouched():
    sr = 22050
    t = np.arange(sr * 30) / sr
    audio = 0.3 * np.sin(2 * np.pi * 220 * t) + 0.6 * np.sin(2 * np.pi * 55 * (t % 0.5)) * np.exp(-(t % 0.5) * 30)
    calls = []
    original = AudioAnalyzer._precompute_features
    AudioAnalyzer._precompute_features = lambda self, y, rate: (calls.append(1), original(self, y, rate))[1]
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, 'tone.wav')
            sf.write(path, audio, sr)
            before = _digest(path)
            result = AudioAnalyzer().analyze_audio(path)
            assert result, "analysis failed"
            assert len(calls) == 1, f"track was analyzed {len(calls)} times"
            assert _digest(path) == before, "analysis modified the audio file"
            assert result['hotcues'], "no hot cues"
            assert 0 <= result['beat_offset'] < 60.0 / result['grid_bpm'], "no beat grid"
            stage_cues = (result['pipeline']['stages'].get('analyzer') or {}).get('cues')
            assert stage_cues, "the analyzer's own cues never reached the cue pipeline"
            assert 'error' not in result['pipeline'], result['pipeline'].get('error')
    finally:
        AudioAnalyzer._precompute_features = original


def test_energy_reuses_percussive_signal():
    """With the percussive part supplied, energy analysis must not separate it again."""
    import librosa
    sr = 22050
    t = np.arange(sr * 40) / sr
    y = (0.3 * np.sin(2 * np.pi * 220 * t) + 0.6 * np.sin(2 * np.pi * 55 * (t % 0.5)) * np.exp(-(t % 0.5) * 30)).astype(np.float32)
    analyzer = AudioAnalyzer()
    expected = analyzer._analyze_energy_levels(y, sr)
    y_perc = librosa.effects.hpss(y, margin=8.0)[1]

    original = librosa.effects.hpss
    librosa.effects.hpss = lambda *a, **k: (_ for _ in ()).throw(AssertionError("hpss ran again"))
    try:
        found = analyzer._analyze_energy_levels(y, sr, {'y_perc': y_perc})
    finally:
        librosa.effects.hpss = original
    assert found['energy_metrics']['rhythmic_energy'] == expected['energy_metrics']['rhythmic_energy']
    assert abs(found['energy_level'] - expected['energy_level']) < 1e-6


if __name__ == "__main__":
    test_one_pass_and_file_untouched()
    print("PASS test_one_pass_and_file_untouched")
    test_energy_reuses_percussive_signal()
    print("PASS test_energy_reuses_percussive_signal")
