"""Tests of the examples, with generated sounds and stand-ins for the optional packages."""

import runpy
import sys
from collections import defaultdict
from pathlib import Path
from types import ModuleType
from unittest.mock import MagicMock

import numpy as np
import pytest

from examples.synthetic_sounds import util

ROOT = Path(__file__).parent.parent


def test_outlier_performance():
    scores = np.array([1, 1, 1, 1, 0, 0, 0, 0, 0, 0])
    # 5 chunks with a click, of which 3 are found, by 4 detections
    accuracy, recall, precision, f1 = util.outlier_performance(scores, [(1, 6)])
    assert (accuracy, recall, precision) == (0.7, 3 / 5, 3 / 4)
    assert f1 == pytest.approx(2 / 3)


def test_classification_model_separates_tones():
    from examples.synthetic_sounds import classification_problems as problems

    scores, annots, wf = problems.test_classification_model(list("abca"))
    assert len(wf) == 4 * 2048 * 5
    assert util.classification_performance(scores, annots) == (1, 1, 1, 1)


def test_outlier_model_gives_a_score_to_each_chunk(monkeypatch):
    for name in ("librosa", "augly", "augly.audio"):
        monkeypatch.setitem(sys.modules, name, ModuleType(name))
    sys.modules["augly"].audio = sys.modules["augly.audio"]
    from examples.synthetic_sounds import outlier_problems as problems

    def build_click_wf(base_wf, times_for_clicks, sample_rate, **kwargs):
        return base_wf, util.times_to_frames_range(times_for_clicks, 4410, sample_rate)

    monkeypatch.setattr(problems, "build_click_wf", build_click_wf)
    class LoudIsOutlier:
        fit = lambda self, fvs: self
        predict = lambda self, fvs: np.where(np.abs(fvs).max(axis=1) > 2e5, -1, 1)

    wf = np.random.RandomState(0).randint(-30, 30, 2048 * 40)
    wf[2048 * 21 : 2048 * 23] *= 1000
    scores, click_chunks, _ = problems.test_outlier_model(
        wf, times_for_clicks=[1], model=LoudIsOutlier
    )
    assert click_chunks == [(21, 23)]
    assert util.outlier_performance(scores, click_chunks) == (1, 1, 1, 1)
    scores, _, _ = problems.test_outlier_model(wf, times_for_clicks=[1])
    assert len(scores) == 40 and set(scores) == {-1, 1}


class SessionState(dict):
    """Streamlit's session state: a dict with attributes"""

    __getattr__ = dict.__getitem__
    __setattr__ = dict.__setitem__


def test_the_app_loads_each_file_once(monkeypatch):
    streamlit = MagicMock(session_state=SessionState())
    answers = defaultdict(lambda: None, {"Would you like to train a new model?": "No"})
    streamlit.selectbox = lambda label, options: answers[label]
    streamlit.file_uploader = lambda label, type=None: label.split()[3]
    utils = MagicMock(upload_model=lambda file: f"content of {file}")
    controller = MagicMock(PhoneDigitsTestController=lambda *args: args)
    stand_ins = {
        "streamlit": streamlit,
        "taped": MagicMock(),
        "examples.phone_digits.utils": utils,
        "examples.phone_digits.controller": controller,
        "examples.phone_digits.streamlit_utils": MagicMock(),
    }
    for name, module in stand_ins.items():
        monkeypatch.setitem(sys.modules, name, module)
    monkeypatch.setattr(streamlit, "button", lambda *args, **kwargs: False)
    runpy.run_path(str(ROOT / "examples" / "phone_digits" / "phone_app_scrap.py"))
    assert streamlit.session_state["TestController"] == (
        "content of featurizer.pkl",
        "content of model.pkl",
        "content of mot.pkl",
    )
