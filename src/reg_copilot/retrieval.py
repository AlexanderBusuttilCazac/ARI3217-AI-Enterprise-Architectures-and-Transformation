import re
from functools import lru_cache
from types import SimpleNamespace

import numpy as np
import pandas as pd
from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer

from reg_copilot import versions
from reg_copilot.config import config
from reg_copilot.data import load_tables


# Words dropped from questions and provisions before matching.
_STOP = set("the of a an and or to in on for by with which what does do is are from when as article act regulation directive this that it be its deals apply has have been since".split())


# Splits text into lower-case search terms (letters and digits, keeping "-" and "/" inside a term), 
#   without stop words.
def tok(s):
    return [w for w in re.findall(r"[a-z0-9]+(?:[-/][a-z0-9]+)*", s.lower()) if w not in _STOP]


# Orders provisions from the best score to the worst (stable, so ties keep their original order).
def rank(s):
    return np.argsort(-s, kind="stable")


# Builds the search indexes and the per-provision arrays once, on first use (not on import).
#   bm25_hd:   BM25 over heading + body (the default).     
#   bm25_body: BM25 over the body only (to show the golden set leaks its headings).
#   tfidf, M:  TF-IDF vectoriser and the provisions' matrix.
#   pid, P_celex, P_type, P_num, P_ver: the provision's id, act, type, number and text version, one 
#       entry per provision.
#   P_bind: is it binding.   
#   P_app: is it the act's own "entry into force" (application) article.   
#   WC: its word count.
@lru_cache(maxsize=None)
def get_index() -> SimpleNamespace:
    prov = load_tables().prov
    heading_and_text = prov.heading + " " + prov.text
    
    # sklearn's type hints say token_pattern must be a str, but it accepts None at runtime (and None is what stops its warning)
    tfidf = TfidfVectorizer(tokenizer=tok, lowercase=False, sublinear_tf=True, token_pattern=None).fit(heading_and_text)  # type: ignore
    pid, P_celex, P_type, P_num, P_ver = [
        prov[c].to_numpy(dtype=object)
        for c in ["provision_id", "celex", "provision_type", "provision_number", "text_version"]
    ]
    
    return SimpleNamespace(
        bm25_hd=BM25Okapi([tok(h + " " + t) for h, t in zip(prov.heading, prov.text)]),
        bm25_body=BM25Okapi([tok(t) for t in prov.text]),
        tfidf=tfidf,
        M=tfidf.transform(heading_and_text),
        pid=pid,        P_celex=P_celex,            P_type=P_type, 
        P_num=P_num,    P_ver=P_ver,
        P_bind=prov.binding.to_numpy(bool),
        P_app=prov.heading.str.lower().str.contains("entry into force").to_numpy(bool),
        WC=prov.word_count.to_numpy(),
    )


# Scores of every provision for a question, from BM25 over heading + body, BM25 over body only, and 
#   TF-IDF cosine.
@lru_cache(maxsize=None)
def s_hd(q):
    return get_index().bm25_hd.get_scores(tok(q))


@lru_cache(maxsize=None)
def s_body(q):
    return get_index().bm25_body.get_scores(tok(q))


@lru_cache(maxsize=None)
def s_tfidf(q):
    ix = get_index()
    return (ix.M @ ix.tfidf.transform([q]).T).toarray().ravel()


# The names a question can use for each act, as (name, celex) pairs, longest first
#   so that "data governance act" is tried before "data act".
@lru_cache(maxsize=None)
def aliases():
    acts = load_tables().acts
    alias = {r.celex: [r.short_title.lower(), f"{r.year}/{r.act_number}"] for r in acts.itertuples()} # type: ignore
    extra_names = {"32016R0679": ["general data protection regulation"],
                   "32022R2065": ["dsa"],   "32022R1925": ["dma"],
                   "32024R2847": ["cra"],   "32022L2555": ["nis2"],
                   "32024R1689": ["artificial intelligence act"],
                   "32024L2853": ["product liability directive"],
                   "32002L0058": ["eprivacy"]}
    for c, extra in extra_names.items():
        alias[c] += extra
    return sorted(((a, c) for c, al in alias.items() for a in al), key=lambda x: -len(x[0]))


