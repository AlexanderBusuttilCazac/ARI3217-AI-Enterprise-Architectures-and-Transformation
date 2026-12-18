import logging
import os
import threading
import time
from contextlib import asynccontextmanager
from datetime import date

import pandas as pd
from fastapi import FastAPI, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel

import reg_copilot.logger  # side effect: configures logging; must come before config
import reg_copilot.seed  # noqa: F401  side effect: seeds random and numpy (imports config)
from reg_copilot.config import config
from reg_copilot.data import load_tables
from reg_copilot.db import save_prediction
from reg_copilot.graph import IRI, knowledge_graph, sparql
from reg_copilot.metrics import INPUTS, LATENCY, PREDICTIONS
from reg_copilot.retrieval import get_index, retrieve, understand
from reg_copilot.versions import HIGH_RISK_CORE_SECTIONS, date_for, version_in_force

logger = logging.getLogger(__name__)

# S6. The code's version comes from pyproject.toml through `make build`; the model's version comes from the registry.
APP_VERSION = os.environ.get("APP_VERSION", "dev")
# Which model to serve: the registry alias by default, or "local" (the pinned data, no registry) for working offline.
MODEL_URI = os.environ.get("MODEL_URI", f"models:/{config['mlflow']['model_name']}@champion")

state = {"model": None, "model_version": None, "provisions": None}


# Loads the model named by uri and builds everything once. A registry alias is resolved to a version first, so we
#   know exactly what we serve; loading that version points the package at the raw files it carries.
def serve(uri):
    if uri == "local":
        model, version = None, f"local/v{config['kaggle_version']}"
    else:
        import mlflow   # only when serving from the registry
        mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", config["mlflow"]["tracking_uri"]))
        name, alias = uri.removeprefix("models:/").split("@")
        number = mlflow.MlflowClient().get_model_version_by_alias(name, alias).version
        model, version = mlflow.pyfunc.load_model(f"models:/{name}/{number}"), f"{name}/{number}"
    provisions = load_tables().prov
    get_index()
    knowledge_graph()
    state.update(model=model, provisions=provisions, model_version=version)   # the version last: it marks ready
    logger.info("Serving %s (from %s), app version %s: %d provisions indexed", version, uri, APP_VERSION, len(provisions))


# Runs in the background, so /health answers at once. Keeps trying until the registry answers.
def load_until_ready(uri, wait=5):
    while state["model_version"] is None:
        try:
            serve(uri)
        except Exception as err:
            logger.warning("No model loaded yet, retrying in %d s: %s", wait, err)
            time.sleep(wait)


@asynccontextmanager
async def lifespan(app):
    # Alive at once; ready only when a model is loaded. Until then /ready and /ask answer 503.
    threading.Thread(target=load_until_ready, args=(MODEL_URI,), daemon=True).start()
    yield


app = FastAPI(title="Regulatory obligations copilot", lifespan=lifespan)


class Question(BaseModel):
    question: str
    as_of: date  # mandatory: every answer states the date it is as of


# Who bears an obligation in one provision, and in how many clauses.
OBLIGATIONS_Q = """SELECT ?actor ?clauses WHERE {
  ?o a reg:Obligation ; reg:statedIn $prov ; reg:bearer ?actor ; reg:statements ?clauses }"""


# Liveness: is the process running?
@app.get("/health")
def health():
    return {"status": "ok"}


# Readiness: can it do useful work? Only once a model is loaded.
@app.get("/ready")
def ready(response: Response):
    if state["model_version"] is None:
        response.status_code = 503
        return {"ready": False, "model_version": None}
    return {"ready": True, "model_version": state["model_version"], "app_version": APP_VERSION}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


# The top-ranked provisions for the question, as of the given date. "applies_from" (from date_for)
#   and "obligations" (from the knowledge graph) are for one provision, named in "basis": the
#   article the question names (in the text version in force on the as-of date) or, if it names
#   none, the top-ranked provision.
@app.post("/ask")
def ask_question(body: Question):
    if state["model_version"] is None:
        raise HTTPException(status_code=503, detail="No model loaded")
    provisions = state["provisions"]
    with LATENCY.time():
        as_of = pd.Timestamp(body.as_of)

        # the question goes in as written, as in the evaluation; the as-of field is passed apart, and wins over any date written inside the question
        understood = understand(body.question)
        celex = understood["celex"] or config["ai_act"]
        version = version_in_force(celex, as_of)
        hits = provisions.iloc[retrieve(body.question, index=config["index"], date=as_of)[: config["k"]]]

        articles = [{"provision_id": r.provision_id,   "act": r.act,
                     "type": r.provision_type,         "number": r.provision_number,
                     "heading": r.heading,             "binding": bool(r.binding)
                    } for r in hits.itertuples()]

        basis = articles[0]["provision_id"]
        if understood["article"]:
            named = provisions[(provisions.celex == celex) & (provisions.provision_type == "article")
                               & (provisions.provision_number == understood["article"]) & (provisions.text_version == version)]
            if len(named):
                basis = named.provision_id.iloc[0]

        row = provisions[provisions.provision_id == basis].iloc[0]
        applies_from = {}
        if row.celex == config["ai_act"] and row.provision_type == "article":
            for tier in (["annex_iii", "annex_i"] if (row.chapter == "III" and row.section in HIGH_RISK_CORE_SECTIONS) else ["any"]):
                applies = date_for(row.provision_number, tier, row.text_version)
                assert applies is not None
                applies_from[tier] = str(applies.date())

        obligations = sparql(OBLIGATIONS_Q, prov=IRI("prov", *basis.split("|")))

        logger.info("as_of=%s top=%s basis=%s model=%s", body.as_of, articles[0]["provision_id"], basis, state["model_version"])
        save_prediction(body.question, body.as_of, version, basis, state["model_version"])

    PREDICTIONS.inc()
    INPUTS.observe(max(0, (as_of - pd.Timestamp(config["snapshot"])).days))

    return {
        "question": body.question,
        "as_of": str(body.as_of),
        "text_version": version,
        "articles": articles,
        "basis": basis,
        "applies_from": applies_from,
        "obligations": [{"actor": str(r.actor).rsplit("/", 1)[-1], "clauses": int(r.clauses)} for r in obligations.itertuples()], # type: ignore
        "model_version": state["model_version"],
    }
