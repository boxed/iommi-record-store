"""
Project-local iommi layer.

Thin subclasses of the iommi parts plus a ``path()`` helper that auto-calls
``.as_view()`` on Page/Table/Form classes and instances, so urlconfs can mount
iommi components directly. Import from here rather than from ``iommi`` so that
project-wide shortcuts and defaults live in one place.
"""

from django.urls import include
from django.urls import path as orig_path

import iommi

html = iommi.html
Header = iommi.Header
Fragment = iommi.Fragment
Part = iommi.Part
Asset = iommi.Asset
Action = iommi.Action
Field = iommi.Field
Column = iommi.Column
Filter = iommi.Filter
MISSING = iommi.MISSING


class Page(iommi.Page):
    pass


class Table(iommi.Table):
    pass


class EditTable(iommi.EditTable):
    pass


class Form(iommi.Form):
    pass


class Menu(iommi.Menu):
    pass


class MenuItem(iommi.MenuItem):
    pass


def path(route, view_or_list, *, name=None, kwargs=None):
    """Like django.urls.path but understands iommi components and nested lists.

    - a list is wrapped in include()
    - a Page/Table/Form *class* is instantiated then .as_view()'d
    - anything with .as_view() (an iommi instance) is .as_view()'d
    - everything else is passed straight through
    """
    if isinstance(view_or_list, list):
        assert kwargs is None
        return orig_path(route, include(view_or_list), name=name)
    if isinstance(view_or_list, type):
        # _collect_instantiated_at_info=False so "jump to code" resolves to the
        # view class definition, not this path() helper.
        return orig_path(route, view_or_list(_collect_instantiated_at_info=False).as_view(), name=name, kwargs=kwargs)
    try:
        return orig_path(route, view_or_list.as_view(), name=name, kwargs=kwargs)
    except AttributeError:
        return orig_path(route, view_or_list, name=name, kwargs=kwargs)
