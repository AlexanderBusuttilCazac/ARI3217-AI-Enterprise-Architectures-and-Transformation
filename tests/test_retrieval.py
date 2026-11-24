import numpy as np
import pandas as pd

from reg_copilot.config import config
from reg_copilot.retrieval import get_index, rank, retrieve, rrf, tok, understand


# Lower case, stop words dropped, and terms like "high-risk" and "2024/1689" kept in one piece.
def test_tok_value():
    assert tok("Which Article of the AI Act deals with high-risk systems and 2024/1689?") == ["ai", "high-risk", "systems", "2024/1689"]


# Best score first, and ties keep their original order.
def test_rank_value():
    scores = np.array([1.0, 3.0, 3.0, 2.0])
    assert list(rank(scores)) == [1, 2, 3, 0]


# Side-effect test: ranking must not change the scores it is given.
def test_rank_does_not_modify_input():
    scores = np.array([1.0, 3.0, 3.0, 2.0])
    original = scores.copy()
    rank(scores)
    np.testing.assert_array_equal(scores, original)


# With k = 60: provision 0 scores 1/61 + 1/62, provision 2 scores 1/63 + 1/61, provision 1 scores 1/62 + 1/63.
def test_rrf_value():
    assert list(rrf(np.array([0, 1, 2]), np.array([2, 0, 1]))) == [0, 2, 1]


# A provision ranked first in both lists beats provisions that appear in only one of them.
def test_rrf_rewards_agreement():
    assert rrf(np.array([0, 1]), np.array([0, 2]))[0] == 0


# The next four use the real data (the act aliases come from the acts table).
# Reads the act, the article, the as-of date and the "from when" intent out of a question.
def test_understand_value():
    understood = understand("From when does Article 26 of the artificial intelligence act apply as of 1 July 2026?")
    assert understood == {"celex": config["ai_act"],             "article": "26",
                          "as_of": pd.Timestamp("2026-07-01"),   "date_intent": True}


def test_understand_nothing_found():
    understood = understand("What is the weather like in Malta?")
    assert understood == {"celex": None,   "article": None,
                          "as_of": None,   "date_intent": False}


# Determinism: the search has no randomness, so the same question always gives the same ranking.
def test_retrieve_determinism():
    question = "Which article of the AI Act deals with record-keeping?"
    np.testing.assert_array_equal(retrieve(question), retrieve(question))


# Trap 1 (recitals): the top hit for a question that names the AI Act is a binding provision of the AI Act.
def test_retrieve_top_is_binding():
    index = get_index()
    top = retrieve("Which article of the AI Act deals with record-keeping?")[0]
    assert index.P_celex[top] == config["ai_act"]
    assert index.P_bind[top]
