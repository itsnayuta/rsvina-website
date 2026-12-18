"""Build a static RSVINA release for the selected HTTPS domain."""

import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.site_builder.build import (
    SITE_ROOT,
    SITEMAP_NAMESPACE,
    homepage_markup,
    main,
    render_page,
    site_origin,
)
from src.site_builder.translation import ENGLISH_LINKS, PAGES, EnglishPage

__all__ = [
    "ENGLISH_LINKS",
    "PAGES",
    "SITEMAP_NAMESPACE",
    "SITE_ROOT",
    "EnglishPage",
    "homepage_markup",
    "main",
    "render_page",
    "site_origin",
]


if __name__ == "__main__":
    main()
