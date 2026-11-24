import pandas as pd

from reg_copilot.obligations import extract_obligations, obligation_table, split_into_clauses


# Value test: the actor that is the subject of "shall" gets the clause.
def test_extract_obligations_value():
    clause = "Deployers shall ensure human oversight of the system."
    assert extract_obligations(clause) == {"deployer": [clause]}


# Strict needs the actor to be the subject of the modal verb; the naive version accepts an actor anywhere in the clause.
def test_extract_strict_vs_naive():
    clause = "The authority shall supervise the deployer."
    assert extract_obligations(clause, strict=True) == {}
    assert extract_obligations(clause, strict=False) == {"deployer": [clause]}


# No "shall", no obligation, however many actors the clause names.
def test_extract_needs_modal():
    assert extract_obligations("Deployers should take care when they use the system.") == {}


# "Providers of general-purpose AI models" is its own actor and must not also count as plain "providers".
def test_extract_gpai_precedence():
    found = extract_obligations("Providers of general-purpose AI models shall document the model.")
    assert list(found) == ["gpai_provider"]


# Clauses are cut after ".", ";" and ":", and fragments of 15 characters or fewer are dropped.
def test_split_clauses_value():
    text = "A short one. This sentence is clearly long enough to keep; so is this second one."
    assert split_into_clauses(text) == ["This sentence is clearly long enough to keep;", "so is this second one."]


# One row per (provision, actor): p1 has two actors, p2 one, and the recital p3 none.
def test_obligation_table_value(sample_provisions):
    table = obligation_table(sample_provisions)
    assert set(zip(table.pid, table.actor)) == {("p1", "deployer"), ("p1", "provider"), ("p2", "importer")}
    assert (table.n == 1).all()


# Side-effect test: building the table must not change the provisions it reads.
def test_obligation_table_does_not_modify_input(sample_provisions):
    original = sample_provisions.copy()
    obligation_table(sample_provisions)
    pd.testing.assert_frame_equal(sample_provisions, original)
