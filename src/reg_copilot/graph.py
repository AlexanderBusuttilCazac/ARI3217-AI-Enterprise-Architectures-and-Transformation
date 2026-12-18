from functools import lru_cache

import pyshacl
import pandas as pd
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import RDF, XSD

from reg_copilot import versions
from reg_copilot.amendments import omnibus_points
from reg_copilot.config import config
from reg_copilot.data import load_tables
from reg_copilot.obligations import ai_act_obligations
from reg_copilot.versions import applies_from


_REG = Namespace("https://example.org/ari3217/reg#")
_ID = Namespace("https://example.org/ari3217/id/")


def act_uri(c):
    return _ID[f"act/{c}"]

def ver_uri(c, v):
    return _ID[f"version/{c}/{v}"]

def prov_uri(p):
    return _ID["prov/" + p.replace("|", "/")]

def work_uri(c, t, n):
    return _ID[f"work/{c}/{t}/{n}"]

# Maps a provision's type (the provision_type column) to its class in the graph's vocabulary.
_TYPE_CLASS = {"article": _REG.Article,   "recital": _REG.Recital,
               "annex": _REG.Annex}


# Wraps a date (a Timestamp or a date string) as an RDF literal of type xsd:date, for the graph.
def rdf_date(value):
    return Literal(pd.Timestamp(value).date(), datatype=XSD.date)


def build_kg(obligations: pd.DataFrame) -> Graph:
    t = load_tables()
    acts, amend, prov = t.acts, t.amend, t.prov
    s = versions.state()
    ver, ver_valid, rule_date = s.ver, s.ver_valid, s.rule_date
    points = omnibus_points()  # the AI Act provisions the Omnibus amends, parsed from its own instructions
    # the acts in the dataset that amend another act (used to flag each act as amending act or not)
    amending_in_dataset = set(amend[amend.amending_act_in_dataset].amending_celex)

    g = Graph()
    g.bind("reg", _REG)
    g.bind("id", _ID)

    for r in acts.itertuples():
        a = act_uri(r.celex)
        
        for p_, o_ in [(RDF.type, _REG.Act), 
                       (_REG.shortTitle, Literal(r.short_title)), 
                       (_REG.celex, Literal(r.celex)),
                       (_REG.publishedOn, rdf_date(r.oj_publication_date)),
                       (_REG.inDataset, Literal(True)), 
                       (_REG.isAmendingAct, Literal(r.celex in amending_in_dataset))]:
            g.add((a, p_, o_))

    for r in amend.itertuples():
        # act-level amendment edges, including amending acts outside the dataset
        a = act_uri(r.amending_celex)
        
        if r.amending_celex not in set(acts.celex):
            for p_, o_ in [(RDF.type, _REG.Act), 
                           (_REG.inDataset, Literal(False)), 
                           (_REG.celex, Literal(r.amending_celex)),
                           (_REG.publishedOn, rdf_date(r.amending_oj_publication_date)), 
                           (_REG.isAmendingAct, Literal(True))]:
                g.add((a, p_, o_))
                
        g.add((a, _REG.amendsAct, act_uri(r.amended_celex)))

    for r in ver.itertuples():
        v = ver_uri(r.celex, r.text_version)
        
        for p_, o_ in [(RDF.type, _REG.TextVersion), 
                       (_REG.ofAct, act_uri(r.celex)), 
                       (_REG.versionLabel, Literal(r.text_version)), 
                       (_REG.validFrom, rdf_date(r.valid_from))]:
            g.add((v, p_, o_))
            
        if pd.notna(r.valid_to):
            g.add((v, _REG.validTo, rdf_date(r.valid_to)))

    for r in prov.itertuples():
        p = prov_uri(r.provision_id)
        
        for p_, o_ in [(RDF.type, _REG.Provision), 
                       (RDF.type, _TYPE_CLASS[str(r.provision_type)]),  
                       (_REG.provisionType, Literal(r.provision_type)),
                       (_REG.number, Literal(r.provision_number)), 
                       (_REG.partOf, act_uri(r.celex)), 
                       (_REG.inVersion, ver_uri(r.celex, r.text_version)),
                       (_REG.expresses, work_uri(r.celex, r.provision_type, r.provision_number))]:
            g.add((p, p_, o_))

        for p_, val in [(_REG.heading, r.heading), 
                        (_REG.chapter, r.chapter), 
                        (_REG.section, r.section)]:
            if val: 
                g.add((p, p_, Literal(val)))

        if r.celex == config["ai_act"] and r.binding:
            # date of application, per tier where the Act distinguishes
            for t in (["annex_iii", "annex_i"] if (r.chapter == "III" and r.section in versions.HIGH_RISK_CORE_SECTIONS) else ["any"]):
                rule_result = applies_from(r, t, r.text_version)
                assert rule_result is not None, f"no application rule matches {r.provision_id} (tier {t})"
                
                d, did = rule_result
                ap = _ID[f"applicability/{str(r.provision_id).replace('|', '/')}/{t}"]
                
                for p_, o_ in [(RDF.type, _REG.Applicability), 
                               (_REG.of, p), 
                               (_REG.tier, Literal(t)), 
                               (_REG.appliesFrom, rdf_date(d)), 
                               (_REG.rule, Literal(did))]:
                    g.add((ap, p_, o_))

            if r.provision_type == "article" and r.provision_number == "5" and r.text_version == "consolidated":
                ap = _ID[f"applicability/{str(r.provision_id).replace('|', '/')}/paragraphs"]
                
                for p_, o_ in [(RDF.type, _REG.Applicability), 
                               (_REG.of, p),
                               (_REG.tier, Literal("any")), 
                               (_REG.appliesFrom, rdf_date(rule_date["32024R1689|10"])),
                               (_REG.rule, Literal("32024R1689|10")), 
                               (_REG.paragraphs, Literal("5(1)(ba),(bb); 5(1a),(1b)"))]:
                    g.add((ap, p_, o_))

    for r in points.itertuples():
        # provision-level amendment edges, from the amending act's own instructions
        t, n = ("article" if r.target.startswith("Article") else "annex"), r.target.split()[1] # type: ignore
        am = _ID[f"amendment/{config['omnibus']}/{r.point}/{n}"]
        
        for p_, o_ in [(RDF.type, _REG.Amendment), 
                       (_REG.amendingAct, act_uri(config["omnibus"])), 
                       (_REG.target, work_uri(config["ai_act"], t, n)),
                       (_REG.action, Literal(r.action)), 
                       (_REG.point, Literal(int(r.point))), # type: ignore
                       (_REG.effectiveFrom, rdf_date(ver_valid[(config["ai_act"], "consolidated")][0]))]:
            g.add((am, p_, o_))

    for i, r in enumerate(obligations.itertuples()):
        o = _ID[f"obligation/{i}"]
        
        for p_, o_ in [(RDF.type, _REG.Obligation), 
                       (_REG.statedIn, prov_uri(r.pid)), 
                       (_REG.bearer, _ID[f"actor/{r.actor}"]), 
                       (_REG.statements, Literal(int(r.n)))]: # type: ignore
            g.add((o, p_, o_))
            
        g.add((_ID[f"actor/{r.actor}"], RDF.type, _REG.Actor))

    return g


