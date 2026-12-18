import hashlib
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "scripts" / "build_site.py"
ORIGIN = "https://rsvina.example"
ROUTES = ("/", "/en/", "/san-pham.html", "/en/products.html",
          "/ve-chung-toi.html", "/en/about.html", "/lien-he.html", "/en/contact.html",
          "/kien-thuc.html", "/en/knowledge.html", "/ung-dung.html", "/en/applications.html",
          "/tinh-bot-khang-rs2.html", "/en/rs2-resistant-starch.html")


class SiteBuildTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.cwd = Path(directory.name)
        self.release = self.cwd / "release"

    def build(self, origin):
        return subprocess.run(
            [sys.executable, "-B", str(BUILD), "--origin", origin, "--output", str(self.release)],
            check=False, cwd=self.cwd, capture_output=True, text=True, encoding="utf-8", timeout=30,
        )

    def test_builds_bilingual_release(self):
        result = self.build("https://RSVINA.Example/")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"Built 14 pages for {ORIGIN}", result.stdout)

        sitemap = ElementTree.parse(self.release / "sitemap.xml")
        self.assertEqual([node.text for node in sitemap.findall(".//{*}loc")],
                         [ORIGIN + route for route in ROUTES])
        for route in ROUTES:
            with self.subTest(route=route):
                filename = route.lstrip("/") + ("index.html" if route.endswith("/") else "")
                page = (self.release / filename).read_text(encoding="utf-8")
                language = "en" if route.startswith("/en/") else "vi"
                self.assertIn(f'<html lang="{language}">', page)
                self.assertRegex(page, r'<meta name="rs-version" content="[0-9a-f]{12}">')
                self.assertIn(f'<link rel="canonical" href="{ORIGIN}{route}">', page)
                self.assertEqual(re.findall(r'aria-controls="(submenu-[^"]+)"', page),
                                 ["submenu-about", "submenu-products", "submenu-applications"])
                self.assertNotIn("button-header", page)
                self.assertNotIn("#bieu-mau", page)
                self.assertNotIn("RSVINA-", page)
                products = "san-pham.html" if language == "vi" else "/en/products.html"
                applications = "ung-dung.html" if language == "vi" else "/en/applications.html"
                nav = page.split("</nav>", 1)[0]
                for grade in range(30, 71, 10):
                    self.assertIn(f'href="{products}#rs{grade}"', nav)
                for group in ("thuc-pham", "do-uong", "thuc-pham-chuc-nang"):
                    self.assertIn(f'href="{applications}#{group}"', nav)
                styles = re.findall(r'<link rel="stylesheet" href="([^"]+)"', page)
                self.assertTrue(styles)
                for href in styles:
                    asset, _, version = href.partition("?v=")
                    digest = hashlib.sha256((self.release / asset.lstrip("/")).read_bytes()).hexdigest()
                    self.assertEqual(version, digest[:12], href)

        contact = (self.release / "en" / "contact.html").read_text(encoding="utf-8")
        self.assertIn('href="/lien-he.html" hreflang="vi"', contact)
        self.assertRegex(contact, r'src="/assets/js/app\.js\?v=[0-9a-f]{12}"')
        banner = self.release / "assets/images/hero-download-green.svg"
        version = hashlib.sha256(banner.read_bytes()).hexdigest()[:12]
        css = (self.release / "assets/css/agri-home.css").read_text(encoding="utf-8")
        self.assertIn(f"hero-download-green.svg?v={version}#svgView", css)
        self.assertIn("Representative and sales office", contact)
        self.assertIn("Lục Bình village", contact)
        self.assertEqual((self.release / "robots.txt").read_text(encoding="utf-8"),
                         f"User-agent: *\nDisallow:\n\nSitemap: {ORIGIN}/sitemap.xml\n")
        asset = Path("assets/js/app.js")
        icons = (self.release / "assets/images/contact-icons.svg").read_bytes()
        icon_version = hashlib.sha256(icons).hexdigest()[:12]
        self.assertIn(f'contact-icons.svg?v={icon_version}#email', (self.release / asset).read_text(encoding="utf-8"))

    def test_ingredient_catalogue_and_contact_routes(self):
        self.assertEqual(self.build(ORIGIN).returncode, 0)
        for prefix, products, contact, about in (
            ("", "san-pham.html", "lien-he.html", "ve-chung-toi.html"),
            ("en/", "products.html", "contact.html", "about.html"),
        ):
            folder = self.release / prefix
            home = (folder / "index.html").read_text(encoding="utf-8")
            self.assertLess(home.index('id="products"'), home.index("home-stories"))
            catalogue = (folder / products).read_text(encoding="utf-8")
            cards = re.findall(r'<article class="grade-card .*?</article>', catalogue, re.S)
            self.assertEqual(len(cards), 5)
            for grade, card in zip(range(30, 71, 10), cards):
                self.assertIn(f'id="rs{grade}"', card)
                self.assertIn(f'>RS{grade}</h3>', card)
                self.assertIn(f'<dd>≥ {grade}%</dd>', card)
                self.assertEqual(card.count('<dt'), 3)
                self.assertNotIn('Nguồn nguyên liệu', card)
                self.assertNotIn('Source:', card)
                self.assertNotIn('?grade=', card)
                self.assertNotIn('grade-docs', card)
                label = 'Fineness' if prefix else 'Độ mịn'
                self.assertIn(f'>{label}:</dt><dd>≈ 100–120 mesh</dd>', card)
                self.assertIn(f'{products}#rs{grade}"', home.split('<main')[1])
            self.assertNotIn('grade-footnote', catalogue)
            self.assertIn('exceeds the minimum' if prefix else 'cao hơn mức tối thiểu', catalogue)
            info = (folder / contact).read_text(encoding="utf-8").split('<main')[1].split('</main>')[0]
            self.assertNotIn('<form', info)
            self.assertIn('tel:+84968585682', info)
            self.assertIn('mailto:contact@rsvina.com', info)
            self.assertIn('Phủ Thông', info)
            self.assertIn('Dương Nội', info)
            science = (folder / about).read_text(encoding="utf-8")
            self.assertIn("don-2-2025-00020.png?v=", science)
            self.assertIn("40007/QĐ-SHTT", science)

    def test_banner_recolour_changes_desktop_and_mobile_without_editing_css(self):
        from src.site_builder.build import version_assets

        self.assertEqual(self.build(ORIGIN).returncode, 0)
        assets = self.release / "assets"
        css = assets / "css/agri-home.css"
        self.assertNotIn("--grove-field", css.read_text(encoding="utf-8"))
        before = css.read_bytes()
        for layer, colour in (("green", "#13579B"), ("light", "#FEDCA9")):
            image = assets / f"images/hero-download-{layer}.svg"
            svg = ElementTree.parse(image)
            svg.find(".//{*}path").set("fill", colour)
            svg.write(image, encoding="utf-8")
        version_assets(self.release)
        self.assertNotEqual(before, css.read_bytes())
        desktop = ElementTree.parse(assets / "images/hero-leaf-base.svg")
        self.assertEqual(desktop.find("{*}path").get("fill"), "#13579B")
        for name in ("hero-download-green", "hero-download-light", "hero-leaf-base"):
            svg = (assets / f"images/{name}.svg").read_bytes()
            self.assertIn(f"{name}.svg?v={hashlib.sha256(svg).hexdigest()[:12]}", css.read_text(encoding="utf-8"))

    def test_rejects_insecure_origin(self):
        result = self.build("http://rsvina.example")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Use the HTTPS origin", result.stderr)
        self.assertFalse(self.release.exists())

    def test_rejects_existing_output(self):
        self.release.mkdir()
        result = self.build(ORIGIN)
        self.assertEqual(result.returncode, 2)
        self.assertIn("--output must be a new directory outside site", result.stderr)
        self.assertEqual(list(self.release.iterdir()), [])
