"""Translate the authored Vietnamese pages and their internal links."""

import re
from html import escape
from html.parser import HTMLParser
from urllib.parse import urlsplit

PAGES = {
    "index.html": ("/", "/en/"),
    "san-pham.html": ("/san-pham.html", "/en/products.html"),
    "ve-chung-toi.html": ("/ve-chung-toi.html", "/en/about.html"),
    "lien-he.html": ("/lien-he.html", "/en/contact.html"),
    "kien-thuc.html": ("/kien-thuc.html", "/en/knowledge.html"),
    "ung-dung.html": ("/ung-dung.html", "/en/applications.html"),
    "tinh-bot-khang-rs2.html": ("/tinh-bot-khang-rs2.html", "/en/rs2-resistant-starch.html"),
}
ENGLISH_LINKS = {filename: routes[1] for filename, routes in PAGES.items()} | {"./": "/en/"}


class EnglishPage(HTMLParser):
    """Use the authored translations to produce HTML without a client-side language switch."""

    def __init__(self, vietnamese_url):
        super().__init__(convert_charrefs=False)
        self.vietnamese_url = vietnamese_url
        self.parts = []
        self.translated_tag = None
        self.depth = 0
        self.title = ""
        self.description = ""

    def handle_starttag(self, tag, attributes):
        if self.translated_tag:
            self.depth += tag == self.translated_tag
            return

        attrs = dict(attributes)
        translation = attrs.pop("data-en", None)
        for name in list(attrs):
            if name.startswith("data-en-"):
                attrs[name.removeprefix("data-en-")] = attrs.pop(name)

        if tag == "html":
            attrs["lang"] = "en"
        elif tag == "title":
            self.title = translation
        elif tag == "meta":
            if attrs.get("name") == "description":
                self.description = attrs["content"]
            social = {"og:title": self.title, "og:description": self.description, "og:locale": "en_US"}
            if attrs.get("property") in social:
                attrs["content"] = social[attrs["property"]]

        for name in ("href", "src"):
            url = attrs.get(name) or ""
            if url.startswith("assets/"):
                attrs[name] = "/" + url
            elif name == "href":
                parts = urlsplit(url)
                if parts.path in ENGLISH_LINKS:
                    attrs[name] = parts._replace(path=ENGLISH_LINKS[parts.path]).geturl()
        if "srcset" in attrs:
            attrs["srcset"] = re.sub(r"(?<!\S)assets/", "/assets/", attrs["srcset"])
        if tag == "a" and attrs.get("hreflang") == "en":
            attrs.update(href=self.vietnamese_url, hreflang="vi", lang="vi")
            attrs["aria-label"] = "Chuyển sang tiếng Việt"
            translation = "VI"

        opening = "".join(f' {name}="{escape(value)}"' if value is not None else f" {name}" for name, value in attrs.items())
        self.parts.append(f"<{tag}{opening}>")
        if translation is not None:
            self.parts.append(escape(translation, quote=False))
            self.translated_tag = tag
            self.depth = 1

    def handle_startendtag(self, tag, attributes):
        self.handle_starttag(tag, attributes)

    def handle_endtag(self, tag):
        if self.translated_tag:
            self.depth -= tag == self.translated_tag
            if self.depth:
                return
            self.translated_tag = None
        self.parts.append(f"</{tag}>")

    def handle_data(self, data):
        if not self.translated_tag:
            self.parts.append(data)

    def handle_decl(self, decl):
        self.handle_data(f"<!{decl}>")

    def handle_comment(self, data):
        self.handle_data(f"<!--{data}-->")

    def handle_entityref(self, name):
        self.handle_data(f"&{name};")

    def handle_charref(self, name):
        self.handle_data(f"&#{name};")