# The six SHACL shapes, in Turtle: the data contract the graph must meet (cardinalities, dates only 
#   on binding provisions, obligations only in binding provisions of non-amending acts, a date on 
#   every binding AI Act provision).
_SHAPES = """
@prefix sh:  <http://www.w3.org/ns/shacl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix reg: <https://example.org/ari3217/reg#> .

# How to read a shape: sh:path names the property being checked, sh:minCount / sh:maxCount say how many values it
#   must have, sh:class / sh:datatype say what kind of value it is, and sh:in lists the values that are allowed.

# A provision belongs to one act and one text version, and has a number and a type.
reg:ProvisionShape a sh:NodeShape ; sh:targetClass reg:Provision ;
  sh:property [ sh:path reg:partOf ; sh:class reg:Act ; sh:minCount 1 ; sh:maxCount 1 ] ;
  sh:property [ sh:path reg:inVersion ; sh:class reg:TextVersion ; sh:minCount 1 ; sh:maxCount 1 ] ;
  sh:property [ sh:path reg:number ; sh:datatype xsd:string ; sh:minCount 1 ; sh:maxCount 1 ] ;
  sh:property [ sh:path reg:provisionType ; sh:in ( "article" "recital" "annex" ) ; sh:minCount 1 ; sh:maxCount 1 ] .

# A text version has a start date and belongs to one act.
reg:VersionShape a sh:NodeShape ; sh:targetClass reg:TextVersion ;
  sh:property [ sh:path reg:validFrom ; sh:datatype xsd:date ; sh:minCount 1 ; sh:maxCount 1 ] ;
  sh:property [ sh:path reg:ofAct ; sh:class reg:Act ; sh:minCount 1 ; sh:maxCount 1 ] .

# A date of application has a date and a tier, and belongs to an article or an annex, never to a recital.
reg:ApplicabilityShape a sh:NodeShape ; sh:targetClass reg:Applicability ;
  sh:property [ sh:path reg:appliesFrom ; sh:datatype xsd:date ; sh:minCount 1 ; sh:maxCount 1 ] ;
  sh:property [ sh:path reg:tier ; sh:in ( "any" "annex_iii" "annex_i" ) ; sh:minCount 1 ] ;
  sh:property [ sh:path ( reg:of reg:provisionType ) ; sh:in ( "article" "annex" ) ;
                sh:message "a recital has no date of application" ] .

# An amendment names the amending act, the date it takes effect and what it does.
reg:AmendmentShape a sh:NodeShape ; sh:targetClass reg:Amendment ;
  sh:property [ sh:path reg:amendingAct ; sh:class reg:Act ; sh:minCount 1 ] ;
  sh:property [ sh:path reg:effectiveFrom ; sh:datatype xsd:date ; sh:minCount 1 ] ;
  sh:property [ sh:path reg:action ; sh:in ( "amended" "replaced" "inserted" ) ; sh:minCount 1 ] .

# An obligation has a bearer and is stated in exactly one provision. That provision must be an article or an annex
#   (recitals are not binding), and must not belong to an amending act.
reg:ObligationShape a sh:NodeShape ; sh:targetClass reg:Obligation ;
  sh:property [ sh:path reg:bearer ; sh:class reg:Actor ; sh:minCount 1 ] ;
  sh:property [ sh:path reg:statedIn ; sh:minCount 1 ; sh:maxCount 1 ] ;
  sh:property [ sh:path ( reg:statedIn reg:provisionType ) ; sh:in ( "article" "annex" ) ;
                sh:message "obligation stated in a recital: recitals are not binding" ] ;
  sh:property [ sh:path ( reg:statedIn reg:partOf reg:isAmendingAct ) ; sh:hasValue false ;
                sh:message "obligation read from an amending act's instructions" ] .

# Every binding provision (article or annex) of the AI Act must have a date of application.
reg:AIActDatesShape a sh:NodeShape ; sh:targetNode <https://example.org/ari3217/id/act/32024R1689> ;
  sh:sparql [ sh:message "binding AI Act provision without a date of application" ;
    sh:select \"\"\"PREFIX reg: <https://example.org/ari3217/reg#>
      SELECT $this ?value WHERE { ?value reg:partOf $this ; reg:provisionType ?t . FILTER(?t IN ("article", "annex"))
        FILTER NOT EXISTS { ?ap reg:of ?value } }\"\"\" ] .
"""

