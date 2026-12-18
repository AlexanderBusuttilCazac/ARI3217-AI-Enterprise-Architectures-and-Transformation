# S4

from functools import lru_cache
from types import SimpleNamespace

import numpy as np
import pandas as pd

from reg_copilot.amendments import omnibus_points
from reg_copilot.config import config
from reg_copilot.data import load_tables
from reg_copilot.retrieval import RETRIEVERS, get_index
from reg_copilot.versions import HIGH_RISK_CORE_SECTIONS, applies_from, version_in_force


# Lower-cases the first letter of a heading so it reads naturally inside a question, unless the 
# 	heading starts with an acronym or capitalised name (its first two letters are upper case).
def phrase(heading):
    return heading if heading[:2].isupper() else heading[0].lower() + heading[1:]


# Builds one article-lookup question from a row of the articles-with-headings table (columns used: 
# 	celex, heading, h, boilerplate, provision_number). "relevant" holds every provision of that act 
# 	with the same heading (all text versions), so any of them counts as a hit.
def lookup_q(r):
    t = load_tables()
    prov, short = t.prov, t.short
    rel = set(prov[(prov.celex == r.celex) & (prov.provision_type == "article") & (prov.heading.str.lower() == r.h)].provision_id)
    
    return {"family": "boilerplate lookup" if r.boilerplate else "article lookup",
            "question": f"Which article of the {short[r.celex]} deals with {phrase(r.heading)}?",
            "relevant": rel,
            "answer": f"Article {r.provision_number}",
            "celex": r.celex}


def score(fn, questions, k=config["k"]):
    ix = get_index()
    rows = []
    for g in questions.itertuples():
        r = fn(g.question)
        hits = [ix.pid[i] in g.relevant for i in r[:k]]
        
        rows.append({"family": g.family,
                     "recall@1": hits[0], 
                     f"recall@{k}": any(hits), 
                     "MRR": next((1 / (j + 1) for j, h in enumerate(hits) if h), 0.0),
                     "top-1 is a recital": ix.P_type[r[0]] == "recital",
                     f"distinct articles in top-{k}": len({(ix.P_celex[i], ix.P_type[i], ix.P_num[i]) for i in r[:k]})})
    return pd.DataFrame(rows).groupby("family").mean()


_TIER_PHRASE = {"any": "",
                "annex_iii": " to high-risk AI systems listed in Annex III",
                "annex_i": " to high-risk AI systems covered by Annex I product legislation"}


# The lookup and as-of golden questions (272): sampled article lookups, every boilerplate heading, 
#   and as-of date questions for the AI Act. Same code and seed as the notebook. Treat the result 
#   as read-only.
@lru_cache(maxsize=None)
def golden_set() -> pd.DataFrame:
    prov = load_tables().prov
    ai_act = config["ai_act"]

    latest = prov.sort_values("text_version").drop_duplicates(["celex", "provision_type", "provision_number"], keep="last")
    arts = latest[(latest.provision_type == "article") & (latest.heading != "")].copy()
    arts["h"] = arts.heading.str.lower()
    arts["boilerplate"] = arts.h.map(arts.groupby("h").celex.nunique()) >= 3        # headings shared by three or more acts

    gold = [lookup_q(r) for _, g in arts.groupby("celex") for r in g.sample(min(config["n_lookup_per_act"], len(g)), random_state=config["seed"]).itertuples()]
    seen = {g["question"] for g in gold}
    gold += [q for q in (lookup_q(r) for r in arts[arts.boilerplate].itertuples()) if q["question"] not in seen]

    date_q = []
    for d in [pd.Timestamp(x) for x in config["as_of_dates"]]:
        v = version_in_force(ai_act, d)
        cand = prov[(prov.celex == ai_act) & (prov.provision_type == "article") & (prov.text_version == v) & ~prov.provision_number.isin(["5", "6", "113"])]

        items = []
        for r in cand.itertuples():
            for t in (["annex_iii", "annex_i"] if (r.chapter == "III" and r.section in HIGH_RISK_CORE_SECTIONS) else ["any"]):
                applies = applies_from(r, t, v)
                assert applies is not None, f"no application rule for Article {r.provision_number} (tier {t}, version {v})"
                items.append({"num": r.provision_number,   "heading": r.heading,
                              "tier": t,                   "date": applies[0],
                              "rule": applies[1]})

        pick = pd.DataFrame(items).sample(frac=1, random_state=config["seed"]).groupby(["rule", "date"]).head(config["n_date_per_rule"]).sort_values(["rule", "num"])
        date_q += [{"family": "as-of date",         "as_of": d, 
                    "version": v,                   "num": r.num, 
                    "tier": r.tier,                 "answer_date": r.date, 
                    "rule": r.rule,             
                    "question": f"As of {d.day} {d:%B %Y}, from when does Article {r.num} of the AI Act ({r.heading}) apply{_TIER_PHRASE[r.tier]}?",    # type: ignore
                    "relevant": {f"{ai_act}|{v}|article|113"}, 
                    "answer": f"{r.date.date()}",    # type: ignore
                    "celex": ai_act
                } for r in pick.itertuples()]

    return pd.concat([pd.DataFrame(gold), pd.DataFrame(date_q)], ignore_index=True)


