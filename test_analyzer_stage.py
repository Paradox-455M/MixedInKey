#!/usr/bin/env python3
"""
Regression tests for AnalyzerStage, which calls back into AudioAnalyzer.analyze_audio.

DSP and the cue pipeline are stubbed, so no audio file is read or written.
"""

import os
import sys
import threading

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src', 'backend'))

# Same import order as batch_analyzer.py: `analyzer` is imported first and pulls in the pipeline.
import analyzer
from pipeline.analyzer_stage import AnalyzerStage


class _PipelineReached(BaseException):
    """BaseException so analyze_audio's `except Exception` blocks let it through."""


class _ProbePipeline:
    def __init__(self):
        raise _PipelineReached()


def _stub_dsp(instance):
    instance.load_audio = lambda path: ([0.0], 22050, 1.0)
    instance._precompute_features = lambda y, sr: {}
    return instance


def _reaches_pipeline(instance):
    try:
        instance.analyze_audio('track.wav')
    except _PipelineReached:
        return True
    return False


def test_stage_has_an_analyzer():
    assert AnalyzerStage().analyzer is not None, "circular import left the stage without an analyzer"


def test_nested_call_skips_pipeline():
    stage = AnalyzerStage()
    assert stage.analyzer is not None, "stage has no analyzer"
    _stub_dsp(stage.analyzer)
    assert not _reaches_pipeline(stage.analyzer), "nested call ran the pipeline (recursion)"


def test_other_track_keeps_pipeline_during_nested_call():
    """While one track is inside AnalyzerStage, another must still run its pipeline."""
    stage = AnalyzerStage()
    inside, release = threading.Event(), threading.Event()

    def blocked(path):
        inside.set()
        release.wait(5)
        return {}

    stage._call_analyze = blocked
    worker = threading.Thread(target=stage.run, args=('a.wav',))
    worker.start()
    try:
        assert inside.wait(5), "AnalyzerStage never started"
        assert _reaches_pipeline(_stub_dsp(analyzer.AudioAnalyzer())), "other track skipped the cue pipeline"
    finally:
        release.set()
        worker.join()


if __name__ == "__main__":
    analyzer._CuePipeline = _ProbePipeline
    failed = 0
    for test in (test_stage_has_an_analyzer,
                 test_nested_call_skips_pipeline,
                 test_other_track_keeps_pipeline_during_nested_call):
        try:
            test()
            print(f"PASS {test.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {test.__name__}: {e}")
    sys.exit(1 if failed else 0)
