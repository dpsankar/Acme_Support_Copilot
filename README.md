# Acme Support Copilot

Acme Support Copilot is a FastAPI and SQLite backend with a Streamlit support desk for
looking up customers and orders, moving orders through their lifecycle, and managing
customer support tickets.

## Run the API

Install the dependencies, then start the API:

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for the interactive OpenAPI documentation.

## Start the UI

In a separate terminal, start the Acme Support Desk:

```bash
streamlit run ui/streamlit_app.py
```

The UI defaults to `http://127.0.0.1:8000`. To use another API address, set
`ACME_API_URL` before starting Streamlit:

```bash
ACME_API_URL=http://127.0.0.1:8000 streamlit run ui/streamlit_app.py
```

Architecture: Streamlit → FastAPI → SQLite.

## Test

```bash
pytest -q
ruff check .
```

## Seed data

`data/seed.json` contains 200 customers, 1,000 orders and 300 tickets. It is the
startup seed source and must not be edited. The application creates `acme.db` in the
project root and loads the seed only when the customers table is empty.

## API endpoints

| UC | Method | Path | Purpose |
|---|---|---|---|
| 1 | GET | `/health` | Health check |
| 2 | GET | `/customers` | Paginated customer list with optional city |
| 3 | GET | `/customers/{customer_id}` | One customer |
| 4 | GET | `/customers/{customer_id}/orders` | Customer order history |
| 5 | GET | `/orders` | Paginated order list |
| 6 | GET | `/orders/search` | Filtered, paginated order search |
| 7 | GET | `/orders/{order_id}` | One order |
| 8 | PATCH | `/orders/{order_id}/status` | Move an order to the next lifecycle status |
| 9 | POST | `/tickets` | Create a support ticket |
| 10 | GET | `/tickets` | Filtered, paginated ticket queue |
| 11 | GET | `/tickets/{ticket_id}` | One ticket |
| 12 | PATCH | `/tickets/{ticket_id}/status` | Change a ticket status |

Paginated endpoints return:

```json
{
  "items": [],
  "total": 0,
  "page": 1,
  "page_size": 20
}
```

## Project layout

```text
app/
  __init__.py
  db.py
  main.py
  models.py
  schemas.py
  seed.py
  api/
    __init__.py
    customers.py
    orders.py
    pagination.py
    tickets.py
data/
  seed.json
specs/
  acme_backend_spec.md
tests/
ui/
  __init__.py
  api_client.py
  streamlit_app.py
README.md
requirements.txt
```
