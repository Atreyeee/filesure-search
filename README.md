# FileSure Company Search

**Live site:** <https://filesure-search.vercel.app>

## Project overview

A search page over 600 made-up companies that finds the right one even when the
name is misspelt, only partly typed, or out of date. It is designed for chartered
accountants, lawyers and business owners, and works on laptops and phones.

## Features

- Search by current name, old name or company number, with spelling mistakes
- Filter by state and status
- Results show name, old name, company number, state, incorporation date,
  status and paid-up capital
- Flags companies that share a name, so you can check the number
- Copy a company number, share a search by its link, load more results
- Clear guidance for empty, unusable or very long input, no matches and
  connection errors

## Technologies used

| Part | Technology |
|---|---|
| Backend | Python, FastAPI |
| Fuzzy matching | RapidFuzz |
| Frontend | HTML, CSS, vanilla JavaScript |
| Data | A CSV file, loaded into memory (no database) |
| Tests | pytest, httpx |
| Hosting | Vercel |

## Project structure

```
filesure-search/
├── app.py                 # API routes; serves the page when run locally
├── search.py              # matching, ranking and filters
├── data/companies.csv     # company list
├── public/
│   ├── index.html         # page
│   ├── style.css          # design and phone layout
│   └── script.js          # calls the API and shows results
├── tests/
│   ├── test_search.py
│   └── test_api.py
├── conftest.py            # lets pytest import the app
├── requirements.txt       # needed to run and deploy
├── requirements-dev.txt   # needed to test
└── .python-version        # Python version used by Vercel
```

## Run locally

Needs Python 3.9 or newer.

```bash
git clone https://github.com/Atreyeee/filesure-search.git
cd filesure-search
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
uvicorn app:app --reload
```

Open <http://127.0.0.1:8000/> for the page, or <http://127.0.0.1:8000/docs> to
try the API. Run the tests with `python -m pytest`.

## How the search works

1. **Clean the text.** Case and punctuation are ignored, and so are words such
   as "Private", "Pvt", "Limited" and "Ltd", even when misspelt.
2. **Pick name or number.** Text with four or more digits is treated as a
   company number; anything else as a name.
3. **Name matching.** Each typed word must match a different word of the current
   or old name: exactly, as its start, as a piece of 4 or more letters, or with
   a small spelling mistake. Missing or extra spaces are also handled.
4. **Number matching.** Exact and partial numbers match. A nearly complete
   number may have up to 2 wrong characters. Spaces, dashes and a "CIN" label
   are ignored.
5. **Filter and rank.** State and status filters apply, then exact full names
   come first, followed by the closest matches, then A to Z.

One limit: mixing a name and a number, such as `kaveriya 2019`, finds nothing.

## API endpoints

| Endpoint | Returns |
|---|---|
| `GET /api/health` | Server status and number of companies loaded |
| `GET /api/filters` | Available states and statuses |
| `GET /api/companies` | Search results, 20 per page |

`/api/companies` parameters, all optional:

| Parameter | Meaning |
|---|---|
| `q` | Name, old name or company number. Cut to 100 characters |
| `state` | A state from `/api/filters` (any letter case) |
| `status` | A status from `/api/filters` (any letter case) |
| `page` | 1 or higher |

Example: `/api/companies?q=kaveria+tradng&status=Active`

| Response field | Meaning |
|---|---|
| `kind` | `ok`, `too_short`, `no_words` or `too_general` |
| `message` | Advice to show the user, or `null` |
| `total` | Matches after filters |
| `hidden_by_filters` | Matches the filters removed |
| `query`, `query_shortened` | The text searched, and whether it was cut |
| `page`, `has_more` | Paging |
| `results` | Companies. `matched_on` is `name`, `old_name`, `number` or `all`; `same_name_count` is how many share the name |

An unknown state or status, or a bad page number, returns status 422 with
`{"error": "..."}`.

## Deployment

Hosted on [Vercel](https://vercel.com), which runs `app.py` as a Python function
and serves the files in `public/`.

To deploy your own copy: in Vercel choose **Add New → Project**, import the
GitHub repository and select **Deploy**. No build command or environment
variables are needed. Once connected, each push to `main` deploys again.

`data/companies.csv` is committed to the repository, so it is deployed with the
code. `search.py` locates it relative to its own folder, so the path works both
locally and on Vercel. After deploying, `/api/health` should report 600
companies.
