# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

An example iommi + Django business app: a record store with a public **storefront**
and a staff **back-office**, served from one codebase on two hostnames. SQLite, no
external services. The companion reference project for idiomatic iommi is
`/Users/boxed/Projects/dryft` (a much larger real iommi app).

## This is a showcase of idiomatic iommi — default to iommi

The whole point of this repo is to demonstrate iommi done well. When adding or
changing a view, **reach for iommi first**:

- Anything form-shaped (create/edit/custom submit, even a one-field form like login)
  → an iommi `Form`.
- Anything list/table-shaped, or a detail page composed of tables/forms → an iommi
  `Table` / `Page`.
- Compose prose + tables + forms + actions on one screen with an iommi `Page`
  (html fragments as members, `Action` for buttons, `extra_params` for context).

A plain Django function-based view is the right tool only when iommi genuinely adds
nothing — and then **don't shy away from it**:

- Tiny mutating redirect endpoints triggered by a link (`add_to_cart`,
  `remove_from_cart`, `logout`). These have no form/table UI.
- Bespoke presentational/marketing pages that are pure custom HTML with no
  table/form (`store.views.home`, `store.views.record_detail`,
  `internal.views.dashboard`). A template reads more clearly than html-fragment
  soup here.

When in doubt, prefer iommi. If you write a new FBV, leave a one-line comment saying
why it isn't iommi.

## Commands

```bash
uv sync                          # install deps
uv run manage.py migrate
uv run manage.py seed_demo       # (re)load demo data for both sites; clears domain tables first
uv run manage.py runserver
uv run pytest                    # full test suite (tests/test_app.py)
uv run pytest -k checkout        # single test
```

Run Python via the venv: `.venv/bin/python` (or `uv run`).

Two sites, both on port 8000:
- Storefront: http://store.localhost:8000/
- Back-office: http://internal.localhost:8000/ (staff login required)

Demo logins — storefront uses magic-link (code prints to the runserver console):
`alice@example.com` (individual), `orders@clubhouse.example` (company/invoiced).
Back-office uses email + password: `staff@records.example` / `staff`.

## Architecture

### Two sites from one codebase (the key trick)
- `ROOT_URLCONF = 'record_store.urls_blank'` (empty on purpose).
- `record_store/middleware.py::domain_url_conf_switch` runs **first** and sets
  `request.urlconf` + `request.is_internal_host` from the hostname:
  `internal.localhost` → `record_store/urls_internal.py`, everything else →
  `record_store/urls_external.py`.
- `internal_login_required` (same file) redirects non-staff to `/login/` for any
  internal path not in `INTERNAL_ANONYMOUS_ALLOW_LIST`.
- `templates/base.html` branches on `request.is_internal_host` to render either the
  storefront top-nav or the internal sidebar (`request.iommi_main_menu`).

### iommi layer
- `record_store/iommi.py` — import iommi parts (`Page`, `Table`, `Form`, `Column`,
  `html`, …) **from here**, plus a `path()` helper that auto-`.as_view()`s iommi
  classes/instances and wraps lists in `include()`. Mirrors dryft's pattern.
- `record_store/style.py` — the `record_store` iommi `Style` (bootstrap5 +
  font-awesome via CDN, `base_template='base.html'`). Registered in
  `core/apps.py::CoreConfig.ready()` via `register_style` — `IOMMI_DEFAULT_STYLE`
  is the registered **name** `'record_store'`, not a module path.
- `record_store/menu.py` — the internal `MainMenu`. Each `M(view=...)` auto-generates
  a URL from its item key; `menu.urlpatterns()` is appended in `urls_internal.py`.
  CRUD endpoints that aren't menu items (create/edit forms, PO detail) are declared
  explicitly **before** `menu.urlpatterns()` so they take precedence.

