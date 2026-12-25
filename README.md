# PriceCompare

Compares electronics prices across Canadian stores. A background scraper keeps real prices in a
local database; the website shows them instantly and asks for a fresh check when you search.

| Folder | What it is |
|---|---|
| `frontend/` | React 19 + Vite website |
| `backend/app.py` | Flask API. Reads stored data and queues price checks |
| `backend/worker.py` | The scraper. Runs beside the API |
| `backend/stores/` | One small file per approved store |

## Setup

Needs Python 3.10+ and Node 22+. From the project folder:

```powershell
cd backend
python -m venv venv
venv\Scripts\python -m pip install -r requirements.txt
cd ..\frontend
npm install
npm run build
```

## Run

In two terminals, both inside `backend`:

```powershell
venv\Scripts\python app.py
```

```powershell
venv\Scripts\python worker.py
```

Open http://localhost:5000. The database starts empty: the first products appear within a minute, and
the catalogue keeps growing while the worker runs. The website works without the worker, showing saved prices.

When editing the frontend, run `npm run dev` in `frontend` and use http://localhost:3000 instead.

## How prices get here

1. **Index.** Once a day the worker reads the product links each store publishes in its sitemap.
2. **Fill.** It opens up to 40 pages per category and store, starting with models that several stores sell.
3. **Search.** A search shows saved results at once. The worker then checks up to 4 matching pages per
   store and the page updates by itself. The same search is not repeated within an hour.
4. **Refresh.** Products viewed in the last week are checked every 6 hours, everything else daily.

**Matching.** Offers are joined by barcode, then brand + model number, then an identical set of words in
the name. Different barcodes, or new versus refurbished, are never joined.

**Safety.** Only stores in `backend/stores/` can appear, and every redirect is checked against their
domains. Phone prices tied to a carrier plan are dropped. Suspicious prices are hidden until approved.

**Politeness.** The worker obeys `robots.txt`, identifies itself, and waits 4 seconds between requests to a
store. If a store refuses, it stops for 6 hours and does not try to get around it.

## Stores

| Store | Notes |
|---|---|
| Canada Computers | Barcodes, model numbers, stock |
| Visions Electronics | Model numbers, stock |
| Henry's | Photo and audio only. No stock or model numbers, so few products match other stores |

Newegg and Memory Express answer with a bot check, and Best Buy, Staples and London Drugs refuse
automated requests, so they are left out.

**Adding a store:** copy a file in `backend/stores/`, set its domains and sitemaps, and list it in
`stores/__init__.py`. Check its `robots.txt` and terms of use first.

## Settings

Environment variables, all optional:

| Name | Default | Purpose |
|---|---|---|
| `PC_ADMIN_TOKEN` | *(off)* | Turns on the admin endpoints |
| `PC_REQUEST_DELAY` | `4` | Seconds between requests to one store |
| `PC_SEED_PER_CATEGORY` | `40` | Pages opened per category and store while filling |
| `PC_HOST`, `PC_PORT` | `127.0.0.1`, `5000` | Where the API listens |
| `PC_DATABASE`, `PC_IMAGE_DIR` | in `backend/` | Where data is kept |

## API

| Endpoint | Purpose |
|---|---|
| `GET /api/home` | Home page sections |
| `GET /api/products` | `q`, `category`, `store`, `min`, `max`, `in_stock=1`, `compare=1`, `sort`, `page`, `page_size` |
| `GET /api/products/<id>` | Offers and price history |
| `GET /api/compare?ids=1,2` | Up to 4 products |
| `POST /api/searches` `{"q": "..."}` | Queue a live check; returns a job |
| `POST /api/products/<id>/refresh` | Recheck one product; returns a job |
| `GET /api/jobs/<id>` | Job progress |
| `GET /api/status` | Worker and store status |
| `GET /api/admin/review` | Held-back listings (`X-Admin-Token` header) |
| `POST /api/admin/review/<offer id>/approve` or `/reject` | Decide on one |

## Tests

```powershell
cd backend; venv\Scripts\python -m pytest -q
```

```powershell
cd frontend; npm test
```
