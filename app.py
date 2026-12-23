"""FastAPI app: a small JSON API over the company search."""

from collections import Counter
from pathlib import Path

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from search import MAX_QUERY_LENGTH, load_companies, search

PAGE_SIZE = 20
PUBLIC_DIR = Path(__file__).parent / "public"

# Loaded once, when the server starts.
COMPANIES = load_companies()
STATES = sorted({c["state"] for c in COMPANIES})
STATUSES = sorted({c["status"] for c in COMPANIES})
NAME_COUNTS = Counter(c["name"] for c in COMPANIES)

# What the page can tell the user when a query cannot be searched.
MESSAGES = {
    "too_short": "Type at least 2 characters.",
    "no_words": "Enter a company name or company number.",
    "too_general": "Add part of the company's name. Words like 'Private Limited' are not enough.",
}
NO_MATCH = "No company matches. Check the spelling, try fewer words or use the company number."
HIDDEN_BY_FILTERS = "No matches with these filters. Clear them to see more."

app = FastAPI(title="FileSure Company Search API")


@app.exception_handler(RequestValidationError)
def invalid_parameter(request: Request, exc: RequestValidationError):
    """Replace FastAPI's detailed error list with one readable sentence."""
    field = exc.errors()[0]["loc"][-1]
    return JSONResponse(status_code=422, content={"error": f"Invalid value for '{field}'."})


def error(message):
    return JSONResponse(status_code=422, content={"error": message})


def find_option(value, options):
    """'karnataka' -> 'Karnataka'. Empty means no filter; None means unknown."""
    value = value.strip().lower()
    if not value:
        return ""
    return next((o for o in options if o.lower() == value), None)


def to_json(match):
    c = match.company
    return {
        "company_number": c["company_number"],
        "name": c["name"],
        "old_name": c["old_name"] or None,
        "same_name_count": NAME_COUNTS[c["name"]],
        "state": c["state"],
        "incorporated": c["incorporated"],
        "status": c["status"],
        "paid_up_capital_inr": c["paid_up_capital_inr"],
        "matched_on": match.matched_on,
    }


@app.get("/api/health")
def health():
    return {"status": "ok", "companies": len(COMPANIES)}


@app.get("/api/filters")
def filters():
    return {"states": STATES, "statuses": STATUSES}


@app.get("/api/companies")
def companies(
    q: str = "",
    state: str = "",
    status: str = "",
    page: int = Query(1, ge=1),
):
    chosen_state = find_option(state, STATES)
    if chosen_state is None:
        return error("Unknown state. See /api/filters for the choices.")
    chosen_status = find_option(status, STATUSES)
    if chosen_status is None:
        return error("Unknown status. See /api/filters for the choices.")

    query = q.strip()
    result = search(COMPANIES, query, chosen_state, chosen_status)
    total = len(result.matches)

    message = MESSAGES.get(result.kind)
    if result.kind == "ok" and total == 0:
        message = HIDDEN_BY_FILTERS if result.hidden_by_filters else NO_MATCH

    start = (page - 1) * PAGE_SIZE
    return {
        "query": query[:MAX_QUERY_LENGTH],
        "query_shortened": len(query) > MAX_QUERY_LENGTH,
        "kind": result.kind,
        "message": message,
        "total": total,
        "hidden_by_filters": result.hidden_by_filters,
        "page": page,
        "has_more": start + PAGE_SIZE < total,
        "results": [to_json(m) for m in result.matches[start:start + PAGE_SIZE]],
    }


# The web page. Mounted last so the /api routes above take priority.
if PUBLIC_DIR.is_dir():
    app.mount("/", StaticFiles(directory=PUBLIC_DIR, html=True), name="page")