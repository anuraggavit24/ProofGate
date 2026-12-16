"""ProofGate web app: the entry point (`uvicorn main:app`).

The code lives in the `proofgate` package, one module per layer, lowest first:

    proofgate/core.py       configuration, the FastAPI app, database, sessions, CSRF check, page shell
    proofgate/pipeline.py   the gate: read, normalise, identify, check, decide (see ARCHITECTURE.md)
    proofgate/render.py     how a review is shown: findings, sections, statuses
    proofgate/routes/       pages and forms, one module per area (creator, review, brand, catalog, setup,
                            pdf_import, accounts, bulk, ai, proof, public)

A module only imports from modules above it in this list, so there are no import cycles. This file loads them
in that order and re-exports every name, so scripts and tests can keep using `main.q`, `main.analyze` and so on.
"""
import os
import sys

from proofgate import core, pipeline, render
from proofgate.routes import creator as routes_creator
from proofgate.routes import review as routes_review
from proofgate.routes import brand as routes_brand
from proofgate.routes import catalog as routes_catalog
from proofgate.routes import setup as routes_setup
from proofgate.routes import pdf_import as routes_pdf_import
from proofgate.routes import accounts as routes_accounts
from proofgate.routes import bulk as routes_bulk
from proofgate.routes import ai as routes_ai
from proofgate.routes import proof as routes_proof
from proofgate.routes import public as routes_public

LAYERS = (core, pipeline, render, routes_creator, routes_review, routes_brand, routes_catalog, routes_setup,
          routes_pdf_import, routes_accounts, routes_bulk, routes_ai, routes_proof, routes_public)
for _m in LAYERS:
    globals().update({k: v for k, v in vars(_m).items() if not k.startswith("__")})

app = core.app

if os.environ.get("SHOWCASE", "0") == "1":
    import showcase as SHOW
    SHOW.start(sys.modules[__name__])
