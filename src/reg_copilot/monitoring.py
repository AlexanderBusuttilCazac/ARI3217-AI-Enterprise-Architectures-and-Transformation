# S4-S6. The monitoring plan's numbers (the notebook's Section 7, month by month on one time axis).
#   An index built before the Digital Omnibus and never refreshed (the stale index) answers "does it apply
#   yet?" for every binding AI Act provision and tier. Per month:
#     the drift statistic: PSI of the stale index's own yes/no answer mix against the previous month. It
#       needs no labels, so production can compute it.
#     the metric: the share of those answers that agree with the law in force on that date.
#   reg-monitor prints the table, saves the figure and records both in MLflow.

import argparse
import logging
import os
from pathlib import Path

import numpy as np
import pandas as pd

import reg_copilot.logger  # noqa: F401  side effect: configures logging
from reg_copilot.config import config
from reg_copilot.data import load_tables
from reg_copilot.graph import sparql
from reg_copilot.versions import HIGH_RISK_CORE_SECTIONS, applies_from, state, version_in_force

logger = logging.getLogger(__name__)

STALE = "as_published"     # the text a pre-Omnibus index holds


# For each binding AI Act provision and tier under one text version: the date it applies from.
def plan(version) -> pd.Series:
    prov = load_tables().prov
    rows = prov[(prov.celex == config["ai_act"]) & prov.binding & (prov.text_version == version)]
    dates = {}
    for r in rows.itertuples():
        tiers = ["annex_iii", "annex_i"] if (r.chapter == "III" and r.section in HIGH_RISK_CORE_SECTIONS) else ["any"]
        for tier in tiers:
            dates[(r.provision_type, r.provision_number, tier)] = applies_from(r, tier, version)[0]
    return pd.Series(dates)


# Population stability index between two yes/no answer mixes (shares of "yes"), over n answers. Half an answer
#   is added to each bin, so a bin that is empty in one month does not make the index infinite.
def psi(before, after, n, smoothing=config["monitoring"]["smoothing"]):
    a = np.array([1 - before, before]) * n + smoothing
    b = np.array([1 - after, after]) * n + smoothing
    a, b = a / a.sum(), b / b.sum()
    return float(((b - a) * np.log(b / a)).sum())


# One row per month: what the stale index says, what the law in force says, the drift statistic and the metric.
def drift_timeline() -> pd.DataFrame:
    stale = plan(STALE)
    plans = {STALE: stale, "consolidated": plan("consolidated")}
    rows = []
    for month in pd.date_range(config["timeline_start"], config["timeline_end"], freq="MS"):
        version = version_in_force(config["ai_act"], month)
        truth = plans[version]
        common = truth.index.intersection(stale.index)
        rows.append({"month":                month,
                     "text_in_force":        version,
                     "served_yes":           float((stale <= month).mean()),
                     "true_yes":             float((truth <= month).mean()),
                     "applies_yet_accuracy": float(((truth[common] <= month) == (stale[common] <= month)).mean()),
                     "from_when_accuracy":   float((truth[common] == stale[common]).mean()),
                     "missing_provisions":   len(truth.index.difference(stale.index))})
    table = pd.DataFrame(rows).set_index("month")
    before = table.served_yes.shift(1).fillna(table.served_yes.iloc[0])
    table.insert(2, "psi", [psi(b, a, len(stale)) for b, a in zip(before, table.served_yes)])
    table["alert"] = table.psi >= config["monitoring"]["psi_alert"]
    return table


# The re-index signal from the graph (competency question 4): acts amended after the date of the text the
#   dataset holds for them. Any row means some answers come from a text that is no longer the law.
STALE_TEXTS_Q = """SELECT DISTINCT ?act ?amending_act ?published ?text_valid_from WHERE {
  ?x reg:amendsAct ?a ; reg:publishedOn ?published ; reg:celex ?amending_act . ?a reg:shortTitle ?act .
  ?v reg:ofAct ?a ; reg:validFrom ?text_valid_from .
  FILTER NOT EXISTS { ?v2 reg:ofAct ?a ; reg:validFrom ?d2 . FILTER(?d2 > ?text_valid_from) }
  FILTER(?published > ?text_valid_from) } ORDER BY ?published"""


def stale_texts() -> pd.DataFrame:
    return sparql(STALE_TEXTS_Q)


