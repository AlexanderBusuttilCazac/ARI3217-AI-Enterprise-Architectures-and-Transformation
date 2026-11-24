import pandas as pd

from reg_copilot.config import config
from reg_copilot.data import load_tables
from reg_copilot.versions import _PARAGRAPH_RULES, _SELECT, date_for, state, version_in_force


# Every curated application date of Article 113 has a hand-written selector (or a paragraph rule), and nothing else does.
def test_curated_dates_have_selectors():
    curated_date_ids = set(state().cur.date_id)
    assert set(_SELECT) | set(_PARAGRAPH_RULES) == curated_date_ids, "a curated date row has no selector"


# Every curated date is written out in Article 113 of its own text version (e.g. "2 August 2026"),
#   so a curated date cannot drift away from the text of the law.
def test_curated_dates_in_article_113():
    provisions = load_tables().prov
    article_113_text = provisions[
        (provisions.celex == config["ai_act"]) & (provisions.provision_type == "article") & (provisions.provision_number == "113")
    ].set_index("text_version").text

    for row in state().cur.itertuples():
        date_as_written = f"{row.date.day} {row.date:%B %Y}"  # type: ignore
        assert date_as_written in article_113_text[row.version], row.date_id


# The as-published text is the law until the Digital Omnibus applies; the consolidated text after.
def test_version_in_force_value():
    assert version_in_force(config["ai_act"], pd.Timestamp("2025-03-01")) == "as_published"
    assert version_in_force(config["ai_act"], pd.Timestamp("2026-07-01")) == "as_published"
    assert version_in_force(config["ai_act"], pd.Timestamp("2026-10-13")) == "consolidated"


# Value test: Article 26 applies from 2 Aug 2026 to Annex III systems in the as-published text;
#   the Omnibus moves it to 2 Dec 2027 (Annex III) and 2 Aug 2028 (Annex I).
def test_date_for_value():
    assert date_for("26", "annex_iii", "as_published") == pd.Timestamp("2026-08-02")
    assert date_for("26", "annex_iii", "consolidated") == pd.Timestamp("2027-12-02")
    assert date_for("26", "annex_i", "consolidated") == pd.Timestamp("2028-08-02")


# A provision that does not exist has no date.
def test_date_for_unknown_is_none():
    assert date_for("999", "annex_iii", "as_published") is None
