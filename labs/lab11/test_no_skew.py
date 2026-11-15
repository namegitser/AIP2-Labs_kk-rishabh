"""Lab 11 -- tests that fail if the skew returns.  Fixtures provided; the four tests are YOURS.

    MODEL_DIR=artifacts/bundle HISTORY_PATH=artifacts/features/history.parquet \\
        pytest labs/lab11/test_no_skew.py -q

Four guards, each against a different way the skew comes back:

  1. test_service_uses_the_shared_definition
        someone re-implements the feature inside the service
  2. test_training_features_equal_online_features
        the training table was built some other way than the online function
  3. test_definition_never_sees_the_future
        someone "improves" the definition with a centred or forward window
  4. test_service_reproduces_the_pipeline
        end to end: the running service and the training pipeline disagree
        about the same claims (e.g. params.yaml points training back at the
        batch column)
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pandas as pd
import pytest

HERE = Path(__file__).resolve().parent
ROOT = next(d for d in (HERE, *HERE.parents) if (d / "pyproject.toml").exists())
sys.path.insert(0, str(HERE))
import features as F  # noqa: E402

FEATURES = ROOT / "artifacts/features/claims_features.parquet"
HISTORY = ROOT / "artifacts/features/history.parquet"
PREDICTIONS = ROOT / "artifacts/lab08/predictions.parquet"


@pytest.fixture(scope="module")
def table() -> pd.DataFrame:
    return pd.read_parquet(FEATURES)


@pytest.fixture(scope="module")
def history() -> F.History:
    return F.History.from_parquet(HISTORY)


@pytest.fixture(scope="module")
def app_module():
    os.environ.setdefault("MODEL_DIR", str(ROOT / "artifacts/bundle"))
    os.environ.setdefault("HISTORY_PATH", str(HISTORY))
    spec = importlib.util.spec_from_file_location("app", HERE / "app.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["app"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_service_uses_the_shared_definition(app_module):
    """The service imports the SAME function object as features.py -- no copy."""
    pytest.fail("yours -- see CODE_GUIDE.md §4")


def test_training_features_equal_online_features(table, history):
    """The training table's claims_in_last_90d equals the online function, row by row."""
    pytest.fail("yours -- see CODE_GUIDE.md §4")


def test_definition_never_sees_the_future(table):
    """Delete everything filed after a claim; its feature must not change."""
    pytest.fail("yours -- see CODE_GUIDE.md §4")


def test_service_reproduces_the_pipeline(app_module, table):
    """For real holdout claims, /predict returns exactly the pipeline's p_reject."""
    pytest.fail("yours -- see CODE_GUIDE.md §4")
