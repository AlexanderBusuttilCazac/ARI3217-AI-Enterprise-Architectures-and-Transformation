import pandas as pd
from hypothesis import given, settings
from hypothesis import strategies as st

from reg_copilot.config import config
from reg_copilot.evaluation import golden_set
from reg_copilot.retrieval import get_index, in_force_mask, retrieve

# Property-based tests (Session 05): rules that must hold for every input, not for a few examples. Hypothesis tries
#   hundreds of inputs looking for one that breaks a rule. Both rules are facts about the law, not about the data.

K = config["k"]
QUESTIONS = list(golden_set().question)
# Any day the copilot may be asked about: the notebook's timeline, from the AI Act's entry into force to the end of 2028.
DATES = st.dates(min_value=pd.Timestamp(config["timeline_start"]).date(), max_value=pd.Timestamp(config["timeline_end"]).date())


# Whatever is typed, the copilot never cites a recital: recitals do not bind (Trap 1).
@settings(max_examples=200, deadline=None)
@given(question=st.text(max_size=200))
def test_never_cites_a_recital(question):
    ix = get_index()
    assert all(ix.P_bind[i] for i in retrieve(question)[:K])


# On any as-of date, every provision cited is from the text version in force on that date (Trap 2).
@settings(max_examples=200, deadline=None)
@given(question=st.sampled_from(QUESTIONS), day=DATES)
def test_cites_only_text_in_force(question, day):
    d = pd.Timestamp(day)
    in_force = in_force_mask(d)
    assert all(in_force[i] for i in retrieve(question, date=d)[:K])
