from datetime import date

import pandas as pd

from reg_copilot.api import Question, ask_question, serve
from reg_copilot.config import config
from reg_copilot.evaluation import golden_set
from reg_copilot.retrieval import get_index, retrieve


# The API loads its model in the background when it starts; here it is loaded directly, from the pinned data.
def setup_module():
    serve("local")


# Training and serving read a question the same way: /ask returns the same top provisions as the evaluation's retrieve(question),
#   for every golden question. The date is the one the evaluation uses: the question's own, or the snapshot if it has none.
def test_same_preprocessing():
    pid = get_index().pid
    k = config["k"]
    for g in golden_set().itertuples():
        as_of = g.as_of if g.family == "as-of date" else pd.Timestamp(config["snapshot"])
        answer = ask_question(Question(question=g.question, as_of=as_of.date()))
        assert [a["provision_id"] for a in answer["articles"]] == list(pid[retrieve(g.question)[:k]]), g.question


# The as-of field wins over a date written in the question: the same question with two as-of dates gives two text versions.
def test_field_wins():
    q = "As of 1 February 2025, from when does Article 6 of the AI Act apply?"
    old = ask_question(Question(question=q, as_of=date(2025, 2, 1)))
    new = ask_question(Question(question=q, as_of=date(2026, 11, 18)))
    assert old["text_version"] == "as_published" == old["articles"][0]["provision_id"].split("|")[1]
    assert new["text_version"] == "consolidated" == new["articles"][0]["provision_id"].split("|")[1]