# The amendment questions (133): one per binding AI Act provision, labelled by whether the Omnibus 
#   names it.
@lru_cache(maxsize=None)
def amendment_questions() -> pd.DataFrame:
    prov = load_tables().prov
    aib = prov[(prov.celex == config["ai_act"]) & prov.binding]
    works = aib.sort_values("text_version").drop_duplicates(["provision_type", "provision_number"], keep="last")
    parsed = set(omnibus_points().target)
    def lab(t, n):
        return f"{'Article' if t == 'article' else 'Annex'} {n}"

    return pd.DataFrame([{"family": "amendment",
                          "target": lab(r.provision_type, r.provision_number),
                          "label": lab(r.provision_type, r.provision_number) in parsed,
                          "question": f"Has {lab(r.provision_type, r.provision_number)} of the AI Act ({r.heading or 'annex'}) been amended since it was published, and by which act?"
                         }
                         for r in works.itertuples()])


# The notebook's scoreboard: the seven retrievers, from plain BM25 up to the full pipeline, scored 
#   on the golden set.
@lru_cache(maxsize=None)
def scoreboard() -> pd.DataFrame:
    gold = golden_set()
    return pd.concat({name: score(fn, gold) for name, fn in RETRIEVERS.items()}, names=["retriever", "family"])


# What one answer costs in euros, for a given number of context tokens (the prices and sizes are in 
#   config.yaml).
def eur(context_tokens):
    return ((context_tokens + config["prompt_overhead_tokens"]) / 1e6 * config["eur_per_m_input"]
            + config["answer_tokens"] / 1e6 * config["eur_per_m_output"])


# The operating point: recall@k and context size for k = 1..20 with the full pipeline, and the 
#   largest k whose 90th-percentile context fits the token budget, with whole provisions (k_full) 
#   or passages capped at passage_cap_words (k_cap). "cost" is the cost of one answer at k_cap.
@lru_cache(maxsize=None)
def operating_point() -> SimpleNamespace:
    ix = get_index()
    best = RETRIEVERS["… + as-of version (graph filter)"]
    gold = golden_set()
    lookups = gold[gold.family.isin(["article lookup", "boilerplate lookup"])]
    ranked = [best(q)[:20] for q in lookups.question]

    rows = []
    for k in range(1, 21):
        recall = np.mean([any(ix.pid[i] in rel for i in r[:k]) for r, rel in zip(ranked, lookups.relevant)])
        full = np.array([ix.WC[r[:k]].sum() for r in ranked]) * config["tokens_per_word"]
        cap = np.array([np.minimum(ix.WC[r[:k]], config["passage_cap_words"]).sum() for r in ranked]) * config["tokens_per_word"]
        rows.append({"k": k,   "recall@k": recall,
                     "p90 tokens · whole provisions": np.percentile(full, 90),
                     "p90 tokens · capped passages": np.percentile(cap, 90),
                     "mean tokens · capped passages": cap.mean()})
    op = pd.DataFrame(rows).set_index("k")

    budget = config["context_budget_tokens"]
    k_full = int(op[op["p90 tokens · whole provisions"] <= budget].index.max())
    k_cap = int(op[op["p90 tokens · capped passages"] <= budget].index.max())
    return SimpleNamespace(op=op,         k_full=k_full,
                           k_cap=k_cap,   cost=eur(op.loc[k_cap, "mean tokens · capped passages"]))