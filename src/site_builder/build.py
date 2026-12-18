"""Build a static RSVINA release for the selected HTTPS domain."""

import argparse
import hashlib
import json
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit

from .translation import PAGES, EnglishPage

SITE_ROOT = Path(__file__).resolve().parents[2] / "site"
SITEMAP_NAMESPACE = "http://www.sitemaps.org/schemas/sitemap/0.9"
ASSET_LINK = re.compile(r'(?P<path>assets/(?:css|js|images|fonts)/[\w./-]+)(?:\?v=[\w.-]+)?')
CSS_ASSET = re.compile(r'\.\./(?P<path>(?:images|fonts)/[\w./-]+)(?:\?v=[\w.-]+)?')


def digest(data):
    return hashlib.sha256(data).hexdigest()[:12]


def paint_banner(images):
    """Use one paint source for the mobile curve and its extended desktop shape."""
    svg = ET.parse(images / "hero-download-green.svg")
    paths = svg.findall(".//{*}path")
    if len(paths) != 1 or not paths[0].get("fill"):
        raise ValueError("hero-download-green.svg cần một path có thuộc tính fill.")
    desktop = images / "hero-leaf-base.svg"
    template = ET.parse(desktop).getroot()
    svg.getroot().attrib.update(template.attrib)
    for dimension in ("width", "height"):
        svg.getroot().attrib.pop(dimension, None)
    paths[0].set("d", template.find("{*}path").attrib["d"])
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    svg.write(desktop, encoding="utf-8")


def version_assets(output):
    """Version dependencies first so replacing a banner also invalidates its CSS."""
    assets = output / "assets"
    paint_banner(assets / "images")
    versions = {file.relative_to(output).as_posix(): digest(file.read_bytes())
                for file in assets.rglob("*") if file.is_file()}

    def css_url(match):
        path = match["path"]
        return f'../{path}?v={versions["assets/" + path]}'

    def asset_url(match):
        return f'{match[1]}?v={versions[match[1]]}'

    for pattern, links, replace in (("css/*.css", CSS_ASSET, css_url), ("js/*.js", ASSET_LINK, asset_url)):
        for file in assets.glob(pattern):
            content = links.sub(replace, file.read_bytes().decode("utf-8")).encode("utf-8")
            file.write_bytes(content)
            versions[file.relative_to(output).as_posix()] = digest(content)
    return versions


def site_origin(value):
    parts = urlsplit(value)
    if (
        parts.scheme != "https"
        or not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", parts.netloc, re.IGNORECASE)
        or parts.path not in ("", "/")
        or parts.query
        or parts.fragment
    ):
        raise argparse.ArgumentTypeError("Use the HTTPS origin of the public website.")
    return f"https://{parts.netloc.lower()}"


def homepage_markup(home_url):
    organization_id = home_url + "#organization"
    graph = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Organization",
                "@id": organization_id,
                "name": "RSVINA",
                "url": home_url,
                "email": "contact@rsvina.com",
                "telephone": "+84968585682",
            },
            {
                "@type": "WebSite",
                "@id": home_url + "#website",
                "name": "RSVINA",
                "url": home_url,
                "inLanguage": ["vi", "en"],
                "publisher": {"@id": organization_id},
            },
        ],
    }
    return f'  <script type="application/ld+json">\n{json.dumps(graph, indent=2)}\n  </script>\n'


def render_page(page, origin, route, vietnamese, english):
    url = origin + route
    page, canonical_count = re.subn(
        r'<link rel="canonical" href="[^"]+">',
        f'<link rel="canonical" href="{url}">\n'
        f'  <link rel="alternate" hreflang="vi" href="{origin}{vietnamese}">\n'
        f'  <link rel="alternate" hreflang="en" href="{origin}{english}">\n'
        f'  <meta property="og:url" content="{url}">',
        page,
    )
    page, image_count = re.subn(
        r'<meta property="og:image" content="(assets/[^"]+)">',
        lambda match: f'<meta property="og:image" content="{origin}/{match[1]}">',
        page,
    )
    if canonical_count != 1 or image_count != 1:
        raise ValueError(f"{route} must have one canonical and one Open Graph image.")
    if route in ("/", "/en/"):
        page = page.replace("</head>", homepage_markup(origin + "/") + "</head>", 1)
    return page


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True, type=site_origin)
    parser.add_argument("--output", required=True, type=Path, help="A new output directory.")
    args = parser.parse_args()
    if args.output.exists() or args.output.resolve().is_relative_to(SITE_ROOT):
        parser.error("--output must be a new directory outside site.")

    key_file = SITE_ROOT / ".indexnow"
    indexnow_key = key_file.read_text(encoding="utf-8").strip() if key_file.is_file() else ""
    if indexnow_key and not re.fullmatch(r"[A-Za-z0-9-]{8,128}", indexnow_key):
        parser.error("The IndexNow key in site/.indexnow is invalid.")

    sitemap = ET.Element("urlset", xmlns=SITEMAP_NAMESPACE)
    rendered_pages = {}
    for filename, (vi_route, en_route) in PAGES.items():
        vietnamese = (SITE_ROOT / filename).read_text(encoding="utf-8")
        english = EnglishPage(vi_route)
        english.feed(vietnamese)
        english.close()
        for route, page in ((vi_route, vietnamese), (en_route, "".join(english.parts))):
            path = route.lstrip("/")
            if route.endswith("/"):
                path += "index.html"
            rendered_pages[path] = render_page(page, args.origin, route, vi_route, en_route)
            ET.SubElement(ET.SubElement(sitemap, "url"), "loc").text = args.origin + route

    args.output.mkdir(parents=True)
    shutil.copytree(SITE_ROOT / "assets", args.output / "assets")
    versions = version_assets(args.output)
    for filename, page in rendered_pages.items():
        page = ASSET_LINK.sub(lambda m: f'{m[1]}?v={versions[m[1]]}', page)
        stamp = digest(page.encode("utf-8"))
        page = page.replace("</head>", f'  <meta name="rs-version" content="{stamp}">\n</head>', 1)
        path = args.output / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(page, encoding="utf-8")
    ET.indent(sitemap, space="  ")
    ET.ElementTree(sitemap).write(args.output / "sitemap.xml", encoding="utf-8", xml_declaration=True)
    robots = f"User-agent: *\nDisallow:\n\nSitemap: {args.origin}/sitemap.xml\n"
    (args.output / "robots.txt").write_text(robots, encoding="utf-8")
    if indexnow_key:
        (args.output / f"{indexnow_key}.txt").write_text(indexnow_key, encoding="utf-8")
    print(f"Built {len(rendered_pages)} pages for {args.origin} in {args.output}")