# Reciprocal rank fusion: merges several rankings into one, rewarding provisions that rank high in 
#   any of them.
def rrf(*rankings, k=60):
    s = {}
    for ranking in rankings:
        for r_, i in enumerate(ranking[:100], start=1):
            s[i] = s.get(i, 0) + 1 / (k + r_)
    return np.array(sorted(s, key=s.__getitem__, reverse=True))


# Query understanding: the act, an article reference, an as-of date, and whether the question asks 
#   "from when".
def understand(q):
    ql = q.lower()
    celex = next((c for a, c in aliases() if re.search(rf"(?<![\w/]){re.escape(a)}(?![\w/])", ql)), None) # type: ignore
    art = re.search(r"\barticle (\d+[a-z]?)\b", ql)
    m = re.search(r"as of (\d{1,2} \w+ \d{4})", q, re.I)
    return {"celex": celex,
            "article": art.group(1) if art else None,
            "as_of": pd.Timestamp(m.group(1)) if m else None,
            "date_intent": bool(re.search(r"from when|apply|applies|applicable", ql))}


# For a date, one true/false per provision: is its text version the one in force on that date? 
#   (cached per date)
_mask = {}


def in_force_mask(d):
    if d not in _mask:
        ver_valid = versions.state().ver_valid
        ix = get_index()
        _mask[d] = np.array([
            (ver_valid[(c, v)][0] <= d) and (pd.isna(ver_valid[(c, v)][1]) or ver_valid[(c, v)][1] > d)
            for c, v in zip(ix.P_celex, ix.P_ver)
        ])
    return _mask[d]


# BM25 plus filters expressed as boosts (as in task 04). 
#   as_of=True is the graph filter: only the text version in force on the as-of date.
#   act: boost the named act.  binding: push recitals down.  
#   as_of: push versions not in force down (today's version if the question has no date).
#   date:  the as-of date given apart from the question (the API's field). It wins over a date written
#          in the question, so the question text is read exactly as in the evaluation.
#   routing: boost the named article, or the act's "entry into force" article for "from when"
#            questions.
def retrieve(q, act=True, binding=True, routing=True, as_of=True, index="hd", date=None):
    ix = get_index()
    u = understand(q)
    s = (s_hd(q) if index == "hd" else s_body(q)).astype(float)
    if act and u["celex"]:
        s = np.where(ix.P_celex == u["celex"], s + 1000, s)
    if binding:
        s = np.where(ix.P_bind, s, s - 2000)
    if as_of:
        s = np.where(in_force_mask(date or u["as_of"] or pd.Timestamp(config["snapshot"])), s, s - 3000)
    if routing and u["celex"] and u["date_intent"]:
        s = np.where((ix.P_celex == u["celex"]) & ix.P_app, s + 500, s)
    elif routing and u["celex"] and u["article"]:
        s = np.where((ix.P_celex == u["celex"]) & (ix.P_num == u["article"]) & (ix.P_type == "article"), s + 500, s)
    return rank(s)


# The seven retrievers the notebook compares, each from plain BM25 up to the full pipeline.
RETRIEVERS = {
    "BM25": lambda q: rank(s_hd(q)),
    "TF-IDF cosine": lambda q: rank(s_tfidf(q)),
    "hybrid (RRF of BM25 + TF-IDF)": lambda q: rrf(rank(s_hd(q)), rank(s_tfidf(q))),
    "BM25 + act filter": lambda q: retrieve(q, binding=False, routing=False, as_of=False),
    "BM25 + act + binding only": lambda q: retrieve(q, routing=False, as_of=False),
    "… + article/date routing": lambda q: retrieve(q, as_of=False),
    "… + as-of version (graph filter)": lambda q: retrieve(q),
}