### Apps
- `core` — `User` (email login, no username) and `Customer` (individual vs company;
  `payment_method` prepaid/invoice). Auth in `core/auth.py`: the **storefront** uses a
  passwordless magic link (`LoginRequestForm`/`LoginCodeForm`, code in `login_code`),
  the **back-office** uses email + password (`StaffLoginForm`, staff only). Both are
  iommi `Form`s. `seed_demo` command lives here.
- `catalog` — `Artist`, `Genre`, `Label`, `Record` (stock + reorder threshold;
  `Record.objects.needs_reorder()`).
- `sales` — `Order`/`OrderLine` (`status` cart→placed→paid→shipped→completed).
  Cart/checkout logic in `sales/services.py`.
- `purchasing` — `Reseller`, `ResellerProduct`, `PurchaseOrder(Line)`. The fake
  wholesaler API is `purchasing/reseller_api.py`; sync + reorder logic is
  `purchasing/services.py` (`reorder_recommendations()` uses 90-day sales velocity).
- `rentals` — `RentalItem` (gear), `RentalAgreement`/`RentalLine` (companies can be
  invoiced).
- `store` — storefront views (iommi pages + plain views for cart/auth actions).
- `internal` — back-office iommi pages, wired through the MainMenu.

## Conventions (from the dryft reference)

- Lean on iommi defaults: don't set `display_name`, `title`, `empty_message`, or
  `select_related`/`prefetch_related` unless there's a reason. The defaults are
  usually right.
- `title` is a refinable — it must go inside `class Meta` on a `Page`/`Form`. A bare
  `title = '...'` class attribute is NOT the title; iommi turns it into a string
  fragment dumped into the page body.
- **`auto__include` / `auto__exclude`:** never list *all* fields in `auto__include` —
  that's identical to omitting it, so just omit it. When you want to trim fields,
  name what to drop with `auto__exclude` (not the complement in `auto__include`). A
  small curated allowlist (e.g. the public storefront columns, hiding cost/stock) is
  a legitimate `auto__include`. Note iommi's auto form *does* include `auto_now_add`
  fields like `created`, so create/edit forms exclude it: `auto__exclude=['created']`.
- **Path decoders (use these for object URLs):** register `<model>_pk=Model` in
  `core/apps.py::CoreConfig.ready` via `register_path_decoding`. Then a URL component
  `<record_pk>` is decoded into a `record` object and passed to iommi views as an
  evaluate parameter. So edit/detail views are plain module-level iommi instances,
  not function wrappers: `Form.edit(auto__model=Record, instance=lambda record, **_:
  record)`, mounted at `path('inventory/<record_pk>/edit/', record_edit)`. No
  `get_object_or_404`, no `.as_view()(request)` wrapper. (Decoding only runs for
  iommi views — plain Django FBVs still receive the raw `<int:pk>`.)
- Add context to an iommi view with a static `extra_params` method on `Meta`, not
  `get_context`. Values it returns are available as kwargs to lambdas anywhere in the
  page — including `Table.rows`, `Action` `include`/`display_name`, and html fragment
  `children__text`. `request` is always available too.
- **Gotcha:** don't combine `page_size=None` with `empty_message` on a `Table` — the
  table then renders its empty message even when it has rows. Just leave `page_size`
  at its default (which also satisfies "don't set `page_size` without a reason").
- Mount iommi pages/tables in urlconfs by passing the class/instance to the local
  `path()` helper — no `.as_view()` at the call site.
- iommi derives `Field.parse_empty_string_as_none` from the model field's `null`.
  Optional text fields here are `blank=True` (not `null=True`), so empty submits store
  `''`. When building an instance from a create form by hand, coerce absent text
  fields to `''` (see `store/views.py::register_post_handler`).
- Numeric columns/fields get a `.numeric` class (right-aligned, tabular figures),
  wired into `record_store/style.py` for the `number`/`decimal` (and `integer` field)
  shortcuts — so auto-typed numbers are covered for free. Computed numeric columns
  (`attr=None`) should use `Column.number(...)` to inherit it.
- Never set `verbose_name` on model fields.
- Make script files and run them; don't pipe into `manage.py shell`.
