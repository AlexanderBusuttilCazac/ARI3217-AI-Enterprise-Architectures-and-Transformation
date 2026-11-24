import pytest

from reg_copilot.data import load_tables
from reg_copilot.evaluation import amendment_questions, golden_set, operating_point, scoreboard
from reg_copilot.graph import knowledge_graph, sparql

# The notebook prints recall to two decimals and the operating point to three, so a result matches when it is within
# half a unit of the last printed digit. Counts must match exactly.
TOLERANCE = 0.005

# recall@1 and recall@5 of the seven retrievers, copied from the notebook's scoreboard: {retriever: {family: (r@1, r@5)}}
RECALL = {
    "BM25": {
        "article lookup": (0.52, 0.78),   "as-of date": (0.05, 0.11),
        "boilerplate lookup": (0.21, 0.41)
    },
    "TF-IDF cosine": {
        "article lookup": (0.42, 0.65),   "as-of date": (0.00, 0.07),
        "boilerplate lookup": (0.11, 0.34)
    },
    "hybrid (RRF of BM25 + TF-IDF)": {
        "article lookup": (0.50, 0.73),   "as-of date": (0.00, 0.07),
        "boilerplate lookup": (0.20, 0.40)
    },
    "BM25 + act filter": {
        "article lookup": (0.66, 0.87),   "as-of date": (0.05, 0.19),
        "boilerplate lookup": (0.64, 0.83)
    },
    "BM25 + act + binding only": {
        "article lookup": (0.82, 0.94),   "as-of date": (0.05, 0.25),
        "boilerplate lookup": (0.77, 0.91)
    },
    "… + article/date routing": {
        "article lookup": (0.81, 0.94),   "as-of date": (0.44, 1.00),
        "boilerplate lookup": (0.77, 0.91)
    },
    "… + as-of version (graph filter)": {
        "article lookup": (0.81, 0.96),   "as-of date": (1.00, 1.00),
        "boilerplate lookup": (0.77, 0.95)
    },
}


def test_corpus_counts():
    prov = load_tables().prov
    assert len(prov) == 2518
    assert prov.celex.nunique() == 12
    assert len(prov.drop_duplicates(["celex", "provision_type", "provision_number"])) == 2015


def test_graph_counts():
    assert len(knowledge_graph()) == 22620
    for kind, expected in [("Obligation", 109), ("Applicability", 304), ("Amendment", 46)]:
        assert sparql(f"SELECT (COUNT(?x) AS ?n) WHERE {{ ?x a reg:{kind} }}").n.iloc[0] == expected


def test_golden_counts():
    assert golden_set().family.value_counts().to_dict() == {
        "article lookup": 113,   "boilerplate lookup": 102,
        "as-of date": 57
    }
    assert len(amendment_questions()) == 133
    assert amendment_questions().label.sum() == 45
    assert len(golden_set()) + len(amendment_questions()) == 405


# The headline numbers: the full pipeline's recall@1 and recall@5.
def test_headline_recall():
    full = scoreboard().xs("… + as-of version (graph filter)", level="retriever")
    assert full.loc["article lookup", "recall@1"] == pytest.approx(0.81, abs=TOLERANCE)
    assert full.loc["article lookup", "recall@5"] == pytest.approx(0.96, abs=TOLERANCE)
    assert full.loc["as-of date", "recall@1"] == pytest.approx(1.00, abs=TOLERANCE)
    assert full.loc["as-of date", "recall@5"] == pytest.approx(1.00, abs=TOLERANCE)


def test_scoreboard_recall():
    board = scoreboard()
    for retriever, families in RECALL.items():
        for family, (recall1, recall5) in families.items():
            assert board.loc[(retriever, family), "recall@1"] == pytest.approx(recall1, abs=TOLERANCE), (retriever, family)
            assert board.loc[(retriever, family), "recall@5"] == pytest.approx(recall5, abs=TOLERANCE), (retriever, family)


# A 4,000-token budget: whole provisions fit k = 4, passages capped at 400 words fit k = 8, at about EUR 0.013 per answer.
def test_operating_point():
    point = operating_point()
    assert point.k_full == 4
    assert point.k_cap == 8
    assert point.op.loc[4, "recall@k"] == pytest.approx(0.940, abs=0.0005)
    assert point.op.loc[8, "recall@k"] == pytest.approx(0.991, abs=0.0005)
    assert point.cost == pytest.approx(0.0128, abs=0.00005)
