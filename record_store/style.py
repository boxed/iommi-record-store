"""
Custom iommi style for the record store.

Inherits the bootstrap5 + font-awesome-6 styles (so forms/tables look decent with
no per-component fiddling) and points at our own ``base.html``, which branches on
``request.is_internal_host`` to render either the storefront chrome or the internal
sidebar/MainMenu.
"""

from iommi import Asset
from iommi.style import Style
from iommi.style_base import base
from iommi.style_bootstrap5 import bootstrap5
from iommi.style_font_awesome_6 import font_awesome_6

record_store = Style(
    bootstrap5,
    font_awesome_6,
    base_template='base.html',
    # Numbers get the `.numeric` class (right-aligned, tabular figures), so every
    # auto-typed numeric column/field is covered without per-field config.
    # `integer`/`float` columns derive from `number`; `decimal` (DecimalField — our
    # money) is a separate shortcut, so it's listed explicitly.
    Column__shortcuts__number=dict(
        cell__attrs__class__numeric=True,
        header__attrs__class__numeric=True,
    ),
    Column__shortcuts__decimal=dict(
        cell__attrs__class__numeric=True,
        header__attrs__class__numeric=True,
    ),
    Field__shortcuts__number__input__attrs__class__numeric=True,
    Field__shortcuts__integer__input__attrs__class__numeric=True,
    Field__shortcuts__decimal__input__attrs__class__numeric=True,
    # Custom sidebar template — swaps iommi's logo for the project brand.
    MainMenu__template='main_menu.html',
    root__assets=dict(
        # Bootstrap 5 + Font Awesome from CDN keeps the example zero-build.
        bootstrap_css=Asset.css(
            attrs__href='https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css',
        ),
        bootstrap_js=Asset.js(
            attrs__src='https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js',
        ),
        font_awesome=Asset.css(
            attrs__href='https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.2/css/all.min.css',
        ),
        site_css=Asset.css(attrs__href='/static/site.css'),
    ),
)
