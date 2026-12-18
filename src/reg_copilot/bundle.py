# S6. The index-and-graph build as an MLflow model. A registered version carries the exact raw files it was built
#   from (checked by SHA-256) and the settings that rebuild it, so the API can serve it without Kaggle and
#   without the data folder. Loading it points the package at those files.

import json
import shutil
from pathlib import Path

import mlflow
import pandas as pd

from reg_copilot.config import config
from reg_copilot.data import get_raw, use_raw_dir
from reg_copilot.retrieval import get_index, retrieve

BUILD = "build.json"


# Copies the verified raw files into folder/raw and writes the settings the build depends on.
def write_build(folder, index):
    raw = Path(folder) / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    for filename in config["data_sha256"]:
        shutil.copy(get_raw(filename), raw / filename)
    settings = {"kaggle_version": config["kaggle_version"],     "snapshot": str(config["snapshot"]),
                "data_sha256": config["data_sha256"],            "index": index}
    (Path(folder) / BUILD).write_text(json.dumps(settings, indent=2))


def read_build(folder) -> dict:
    return json.loads((Path(folder) / BUILD).read_text())


# Points the package at a build: its raw files and its settings. Call it before anything is loaded.
def use_build(folder) -> dict:
    settings = read_build(folder)
    config.update(kaggle_version=settings["kaggle_version"],   snapshot=settings["snapshot"],
                  data_sha256=settings["data_sha256"],         index=settings["index"])
    use_raw_dir(Path(folder) / "raw")
    return settings


# The MLflow model: loading it applies the build and builds the index; predict returns the top-k provision ids
#   for each (question, as_of) row, exactly as /ask retrieves them.
class Copilot(mlflow.pyfunc.PythonModel):
    def load_context(self, context):
        self.settings = use_build(context.artifacts["build"])
        get_index()

    def predict(self, context, model_input: pd.DataFrame, params=None):
        ix = get_index()
        return [list(ix.pid[retrieve(q, index=config["index"], date=pd.Timestamp(d))[: config["k"]]])
                for q, d in zip(model_input.question, model_input.as_of)]