_SHAPES_GRAPH = Graph().parse(data=_SHAPES, format="turtle")


def shacl_report(g):
    conforms, rg, _ = pyshacl.validate(g, shacl_graph=_SHAPES_GRAPH, inference="none", advanced=True)
    q = rg.query("PREFIX sh: <http://www.w3.org/ns/shacl#> SELECT ?m (COUNT(*) AS ?n) WHERE { ?r a sh:ValidationResult ; sh:resultMessage ?m } GROUP BY ?m") # type: ignore
    return conforms, {str(m): int(n) for m, n in q} # type: ignore


# The graph the copilot answers from: built once from the strict AI Act obligations, then reused.
@lru_cache(maxsize=None)
def knowledge_graph() -> Graph:
    return build_kg(ai_act_obligations())


# Prefixes put in front of every query, so queries can write reg:... and xsd:... (the reg base is 
#   the one in _REG).
_PFX = f"PREFIX reg: <{_REG}> PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>\n"


# Runs a SPARQL query on the knowledge graph. Each $name in the query is replaced by the matching   
#   keyword argument.
def sparql(q, **kw):
    for k_, v_ in kw.items():
        q = q.replace("$" + k_, str(v_))
    res = knowledge_graph().query(_PFX + q)

    return pd.DataFrame([[x.toPython() if x is not None else None for x in row] for row in res], columns=[str(v) for v in res.vars])  # type: ignore

# Runs an ASK query (a yes/no question) on the knowledge graph and returns True or False.
def ask(q):
    return bool(knowledge_graph().query(_PFX + q).askAnswer)  # type: ignore


# The graph address of an item, as it must be written inside a SPARQL query: IRI("actor", 
#   "deployer") is <https://example.org/ari3217/id/actor/deployer>. Kinds used: act, version, prov, 
#   work, actor.
def IRI(kind, *parts):
    return f"<{_ID}{kind}/{'/'.join(parts)}>"


# A piece of SPARQL that keeps only the provisions (?p) whose text version was in force on $asof.
IN_FORCE = (
    "?p reg:inVersion ?v . "                      # ?v: the text version this provision belongs to
    "?v reg:validFrom ?vf . "                     # ?vf: the day that version started to apply
    "OPTIONAL { ?v reg:validTo ?vt }\n  "         # ?vt: the day it was replaced (missing if it 
                                                  #      still applies)
    'FILTER(?vf <= "$asof"^^xsd:date && '         # keep it if it had started by the as-of date, and
    '(!BOUND(?vt) || ?vt > "$asof"^^xsd:date))'   #      it has no end date or ends after the as-of 
                                                  #      date
)
