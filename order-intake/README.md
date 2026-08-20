# VA purchase-order intake for SmartSuite

Someone on your team currently opens each VA PDF purchase order, retypes it into SmartSuite (order, customer, contact, products, line items), then files the PDF. This tool does that loop on your machine.

It is built around one rule: **if a value is missing or matches more than one SmartSuite record, the PDF is quarantined. Nothing is guessed.**

Volume of a handful to a couple dozen POs a week is a good fit. SmartSuite is written through its public REST API, not by driving the browser.

## How we write into SmartSuite

SmartSuite is a regular HTTPS API. A personal API token acts as the user who created it. The workspace id is the 8 characters after `https://app.smartsuite.com/` when you are logged in.

Every request sends:

```http
Authorization: Token YOUR_API_KEY
ACCOUNT-ID: WORKSPACE_ID
Content-Type: application/json
```

| Step | Method | Endpoint |
| --- | --- | --- |
| Discover tables and field slugs | `GET` | `/api/v1/applications/` |
| Look up a customer / product / existing PO | `POST` | `/api/v1/applications/{tableId}/records/list/` |
| Create the order | `POST` | `/api/v1/applications/{tableId}/records/` |
| Create line items (up to 25 per call) | `POST` | `/api/v1/applications/{tableId}/records/bulk/` |
| Confirm what was stored | `GET` | `/api/v1/applications/{tableId}/records/{recordId}/` |

Linked records (customer, contact, product, parent order) are written as arrays of record ids:

```json
{ "s570c86b38": ["6455294a7715e71aecd9c56a"] }
```

Numbers and currency are strings (`"12"`, `"145.00"`). Dates are `{ "date": "2026-03-12T00:00:00Z", "include_time": false }`. Status is `{ "value": "backlog" }`.

The official docs are at [developers.smartsuite.com](https://developers.smartsuite.com/docs/solution-data/records/create-record).

This tool never types into the SmartSuite UI. After a write it reads the new records back and compares every field it sent. Only a clean read-back files the PDF.

## What the loop does

1. Read each PDF in `inbox/`.
2. Extract PO number, ship-to, contact, and line items (CLIN, description, NSN/SKU, quantity, unit, prices).
3. Refuse the file if totals do not add up, a quantity is missing, or a line has no product identifier.
4. Resolve **exactly one** customer, **exactly one** contact (unless you turn that off), and **exactly one** product per line against records that already exist in SmartSuite.
5. Skip create if that PO number is already present and the existing order matches; otherwise quarantine.
6. With `--commit`, create the order and its lines, then GET them back and compare.
7. Move a confirmed PDF to `processed/YYYY-MM-DD/PO-{number}.pdf`. Anything uncertain goes to `review/` with a `review.json` explaining why.

Dry-run is the default. `--commit` is required to write.

## Setup

```bash
cd order-intake
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp config.example.yaml config.yaml
cp .env.example .env
```

In SmartSuite: Profile → API key. Put the key and workspace id in `.env` (or export them). Do not commit them.

```bash
set -a && source .env && set +a
python -m order_intake inspect
```

`inspect` prints every table and field slug, plus a suggested mapping. Copy the real ids and slugs into `config.yaml`. The example file uses placeholders on purpose — your solution names will not match until you map them.

Point `inbox_dir` at the folder where VA POs land.

## Daily use

```bash
# See what a PDF parsed as, no SmartSuite writes
python -m order_intake extract path/to/po.pdf

# Match against SmartSuite, print the plan
python -m order_intake process

# Create records, confirm, file
python -m order_intake process --commit

# Poll the inbox
python -m order_intake watch --commit --interval 60
```

Run this on the computer that already has the PO folder. It is not a website feature and it does not run inside the public EOM pages.

## Accuracy rules

- Products match on NSN first, then SKU/part number. Names are never used to pick a product.
- Customers match on VA station number first, then exact facility name. City/address is only a last resort and still must be unique.
- Contacts match email, then phone, then exact name, and only inside the matched customer when that link exists.
- Zero matches or two-plus matches → review folder, no write.
- Line amount must equal quantity × unit price when both are present. Line sums must equal the order total when a total is present.
- Scanned PDFs with no text layer are quarantined. Do not OCR-guess quantities for VA shipments without a human pass.

First week: run `extract` and `process` without `--commit` on real POs. Fix the field map until every inbox file comes back `Ready to create`. Only then turn on `--commit`.

## Tests

```bash
cd order-intake
pip install -e ".[dev]"
pytest
```
