from reg_copilot.config import config
from reg_copilot.graph import IN_FORCE, IRI, ask, sparql
from reg_copilot.versions import provision_number_to_int, version_in_force

# Which parts of the AI Act a system's classification brings into play (Art. 6, 50, 51-55).
#   A teaching reading, not legal advice: counsel owns this table.
TIER_SCOPE = {
    "annex_iii": lambda c, s: (c == "III" and s in {"1", "2", "3", "5"}) or (c == "IX" and s in {"1", "2"}),
    "annex_i":   lambda c, s: (c == "III" and s in {"1", "2", "3", "5"}) or (c == "IX" and s in {"1", "2"}),
    "transparency": lambda c, s: c == "IV",
    "gpai":      lambda c, s: c == "V" and s in {"2", "3"},
}

# The query behind the answer: the obligations of one actor, with their dates of application, under 
#   the text in force on $asof.
OBLIGATIONS_Q = """SELECT ?article ?heading ?chapter ?section ?tier ?applies_from ?rule ?clauses WHERE {
  ?o a reg:Obligation ; reg:bearer $actor ; reg:statedIn ?p ; reg:statements ?clauses .
  ?p reg:partOf $act ; reg:provisionType "article" ; reg:number ?article ; reg:heading ?heading . """ + IN_FORCE + """
  OPTIONAL { ?p reg:chapter ?chapter } OPTIONAL { ?p reg:section ?section }
  ?ap reg:of ?p ; reg:tier ?tier ; reg:appliesFrom ?applies_from ; reg:rule ?rule . FILTER NOT EXISTS { ?ap reg:paragraphs ?x } }"""


# The structured answer the copilot must give: {obligations[], articles[], applies_from}, every
#   field read from the KG.
def answer_system(system, as_of):
    df = sparql(OBLIGATIONS_Q, actor=IRI("actor", system["role"]), act=IRI("act", config["ai_act"]), asof=as_of.date())
    tier = system["tier"]
    keep = df.apply(lambda r: (r.article == "4" or TIER_SCOPE[tier](r.chapter or "", r.section or "")) and r.tier in ("any", tier), axis=1) if len(df) else []
    df = df[keep].sort_values(["applies_from", "article"], key=lambda s: s.map(provision_number_to_int) if s.name == "article" else s)
    obligations = [{"article": f"Article {r.article}",   "heading": r.heading,
                    "applies_from": str(r.applies_from),
                    "applies_now": r.applies_from <= as_of.date(),
                    "rule": r.rule
                   } for r in df.itertuples()]
    return {"system": system["name"],   "role": system["role"],
            "as_of": str(as_of.date()),
            "text_version": version_in_force(config["ai_act"], as_of),
            "obligations": obligations,
            "articles": [o["article"] for o in obligations],
            "applies_from": min((o["applies_from"] for o in obligations), default=None),
            "fully_applicable_from": max((o["applies_from"] for o in obligations), default=None)}


# Checks one generated claim against the KG: the cited provision exists in the text in force, binds,
#   names the actor, and carries the claimed date.
def verify_claim(c):
    kind = c.get("type", "article")
    rows_ = sparql("""SELECT ?p ?t WHERE { ?p reg:partOf $act ; reg:provisionType ?t ; reg:number "$num" . FILTER(?t = "$kind") """ + IN_FORCE + " }",
                   act=IRI("act", config["ai_act"]), num=c["number"], kind=kind, asof=c["as_of"])
    checks = {"in force on the as-of date": len(rows_) > 0}
    if checks["in force on the as-of date"]:
        checks["binding (not a recital)"] = rows_.t.iloc[0] in ("article", "annex")
    if checks.get("binding (not a recital)"):
        p = f"<{rows_.p.iloc[0]}>"
        checks["actor bears an obligation there"] = ask(f"ASK {{ ?o reg:statedIn {p} ; reg:bearer {IRI('actor', c['actor'])} }}")
        dd = sparql(f"SELECT ?d WHERE {{ ?ap reg:of {p} ; reg:tier ?t ; reg:appliesFrom ?d . FILTER(?t IN (\"any\", \"{c['tier']}\")) FILTER NOT EXISTS {{ ?ap reg:paragraphs ?x }} }}")
        checks["date matches the KG"] = str(dd.d.iloc[0]) == c["applies_from"] if len(dd) else False
    return {"claim": c["text"],
            "verdict": "supported" if all(checks.values()) and len(checks) == 4 else "REJECT",
            "failed": ", ".join(k for k, v in checks.items() if not v) or "—"}
