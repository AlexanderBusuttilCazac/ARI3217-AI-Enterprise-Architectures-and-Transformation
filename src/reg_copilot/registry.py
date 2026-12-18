# S6. Register runs and move aliases in the MLflow model registry.
#
#   reg-registry register               register the run reg-train just recorded, only if it passed the gate
#                                       and came from committed code
#   reg-registry alias champion 2       point the champion alias at version 2
#   reg-registry card 2 docs/model_card.md
#   reg-registry show                   list versions and aliases

import argparse
import logging
import os
from pathlib import Path

import mlflow
from mlflow import MlflowClient

import reg_copilot.logger  # noqa: F401  side effect: configures logging
from reg_copilot.config import config
from reg_copilot.train import LAST_RUN, metric_key

logger = logging.getLogger(__name__)

CARD_LIMIT = 5000   # MLflow keeps at most 5,000 characters in a version's description, and the card lives there


# Registers one run: the one named, or the last one reg-train recorded on this machine.
def register(client, run_id=None):
    if run_id is None:
        if not Path(LAST_RUN).exists():
            logger.error("No run recorded here yet: run reg-train first, or pass --run-id")
            return 1
        run_id = Path(LAST_RUN).read_text().strip()
    run = client.get_run(run_id)
    if run.data.tags.get("gate_passed") != "true":
        logger.error("Run %s failed the gate: tracked, but not registered", run_id)
        return 1
    if run.data.tags.get("git_dirty") != "false":
        logger.error("Run %s came from uncommitted changes: commit, train again, then register", run_id)
        return 1
    version = mlflow.register_model(run.data.tags["model_uri"], config["mlflow"]["model_name"])
    logger.info("Registered run %s as %s version %s", run_id, version.name, version.version)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Work with the copilot's model registry.")
    sub = parser.add_subparsers(dest="command", required=True)
    reg = sub.add_parser("register")
    reg.add_argument("--run-id")
    alias = sub.add_parser("alias")
    alias.add_argument("name")
    alias.add_argument("version")
    card = sub.add_parser("card")
    card.add_argument("version")
    card.add_argument("path")
    sub.add_parser("show")
    args = parser.parse_args(argv)

    mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", config["mlflow"]["tracking_uri"]))
    client = MlflowClient()
    name = config["mlflow"]["model_name"]

    if args.command == "register":
        return register(client, args.run_id)
    if args.command == "alias":
        client.set_registered_model_alias(name, args.name, args.version)
        logger.info("%s@%s -> version %s", name, args.name, args.version)
    elif args.command == "card":
        card = Path(args.path).read_text()
        if len(card) > CARD_LIMIT:
            logger.error("%s has %d characters; a version's description holds at most %d", args.path, len(card), CARD_LIMIT)
            return 1
        client.update_model_version(name, args.version, description=card)
        logger.info("Model card attached to %s version %s", name, args.version)
    elif args.command == "show":
        if not client.search_registered_models(filter_string=f"name='{name}'"):
            logger.error("No model called %s is registered yet: run make register", name)
            return 1
        aliases = {}
        for alias_name, version in client.get_registered_model(name).aliases.items():
            aliases.setdefault(version, []).append(alias_name)
        for v in sorted(client.search_model_versions(f"name='{name}'"), key=lambda v: int(v.version)):
            run = client.get_run(v.run_id)
            metric = run.data.metrics.get(metric_key(config["gate_metric"]), float("nan"))
            print(f"version {v.version:>3}  {config['gate_metric']} {metric:.3f}  "
                  f"kaggle v{run.data.params.get('kaggle_version')}  index {run.data.params.get('index'):<4}  "
                  f"run {v.run_id[:8]}  {' '.join(aliases.get(v.version, []))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