# The drift statistic and the metric per month, one panel each on a shared time axis, with the alert threshold,
#   the day the Omnibus applied and the snapshot date.
def plot(table, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    palette, alert = config["palette"], config["monitoring"]["psi_alert"]
    omnibus = state().ver_valid[(config["ai_act"], "consolidated")][0]     # the day the amended text applies
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(10, 5.6), sharex=True)
    top.bar(table.index, table.psi, width=26, align="edge", color=palette["series"][0])
    top.axhline(alert, color=palette["ink"], ls="--", lw=1)
    top.text(table.index[0], alert, f"alert threshold {alert}", color=palette["ink"], fontsize=8, va="bottom")
    top.set_title("Drift: PSI of the stale index's yes/no answers, against the month before",
                  loc="left", fontsize=9, color=palette["ink"])
    months = table.index.append(pd.DatetimeIndex([table.index[-1] + pd.offsets.MonthBegin()]))   # the last month drawn to its end
    accuracy = list(table.applies_yet_accuracy) + [table.applies_yet_accuracy.iloc[-1]]
    bottom.step(months, accuracy, where="post", lw=2, color=palette["series"][0])
    low = table.applies_yet_accuracy.idxmin()
    bottom.annotate(f"{table.applies_yet_accuracy.min():.2f}", (low, table.applies_yet_accuracy.min()),
                    xytext=(0, -12), textcoords="offset points", fontsize=8, color=palette["ink"])
    bottom.set_ylim(0.6, 1.04)
    bottom.set_title("Metric: share of its 'applies yet?' answers that agree with the law in force",
                     loc="left", fontsize=9, color=palette["ink"])
    for x, text, ha in [(omnibus, "Omnibus applies ", "right"), (pd.Timestamp(config["snapshot"]), " snapshot", "left")]:
        for ax in (top, bottom):
            ax.axvline(x, color=palette["muted"], ls=":", lw=1)
        top.text(x, top.get_ylim()[1], text, color=palette["muted"], fontsize=8, ha=ha, va="top")
    for ax in (top, bottom):
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["left", "bottom"]].set_color(palette["grid"])
        ax.tick_params(colors=palette["muted"], labelsize=8)
        ax.grid(axis="y", color=palette["grid"], lw=0.8)
        ax.set_axisbelow(True)
    fig.suptitle("The drift alerts follow the 2024 plan's dates; the metric follows the law", x=0.01, ha="left", fontsize=11, color=palette["ink"])
    fig.tight_layout()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Compute the drift statistic and the metric per month, and track them.")
    parser.add_argument("--figure", default=config["monitoring"]["figure"])
    args = parser.parse_args(argv)

    table = drift_timeline()
    stale = stale_texts()
    alerts = table[table.alert]
    print(table.round(3).to_string())
    print(f"\nalerts (PSI >= {config['monitoring']['psi_alert']}): {', '.join(alerts.index.strftime('%Y-%m'))}")
    print(f"stale texts on the snapshot date: {len(stale)}")
    print(stale.to_string(index=False))
    plot(table, args.figure)
    logger.info("Figure saved to %s", args.figure)

    uri = os.environ.get("MLFLOW_TRACKING_URI", config["mlflow"]["tracking_uri"])
    if uri.lower() == "none":
        logger.warning("Tracking is off: this run is not recorded")
        return 0

    import mlflow
    from reg_copilot.train import git_state

    mlflow.set_tracking_uri(uri)
    mlflow.set_experiment(config["mlflow"]["monitoring_experiment"])
    with mlflow.start_run(run_name="drift") as run:
        mlflow.log_params({"timeline_start": config["timeline_start"],    "timeline_end": config["timeline_end"],
                           "stale_text":     STALE,                       "answers":      len(plan(STALE)),
                           "psi_reference":  "previous month",            "smoothing":    config["monitoring"]["smoothing"],
                           "psi_alert":      config["monitoring"]["psi_alert"]})
        for step, row in enumerate(table.itertuples()):     # step 0 is the first month of the timeline
            mlflow.log_metrics({"psi":                  row.psi,
                                "applies_yet_accuracy": row.applies_yet_accuracy,
                                "from_when_accuracy":   row.from_when_accuracy,
                                "served_yes":           row.served_yes,
                                "true_yes":             row.true_yes}, step=step)
        mlflow.log_metrics({"alerts":                   int(table.alert.sum()),
                            "min_applies_yet_accuracy": table.applies_yet_accuracy.min(),
                            "stale_texts":              len(stale)})
        commit, dirty = git_state()
        mlflow.set_tags({"git_commit": commit,     "git_dirty": dirty,
                         **{f"data_sha256.{name}": value for name, value in config["data_sha256"].items()}})
        mlflow.log_text(table.to_csv(), "drift.csv")
        mlflow.log_text(stale.to_csv(index=False), "stale_texts.csv")
        mlflow.log_artifact(args.figure)
        logger.info("Run %s recorded in MLflow", run.info.run_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
