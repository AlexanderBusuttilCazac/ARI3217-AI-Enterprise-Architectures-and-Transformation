import pytest

from reg_copilot.config import config
from reg_copilot.data import get_raw
from reg_copilot.traps import ambiguous_lookups, repeated_headings, trap_table, validation_table

# The notebook's trap table, row by row: (naive, honest). It prints the table rounded to two decimals, so the test
#   compares the rounded values (one value, 0.625, is printed as 0.62).
#   1 top-1 hit is a recital · 1 obligations read from recitals
#   2 date correct before the Omnibus · 2 "applies yet?" correct · 2 curated dates missing from the cellar metadata
#   3 recall@1 with headings indexed against body only
#   4 distinct articles in the top five · 4 boilerplate recall@1 without and with the act filter
TRAPS = [(0.29, 0.00),
         (123,  0),
         (0.62, 1.00),
         (0.51, 1.00),
         (3,    0),
         (0.80, 0.49),
         (4.02, 5.00),
         (0.21, 0.64)]


def test_trap_table():
    table = trap_table().round(2)
    for (naive, honest), row in zip(TRAPS, table.itertuples()):
        assert row.naive == pytest.approx(naive), row.Index
        assert row.honest == pytest.approx(honest), row.Index


# Each trap handled: no recital first, no obligation read from a recital, every as-of answer right.
def test_honest_guards():
    honest = trap_table().honest.tolist()
    assert honest[0] == 0
    assert honest[1] == 0
    assert honest[2] == 1.0
    assert honest[3] == 1.0


# A check the graph can fail: the naive extraction breaks the SHACL shapes, the strict one conforms.
def test_naive_graph_fails():
    table = validation_table()
    naive = table.loc["naive extraction (any modal, every provision)"]
    strict = table.loc["strict extraction (shall, binding provisions)"]
    assert not naive["conforms"]
    assert naive["obligations in recitals"] == 123
    assert naive["obligations read from an amending act"] == 22
    assert strict["conforms"]


# Not on the card: three headings each name two different articles of one act. The test fails if the data gains
#   or loses one, since each changes which golden questions have two right answers.
HEADINGS = {("GDPR", "Independence"):                                              ["52", "69"],
            ("Digital Services Act", "Exclusion for micro and small enterprises"): ["19", "29"],
            ("Data Governance Act", "Monitoring of compliance"):                   ["14", "24"]}


def test_repeated_headings():
    table = repeated_headings()
    assert {(r.act, r.heading): r.articles for r in table.itertuples()} == HEADINGS


# One golden question has two right answers, and the score credits the article it does not state.
def test_ambiguous_lookup():
    amb = ambiguous_lookups()
    assert len(amb) == 1
    assert amb.answer[0] == "Article 69"
    assert amb["top-1"][0] == "Article 52"
    assert amb.credited[0]


# Input check: every raw file matches the SHA-256 recorded in config.yaml (get_raw refuses a changed file).
def test_raw_hashes():
    for filename in config["data_sha256"]:
        assert get_raw(filename).exists()
