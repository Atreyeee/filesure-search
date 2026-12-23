# FileSure Company Search

Search 600 made-up companies by name, old name or company number, even with
spelling mistakes.

**Progress:** search logic, API and web page are done. Deployment is next.

## Run it

Needs Python 3.9 or newer.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
uvicorn app:app --reload
```

Then open <http://127.0.0.1:8000/> for the search page, or
<http://127.0.0.1:8000/docs> to try every endpoint.

## Endpoints

| Endpoint | Returns |
|---|---|
| `GET /api/health` | Whether the server is running and how many companies are loaded |
| `GET /api/filters` | Available states and statuses |
| `GET /api/companies` | Search results, 20 per page |

`/api/companies` parameters, all optional:

| Parameter | Meaning |
|---|---|
| `q` | Name, old name or company number. Cut to 100 characters |
| `state` | A state from `/api/filters` (any letter case) |
| `status` | A status from `/api/filters` (any letter case) |
| `page` | 1 or higher |

Example: <http://127.0.0.1:8000/api/companies?q=kaveria+tradng&status=Active>

### Response

| Field | Meaning |
|---|---|
| `kind` | `ok`, `too_short`, `no_words` or `too_general` |
| `message` | Advice to show the user, or `null` |
| `total` | Matches after filters |
| `hidden_by_filters` | Matches the filters removed |
| `query`, `query_shortened` | The text searched, and whether it was cut |
| `page`, `has_more` | Paging |
| `results` | Companies; `matched_on` is `name`, `old_name`, `number` or `all`; `same_name_count` is how many companies share the name |

An unknown state or status, or a bad page number, returns status 422 with
`{"error": "..."}`.

## Test

```bash
python -m pytest
```

## Files

| File | Purpose |
|---|---|
| `app.py` | API routes |
| `search.py` | Matching and filtering |
| `public/` | Web page: `index.html`, `style.css`, `script.js` |
| `data/companies.csv` | Company list |
| `tests/` | Tests for search and API |