import pandas as pd
import pandera.pandas as pa
import pytest

from reg_copilot.config import config
from reg_copilot.data import get_raw, load_tables
from reg_copilot.evaluation import golden_set, score
from reg_copilot.gate import PIPELINE, main as gate, per_question
from reg_copilot.holdout import as_sets, forward_split, load_holdout, random_split
from reg_copilot.retrieval import RETRIEVERS
from reg_copilot.validate import HOLDOUT, SCHEMAS, check_split, validate_table


def raw(filename):
    return pd.read_parquet(get_raw(filename))


def test_raw_tables_valid():
    for filename, schema in SCHEMAS.items():
        assert len(validate_table(raw(filename), schema)) == len(raw(filename))


# One bad value per column the schema checks, plus a column it does not know: lazy validation names them all.
def test_bad_provisions():
    df = raw("eu_provisions.parquet").head(3).copy()
    df.loc[0, "provision_type"] = "preamble"
    df.loc[1, "text"] = ""
    df.loc[2, "celex"] = "2024R1689"
    df["extra"] = 1
    with pytest.raises(pa.errors.SchemaErrors) as err:
        validate_table(df, SCHEMAS["eu_provisions.parquet"])
    failed = set(err.value.failure_cases.column.dropna())
    assert {"provision_type", "text", "celex"} <= failed
    assert "extra" in set(err.value.failure_cases.failure_case)


def test_bad_act_date():
    df = raw("eu_acts.parquet").head(1).copy().astype({"oj_publication_date": object})
    df.loc[0, "oj_publication_date"] = "not a date"
    with pytest.raises(pa.errors.SchemaErrors):
        validate_table(df, SCHEMAS["eu_acts.parquet"])


# The real holdout is checked by make validate and make gate, not here: a broken holdout must stop the pipeline at
#   validation or at the gate, where its owner looks. These tests check the checkers, on rows written for them.
GOOD = {"question": ["Which article of the AI Act deals with definitions?"],
        "family":   ["article lookup"],
        "celex":    ["32024R1689"],
        "answer":   ["Article 3"],
        "relevant": ["32024R1689|as_published|article|3;32024R1689|consolidated|article|3"]}


def test_good_holdout_row():
    df = pd.DataFrame(GOOD)
    assert len(validate_table(df, HOLDOUT)) == 1
    t = load_tables()
    assert check_split(as_sets(df), t.prov, t.acts, config["holdout_start"]) == []


def test_bad_holdout_row():
    df = pd.DataFrame(GOOD).assign(family="lookup", answer="Art. 3")
    with pytest.raises(pa.errors.SchemaErrors) as err:
        validate_table(df, HOLDOUT)
    assert set(err.value.failure_cases.column) == {"family", "answer"}


# A question on the GDPR (2016) is earlier than the holdout's window; a cited id the data does not hold is reported.
def test_split_problems():
    t = load_tables()
    bad = pd.DataFrame({"question": ["q1", "q2"],
                        "celex":    ["32016R0679", "32024R1689"],
                        "relevant": [{"32016R0679|as_published|article|52"}, {"32024R1689|as_published|article|999"}]})
    problems = check_split(bad, t.prov, t.acts, config["holdout_start"])
    assert len(problems) == 2
    assert "before holdout_start" in problems[0]
    assert "not in the data" in problems[1]


# The frozen file is exactly the forward split the code cuts today, and the random split is the same size.
def test_holdout_is_forward_split():
    frozen = load_holdout(config["holdout_path"])
    assert list(frozen.question) == list(forward_split().question)
    assert len(random_split()) == len(frozen) == 82


# per_question uses evaluation.score's definitions: the means agree family by family.
def test_per_question_matches_score():
    gold = golden_set()
    lookups = gold[gold.family.isin(["article lookup", "boilerplate lookup"])]
    rows = per_question(RETRIEVERS[PIPELINE], lookups).assign(family=lookups.family.values)
    assert rows.groupby("family").mean().equals(score(RETRIEVERS[PIPELINE], lookups)[rows.columns.drop("family")].astype(float))


def test_gate_changed_holdout(tmp_path):
    changed = tmp_path / "holdout.csv"
    changed.write_text(open(config["holdout_path"]).read().replace("Article 46", "Article 47", 1))
    assert gate(["--holdout", str(changed)]) == 2


def test_gate_missing_holdout(tmp_path):
    assert gate(["--holdout", str(tmp_path / "missing.csv")]) == 3
