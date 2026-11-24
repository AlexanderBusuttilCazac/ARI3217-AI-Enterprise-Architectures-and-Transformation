import re
from functools import lru_cache

import pandas as pd

from reg_copilot.config import config
from reg_copilot.data import load_tables

# The actors an obligation can bind: (name, regex for how the text refers to them).
#   Order matters: the more specific "providers of general-purpose AI models" must come before 
#   plain "providers", because extract_obligations removes each matched actor from the clause 
#   before trying the next one.
_ACTORS = [
        ("gpai_provider", r"providers? of general-purpose AI models?"), 
        ("authorised_representative", r"authorised representatives?"),
        ("notified_body", r"notified bod(?:y|ies)"), 
        ("deployer", r"deployers?"),            ("importer", r"importers?"),
        ("distributor", r"distributors?"),      ("provider", r"providers?")
]


# Splits a provision's text into clauses: cuts after each ".", ";" or ":" that is followed by 
#   whitespace, then drops pieces of 15 characters or fewer (stray fragments).
def split_into_clauses(text):
    return [c for c in re.split(r"(?<=[.;:])\s+", text) if len(c) > 15]


# Clauses in which an actor is the subject of the modal verb. strict=False is the naive 
#   version: any actor anywhere near any modal.
def extract_obligations(text, modal=r"shall", strict=True):
    found = {}
    
    for c in split_into_clauses(text):
        if not re.search(rf"\b(?:{modal})\b", c):
            continue
        rest = c
        
        for actor, pat in _ACTORS:
            rx = rf"\b{pat}\b[^,;:.]{{0,80}}?\b(?:{modal})\b" if strict else rf"\b{pat}\b"
            
            if re.search(rx, rest, re.I):
                found.setdefault(actor, []).append(c)
                # "providers of GPAI models" must not also count as "providers"
                rest = re.sub(rf"\b{pat}\b", " ", rest, flags=re.I)
                
    return found

# Applies extract_obligations to every provision in `rows` and returns one row per (provision, 
#   actor): pid, version, type, num, heading, chapter, section, actor, n (number of clauses) and 
#   example (first clause, cut to 150 characters).
# Extra keyword arguments (modal, strict) go straight to extract_obligations.
def obligation_table(rows, **kw):
    out = []
    for r in rows.itertuples():
        for actor, cl in extract_obligations(r.text, **kw).items():
            out.append({"pid": r.provision_id,      "version": r.text_version,
                        "type": r.provision_type,   "num": r.provision_number,
                        "heading": r.heading,       "chapter": r.chapter,
                        "section": r.section,       "actor": actor,
                        "n": len(cl),               "example": cl[0][:150]})
    return pd.DataFrame(out)


# The obligations in the graph: strict extraction ("shall", actor as subject) over the binding AI 
#   Act provisions, in both text versions.
@lru_cache(maxsize=None)
def ai_act_obligations() -> pd.DataFrame:
    prov = load_tables().prov
    return obligation_table(prov[(prov.celex == config["ai_act"]) & prov.binding])
