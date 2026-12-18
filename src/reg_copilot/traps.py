# S4

from functools import lru_cache

import pandas as pd

from reg_copilot.config import config
from reg_copilot.data import load_tables
from reg_copilot.evaluation import golden_set, score, scoreboard
from reg_copilot.graph import build_kg, knowledge_graph, shacl_report
from reg_copilot.obligations import obligation_table
from reg_copilot.retrieval import RETRIEVERS, get_index, retrieve
from reg_copilot.versions import date_for, state

# The SHACL messages, in the words the notebook uses for them.
SHORT = {"obligation stated in a recital: recitals are not binding":        "obligations in recitals",
         "obligation read from an amending act's instructions":               "obligations read from an amending act",
         "binding AI Act provision without a date of application":            "binding provisions without a date"}


# Naive against strict extraction, each checked against the SHACL shapes: the naive graph (any 
#   modal, every provision) fails, the strict one (shall, binding provisions) conforms. Same code 
#   as the notebook.
@lru_cache(maxsize=None)
def validation_table() -> pd.DataFrame:
    prov = load_tables().prov
    obl_naive = obligation_table(prov[prov.celex.isin([config["ai_act"], config["omnibus"]])], modal=r"shall|should|must", strict=False)
    reports = {"naive extraction (any modal, every provision)":    shacl_report(build_kg(obl_naive)),
               "strict extraction (shall, binding provisions)":    shacl_report(knowledge_graph())}
    return pd.DataFrame({name: {"conforms": ok, **{SHORT.get(m, m): n for m, n in v.items()}} for name, (ok, v) in reports.items()}).T.fillna(0)


# The as-of date questions answered four ways, from no dates at all up to the graph with the 
#   curated rules. Same code as the notebook (cell 26).
@lru_cache(maxsize=None)
def asof_results() -> pd.DataFrame:
    ix = get_index()
    ai_act = config["ai_act"]
    gold = golden_set()
    no_asof = RETRIEVERS["… + article/date routing"]

    rows = []
    for g in gold[gold.family == "as-of date"].itertuples():
        r = no_asof(g.question)
        v_plain = next((ix.P_ver[i] for i in r[:10] if ix.P_celex[i] == ai_act and ix.P_app[i]), None)   # the version of the first Art. 113 the retriever returns
        for method, v in [("current text only", "consolidated"), ("all versions, no as-of filter", v_plain), ("graph: version in force + curated rules", g.version)]:
            d = date_for(g.num, g.tier, v)
            rows.append({"as_of": g.as_of.date(),   "method": method, # type: ignore
                         "date correct": d == g.answer_date,
                         "applies-yet correct": d is not None and ((d <= g.as_of) == (g.answer_date <= g.as_of)),  # type: ignore
                         "citation in force": v == g.version})
        rows.append({"as_of": g.as_of.date(),   "method": "no dates at all ('the article says shall')", # type: ignore
                     "date correct": False,
                     "applies-yet correct": g.answer_date <= g.as_of,  # type: ignore
                     "citation in force": g.version == "consolidated"})
    return pd.DataFrame(rows)


