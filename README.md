# iommi record store

An example business app built with [iommi](https://docs.iommi.rocks/) and Django,
modelled on a record store. It demonstrates serving **two sites from one codebase**:

- **Storefront** (`store.localhost`) — public shop, customer registration,
  passwordless login, cart/checkout and a customer portal.
- **Back-office** (`internal.localhost`) — staff-only, navigated with iommi's
  `MainMenu`: inventory, sales history, customers, purchasing (reorder
  recommendations + a fake reseller API), and gear rentals.

## Design philosophy

This repo exists to **showcase idiomatic iommi**, so views default to iommi
`Page`/`Table`/`Form` wherever the screen is form-, table-, or list-shaped (the
storefront browse, cart, account portal, registration, login, and the entire
back-office are all iommi). Plain Django function views are used only where iommi
adds nothing — small mutating redirect endpoints and a few bespoke presentational
pages (homepage, record detail, dashboard).

## What it covers

- **Inventory** of records (artist, genre, label, format, price, stock, reorder threshold).
- **Sales**: cart → order, with order history and in-progress orders in the portal.
- **Customers** as either individuals (charged up front) or **companies that get
  invoiced** instead of paying up front.
- **Purchasing**: reorder recommendations computed from recent sales velocity vs
  stock, a **fake reseller API** (`purchasing/reseller_api.py`) that fabricates each
  wholesaler's catalogue so you can see what's back-orderable, and manual purchase
  orders.
- **Rentals** of music gear (guitars, amps, speakers, PA systems), including rentals
  to companies on invoice terms.
- **Passwordless auth**: enter your email, get a 6-digit code (printed to the console
  by the dev email backend; also shown in a flash message while `DEBUG=True`).

## Running it

```bash
uv sync                              # install Django + iommi
uv run manage.py migrate
uv run manage.py seed_demo           # load demo data for both sites
uv run manage.py runserver
```

Then open the two sites:

- Storefront: <http://store.localhost:8000/>
- Back-office: <http://internal.localhost:8000/>

Most browsers resolve `*.localhost` to `127.0.0.1` automatically. If yours doesn't,
add to `/etc/hosts`:

```
127.0.0.1 store.localhost internal.localhost
```

### Demo logins

Storefront — magic link (the 6-digit code prints to the runserver console):

- `alice@example.com` — individual customer (pays up front)
- `orders@clubhouse.example` — company customer (invoiced)

Back-office — email + password:

- `staff@records.example` / `staff`

## Tests

```bash
uv run pytest
```

## How the two-site routing works

`ROOT_URLCONF` points at an empty urlconf. `record_store.middleware.domain_url_conf_switch`
runs first and rewrites `request.urlconf` per-request based on the hostname:
`internal.localhost` → `record_store.urls_internal`, everything else →
`record_store.urls_external`. A second middleware gates the internal site behind a
logged-in staff user. See `CLAUDE.md` for the fuller architecture map.
