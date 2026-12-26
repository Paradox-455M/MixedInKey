#!/usr/bin/env python3
"""
Regression test: tracks analyzed in parallel must not share per-track state.

Analysis and the cache are stubbed, so no audio file is read or written.
"""

import os
import sys
import threading

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src', 'backend'))

import analyzer


def test_batch_tracks_do_not_share_features():
    """Each batch track must see its own feature cache from start to finish."""
    both_stored = threading.Barrier(2)

    def fake_analyze(self, path):
        self._features = {'path': path}
        both_stored.wait(5)
        return {'seen': self._features['path']}

    class NoCache:
        def get(self, path):
            return None

        def set(self, path, analysis):
            pass

    original_analyze, original_cache = analyzer.AudioAnalyzer.analyze_audio, analyzer.CacheManager
    analyzer.AudioAnalyzer.analyze_audio, analyzer.CacheManager = fake_analyze, NoCache
    try:
        results = analyzer.AudioAnalyzer().analyze_batch_parallel(['a.wav', 'b.wav'])
    finally:
        analyzer.AudioAnalyzer.analyze_audio, analyzer.CacheManager = original_analyze, original_cache

    assert len(results) == 2
    for item in results:
        seen = item['analysis']['seen']
        assert seen == item['file_path'], f"{item['file_path']} used features from {seen}"


if __name__ == "__main__":
    test_batch_tracks_do_not_share_features()
    print("PASS test_batch_tracks_do_not_share_features")