# The four traps, each measured two ways: the naive way and the honest way. Same code as the 
#   notebook (cell 36).
@lru_cache(maxsize=None)
def trap_table() -> pd.DataFrame:
    dates = load_tables().dates
    gold = golden_set()
    board = scoreboard()
    asof_res = asof_results()
    val = validation_table()
    k = config["k"]

    lookups = gold[gold.family.isin(["article lookup", "boilerplate lookup"])]
    def b(name, fam, col):
        return board.loc[(name, fam), col]
    leak = {"BM25, heading + text": score(lambda q: retrieve(q, as_of=True), lookups.assign(family="lookups")),
            "BM25, text only":      score(lambda q: retrieve(q, as_of=True, index="body"), lookups.assign(family="lookups"))}
    cellar_dates = set(dates[(dates.celex == config["ai_act"]) & (dates.source == "cellar_metadata")].date)
    needed = set(state().cur.date)
    pre = asof_res[asof_res.as_of < pd.Timestamp("2026-07-27").date()].groupby("method").mean(numeric_only=True)

    return pd.DataFrame([
        {"trap": "1 · recitals treated as binding",   "measure": "top-1 hit is a recital (article lookups)",
         "naive": b("BM25", "article lookup", "top-1 is a recital"),
         "honest": b("BM25 + act + binding only", "article lookup", "top-1 is a recital")},
        {"trap": "1 · recitals treated as binding",   "measure": "obligations the naive extractor reads from recitals",
         "naive": val.loc["naive extraction (any modal, every provision)", "obligations in recitals"],
         "honest": val.loc["strict extraction (shall, binding provisions)"].get("obligations in recitals", 0)},
        {"trap": "2 · ignoring application dates",    "measure": "date correct, as-of dates before the Omnibus",
         "naive": pre.loc["current text only", "date correct"],
         "honest": pre.loc["graph: version in force + curated rules", "date correct"]},
        {"trap": "2 · ignoring application dates",    "measure": "'applies yet?' correct, all as-of questions",
         "naive": asof_res[asof_res.method.str.startswith("no dates")]["applies-yet correct"].mean(),
         "honest": asof_res[asof_res.method.str.startswith("graph")]["applies-yet correct"].mean()},
        {"trap": "2 · ignoring application dates",    "measure": "curated dates missing from the cellar metadata",
         "naive": len(needed - cellar_dates),
         "honest": 0},
        {"trap": "3 · golden set leaks its generating field",   "measure": "recall@1, lookups (full pipeline)",
         "naive": leak["BM25, heading + text"].loc["lookups", "recall@1"],
         "honest": leak["BM25, text only"].loc["lookups", "recall@1"]},
        {"trap": "4 · duplicate provisions",          "measure": f"distinct articles in top-{k} (article lookups)",
         "naive": b("BM25", "article lookup", f"distinct articles in top-{k}"),
         "honest": b("… + as-of version (graph filter)", "article lookup", f"distinct articles in top-{k}")},
        {"trap": "4 · duplicate provisions",          "measure": "recall@1, boilerplate headings (no act filter → act filter)",
         "naive": b("BM25", "boilerplate lookup", "recall@1"),
         "honest": b("BM25 + act filter", "boilerplate lookup", "recall@1")},
    ]).set_index(["trap", "measure"])


# Not on the card: two different articles of one act share a heading (GDPR "Independence" is both
#   Article 52 and Article 69). New code, not from the notebook.
@lru_cache(maxsize=None)
def repeated_headings() -> pd.DataFrame:
    prov = load_tables().prov
    arts = prov[(prov.provision_type == "article") & (prov.heading != "")]
    repeated = arts[arts.duplicated(["celex", "text_version", "heading"], keep=False)]
    return (repeated.groupby(["act", "heading"]).provision_number
            .agg(lambda numbers: sorted(set(numbers))).reset_index(name="articles"))


# The lookup questions this makes ambiguous: more than one article number counts as a hit. "top-1" is
#   the full pipeline's first article, which the score credits even when it is not the stated answer.
@lru_cache(maxsize=None)
def ambiguous_lookups() -> pd.DataFrame:
    ix = get_index()
    gold = golden_set()
    best = RETRIEVERS["… + as-of version (graph filter)"]
    lookups = gold[gold.family.isin(["article lookup", "boilerplate lookup"])]
    def number(pid):
        return pid.split("|")[-1]

    rows = []
    for g in lookups.itertuples():
        accepted = sorted({number(p) for p in g.relevant})
        if len(accepted) > 1:
            top = ix.pid[best(g.question)[0]]
            rows.append({"question": g.question,   "family": g.family,
                         "answer": g.answer,       "accepted": accepted,
                         "top-1": f"Article {number(top)}",
                         "credited": top in g.relevant})
    return pd.DataFrame(rows)
