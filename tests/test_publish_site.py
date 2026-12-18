import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import publish_site as publisher


class PublisherTests(unittest.TestCase):
    def test_public_content_must_match_even_with_successful_http(self):
        with tempfile.TemporaryDirectory() as directory:
            release = Path(directory)
            marker = b'<meta name="rs-version" content="0123456789ab">'
            (release / "index.html").write_bytes(marker)
            (release / "assets/css").mkdir(parents=True)
            (release / "assets/css/main.css").write_bytes(b"body{}")
            with patch.object(publisher, "fetch", return_value=b"old page"):
                with self.assertRaisesRegex(RuntimeError, "tại /$"):
                    publisher.verify(release)
            with patch.object(publisher, "fetch", return_value=marker):
                with self.assertRaisesRegex(RuntimeError, "main.css"):
                    publisher.verify(release)
            (release / "assets/images").mkdir()
            (release / "assets/images/hero-download-green.svg").write_bytes(b"new svg")

            def response(url):
                if "main.css" in url:
                    return b"body{}"
                return b"old svg" if ".svg" in url else marker

            with patch.object(publisher, "fetch", side_effect=response):
                with self.assertRaisesRegex(RuntimeError, "hero-download-green.svg"):
                    publisher.verify(release)

    def test_cancel_never_stages_or_publishes(self):
        with patch.object(publisher, "git", side_effect=["main", publisher.REPO] + ["missing"] * 6
                          + ["abc", "abc\trefs/heads/main", "abc", " M site/index.html\0"]), \
                patch("builtins.input", return_value=""), patch("builtins.print"), \
                patch.object(publisher, "run") as run:
            publisher.publish()
            run.assert_not_called()

    def test_automatic_publish_stops_at_failed_tests_without_prompting(self):
        with patch.object(publisher, "git", side_effect=["main", publisher.REPO] + ["missing"] * 6
                          + ["abc", "abc\trefs/heads/main", "abc", " M site/index.html\0"]), \
                patch("builtins.input") as prompt, patch("builtins.print"), \
                patch.object(publisher, "run", side_effect=RuntimeError("tests failed")) as run:
            with self.assertRaisesRegex(RuntimeError, "tests failed"):
                publisher.publish(assume_yes=True)
            prompt.assert_not_called()
            run.assert_called_once_with(publisher.sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests")

    def test_unexpected_files_are_not_added(self):
        for status in ("?? site/private.txt\0", "MM site/index.html\0"):
            with patch.object(publisher, "git", return_value=status), self.assertRaises(RuntimeError):
                publisher.changes()
