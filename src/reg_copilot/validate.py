# S5. The data contract: every raw table and the frozen holdout checked against a schema before
#   anything is built from them, then the knowledge graph against its SHACL shapes.
#   Exit code of reg-validate: 0 valid, 1 a file, the split or the graph is invalid.

import logging
import sys

import pandas as pd
import pandera.pandas as pa

import reg_copilot.logger  # noqa: F401  side effect: configures logging
from reg_copilot.config import config
from reg_copilot.data import get_raw, load_tables
from reg_copilot.graph import knowledge_graph, shacl_report
from reg_copilot.holdout import LOOKUPS, load_holdout

logger = logging.getLogger(__name__)

CELEX = r"^3\d{4}[RLD]\d{4}$"       # sector 3 (legislation), year, type (regulation, directive, decision), number


# What a valid file looks like. strict=True rejects any column not listed here, so a refresh that
#   adds or renames a column is caught. nullable=True only where the raw data has gaps.
SCHEMAS = {
    "eu_provisions.parquet": pa.DataFrameSchema({
        "provision_id":       pa.Column(str, unique=True),
        "celex":              pa.Column(str, pa.Check.str_matches(CELEX)),
        "text_version":       pa.Column(str, pa.Check.isin(["as_published", "consolidated"])),
        "consolidated_celex": pa.Column(str, nullable=True),
        "provision_type":     pa.Column(str, pa.Check.isin(["article", "recital", "annex"])),
        "provision_number":   pa.Column(str, pa.Check.str_length(min_value=1)),
        "sequence_no":        pa.Column(int, pa.Check.ge(1)),
        "heading":            pa.Column(str, nullable=True),
        "chapter":            pa.Column(str, nullable=True),
        "chapter_title":      pa.Column(str, nullable=True),
        "section":            pa.Column(str, nullable=True),
        "section_title":      pa.Column(str, nullable=True),
        "text":               pa.Column(str, pa.Check.str_length(min_value=1)),
        "word_count":         pa.Column(int, pa.Check.gt(0)),
    }, strict=True),
    "eu_acts.parquet": pa.DataFrameSchema({
        "celex":                       pa.Column(str, pa.Check.str_matches(CELEX), unique=True),
        "short_title":                 pa.Column(str, unique=True),
        "ai_relevance":                pa.Column(str),
        "act_type":                    pa.Column(str, pa.Check.isin(["regulation", "directive"])),
        "title":                       pa.Column(str),
        "eli_url":                     pa.Column(str),
        "year":                        pa.Column(int, pa.Check.in_range(1990, 2030)),
        "act_number":                  pa.Column(int, pa.Check.gt(0)),
        "signature_date":              pa.Column(pa.DateTime, coerce=True),
        "oj_publication_date":         pa.Column(pa.DateTime, coerce=True),
        "first_entry_into_force_date": pa.Column(pa.DateTime, coerce=True),
        "in_force":                    pa.Column(bool),
        "latest_consolidated_celex":   pa.Column(str, nullable=True),
        "has_text":                    pa.Column(bool),
        "eurlex_url":                  pa.Column(str),
        "retrieved_date":              pa.Column(pa.DateTime, coerce=True),
    }, strict=True),
    "eu_act_dates.parquet": pa.DataFrameSchema({
        "date_id":      pa.Column(str, unique=True),
        "celex":        pa.Column(str, pa.Check.str_matches(CELEX)),
        "date_type":    pa.Column(str, pa.Check.isin(["entry_into_force", "deadline", "signature", "application"])),
        "date":         pa.Column(pa.DateTime, coerce=True),
        "scope":        pa.Column(str, nullable=True),
        "text_version": pa.Column(str, nullable=True),
        "status":       pa.Column(str, nullable=True),
        "source":       pa.Column(str, pa.Check.isin(["art_113_curated", "cellar_metadata"])),
    }, strict=True),
    "eu_amendments.parquet": pa.DataFrameSchema({
        "amending_celex":               pa.Column(str, pa.Check.str_matches(CELEX)),
        "amended_celex":                pa.Column(str, pa.Check.str_matches(CELEX)),
        "amending_act_date":            pa.Column(pa.DateTime, coerce=True),
        "amending_oj_publication_date": pa.Column(pa.DateTime, coerce=True),
        "amending_act_title":           pa.Column(str),
        "amending_act_in_dataset":      pa.Column(bool),
    }, strict=True),
}

HOLDOUT = pa.DataFrameSchema({
    "question": pa.Column(str, pa.Check.str_length(min_value=1), unique=True),
    "family":   pa.Column(str, pa.Check.isin(LOOKUPS)),
    "celex":    pa.Column(str, pa.Check.str_matches(CELEX)),
    "answer":   pa.Column(str, pa.Check.str_matches(r"^Article \S+$")),
    "relevant": pa.Column(str, pa.Check.str_length(min_value=1)),
}, strict=True)


# Returns the validated table, or raises pandera's SchemaErrors listing every bad row.
def validate_table(df, schema):
    return schema.validate(df, lazy=True)


# The holdout must sit in the later window, and must cite provisions the data still holds: every
#   question on an act published on or after holdout_start, every relevant id in the corpus and in
#   the question's act.
def check_split(holdout, prov, acts, holdout_start):
    problems = []
    published = acts.set_index("celex").oj_publication_date
    early = holdout[holdout.celex.map(published) < pd.Timestamp(holdout_start)]
    if len(early):
        problems.append(f"{len(early)} holdout questions are on acts published before holdout_start ({holdout_start})")
    known = set(prov.provision_id)
    missing = sorted({p for r in holdout.relevant for p in r} - known)
    if missing:
        problems.append(f"{len(missing)} cited provisions are not in the data, e.g. {missing[0]}")
    foreign = [q for q, c, r in zip(holdout.question, holdout.celex, holdout.relevant) if any(not p.startswith(c + "|") for p in r)]
    if foreign:
        problems.append(f"{len(foreign)} questions cite a provision of another act")
    return problems


def main():
    failed = False
    for filename, schema in SCHEMAS.items():
        try:
            df = validate_table(pd.read_parquet(get_raw(filename)), schema)
            logger.info("%s: %d rows valid", filename, len(df))
        except pa.errors.SchemaErrors as err:
            failed = True
            logger.error("%s failed validation:\n%s", filename, err.failure_cases.to_string())

    try:
        raw = pd.read_csv(config["holdout_path"], dtype=str, keep_default_na=False)
        validate_table(raw, HOLDOUT)
        logger.info("%s: %d rows valid", config["holdout_path"], len(raw))
        if not failed:
            t = load_tables()
            for problem in check_split(load_holdout(config["holdout_path"]), t.prov, t.acts, config["holdout_start"]):
                failed = True
                logger.error("The split is broken: %s", problem)
    except pa.errors.SchemaErrors as err:
        failed = True
        logger.error("%s failed validation:\n%s", config["holdout_path"], err.failure_cases.to_string())
    except FileNotFoundError:
        failed = True
        logger.error("%s not found", config["holdout_path"])

    if not failed:
        conforms, violations = shacl_report(knowledge_graph())
        logger.info("Knowledge graph: SHACL conforms: %s", conforms)
        if not conforms:
            failed = True
            logger.error("SHACL violations: %s", violations)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
