import re
from functools import lru_cache
from types import SimpleNamespace
import numpy as np
import pandas as pd

from reg_copilot.config import config
from reg_copilot.data import load_tables


# application rules: each curated row's scope (prose) translated into a selector over the act's 
# 	structure

# Chapter III sections 1-3 of the AI Act (classification, requirements, obligations of providers 
# 	and deployers): the high-risk core, whose date of application depends on the tier (Annex I or 
# 	Annex III).
HIGH_RISK_CORE_SECTIONS = {"1", "2", "3"}

def provision_number_to_int(n):
    return int(re.match(r"(\d+)", n).group(1)) if re.match(r"\d", n) else -1  # type: ignore

def _early_2025(a):
    return ((a["chapter"] == "III" and a["section"] == "4") or a["chapter"] in ("V", "VII", "XII") or a["num"] == "78") and a["num"] != "101"

_SELECT = {
    "32024R1689|3":  lambda a: a["chapter"] in ("I", "II"),
    "32024R1689|5":  _early_2025,
    "32024R1689|11": lambda a: a["chapter"] == "III" and a["section"] in HIGH_RISK_CORE_SECTIONS and a["tier"] == "annex_i",
    "32024R1689|8":  lambda a: True,
    "32024R1689|4":  lambda a: a["chapter"] in ("I", "II"),
    "32024R1689|6":  _early_2025,
    "32024R1689|7":  lambda a: a["type"] == "article" and 102 <= provision_number_to_int(a["num"]) <= 110,
    "32024R1689|12": lambda a: a["chapter"] == "III" and a["section"] in HIGH_RISK_CORE_SECTIONS and a["tier"] == "annex_iii",
    "32024R1689|13": lambda a: a["chapter"] == "III" and a["section"] in HIGH_RISK_CORE_SECTIONS and a["tier"] == "annex_i",
    "32024R1689|9":  lambda a: True,
}

_PARAGRAPH_RULES = {"32024R1689|10": "Article 5(1) points (ba), (bb) and 5(1a), (1b): stored as a second date on Article 5"}

_RULE_PRIORITY_BY_VERSION = {"as_published": ["32024R1689|3", "32024R1689|5", "32024R1689|11", "32024R1689|8"],          # most specific first
         "consolidated": ["32024R1689|7", "32024R1689|4", "32024R1689|6", "32024R1689|12", "32024R1689|13", "32024R1689|9"]}


# Builds the version table and the date rules once, on first use (not on import, so importing never 
#   loads data).
@lru_cache(maxsize=None)
def state() -> SimpleNamespace:
    t = load_tables()
    prov, acts, dates = t.prov, t.acts, t.dates

    # one row per (act, text version) with the interval in which that text was the law
    eif = acts.set_index("celex").first_entry_into_force_date
    
    ver = prov.groupby(["celex", "text_version"]).agg(consolidated_celex=("consolidated_celex", "first"), provisions=("provision_id", "size")).reset_index()
    ver["valid_from"] = [eif[c] if v == "as_published" else max(pd.Timestamp(cc[-8:]), eif[c])
                         for c, v, cc in zip(ver.celex, ver.text_version, ver.consolidated_celex)]
    ver = ver.sort_values(["celex", "valid_from", "text_version"])
    ver["valid_to"] = ver.groupby("celex").valid_from.shift(-1) # a version is superseded by the next one
    ver_valid = {(r.celex, r.text_version): (r.valid_from, r.valid_to) for r in ver.itertuples()}

    # the curated application dates of Article 113 (tests/test_versions.py checks that every one 
    #   has a selector and appears in its text)
    cur = dates[(dates.source == "art_113_curated") & (dates.date_type == "application")].copy()
    cur["version"] = np.where(cur.text_version == "as_published", "as_published", "consolidated")
    
    rule_date = cur.set_index("date_id").date

    ai_all = prov[prov.celex == config["ai_act"]].assign(vf=lambda d: d.text_version.map(lambda v: ver_valid[(config["ai_act"], v)][0]))
    first_seen = ai_all.groupby(["provision_type", "provision_number"]).vf.min()   # when the provision's text first entered the law
    ai_art = {(r.text_version, r.provision_number): r for r in prov[(prov.celex == config["ai_act"]) & (prov.provision_type == "article")].itertuples()}
    
    return SimpleNamespace(ver=ver,                 ver_valid=ver_valid,
                           cur=cur,                 rule_date=rule_date,
                           first_seen=first_seen,   ai_art=ai_art)


def version_in_force(celex, d):
    ver = state().ver
    v = ver[(ver.celex == celex) & (ver.valid_from <= d) & (ver.valid_to.isna() | (ver.valid_to > d))]
    return v.text_version.iloc[-1] if len(v) else None


def applies_from(row, tier, version):
    # Date from which a binding AI Act provision applies under `version`, for a system of `tier`; 
    #   never before the text existed.
    s = state()
    a = {"chapter": row.chapter,        "section": row.section,
         "num": row.provision_number,   "type": row.provision_type,
         "tier": tier}
    for did in _RULE_PRIORITY_BY_VERSION[version]:
        if _SELECT[did](a):
            return max(s.rule_date[did], s.first_seen[(row.provision_type, row.provision_number)]), did


def date_for(num, tier, version):
    r = state().ai_art.get((version, num))
    
    if r is None or version is None:
        return None
    
    result = applies_from(r, tier, version)
    assert result is not None
    return result[0]
