import hashlib

from reg_copilot.bundle import read_build, write_build
from reg_copilot.config import config
from reg_copilot.train import git_state, metric_key

# These need no MLflow server, so make ci runs them on any machine (Session 06).


def test_metric_key():
    assert metric_key("recall@5") == "holdout_recall_at_5"
    assert metric_key("MRR") == "holdout_MRR"
    assert metric_key("recall@1", "random") == "random_recall_at_1"


def test_git_state():
    commit, dirty = git_state()
    assert len(commit) == 40
    assert dirty in ("true", "false")


# A build carries the exact raw files it was made from, and the settings that rebuild it.
def test_build(tmp_path):
    write_build(tmp_path, "hd")
    settings = read_build(tmp_path)
    assert settings["kaggle_version"] == config["kaggle_version"]
    assert settings["index"] == "hd"
    for filename, expected in config["data_sha256"].items():
        assert hashlib.sha256((tmp_path / "raw" / filename).read_bytes()).hexdigest() == expected
