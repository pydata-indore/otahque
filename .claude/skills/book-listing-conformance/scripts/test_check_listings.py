"""Tests for check_listings.py, run without the network.

Run them beside manage.py:

    python -m unittest discover -s .claude/skills/\
book-listing-conformance/scripts
"""

import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import check_listings

INDEX = (
    '<a href="chapter23/section-23-2.html">2</a>'
    '<a href="chapter23/section-23-1.html">1</a>'
)
LABEL = (
    '<p class="code-label code-label--file" aria-hidden="true">'
)
PRE = (
    '<pre class="code-listing code-listing--file" '
    'data-block="1" tabindex="0">'
)


def listing(label, code):
    """Return one file listing as the book's pages mark it up."""
    return f"{LABEL}{label}</p>{PRE}<code>{code}</code></pre>"


PAGES = {
    "chapter23.html": INDEX,
    "chapter23/section-23-1.html": listing(
        "app/admin.py",
        "&quot;&quot;&quot;Admin.&quot;&quot;&quot;\n"
        "from django.contrib import admin\n\n"
        "from .models import A\n",
    ),
    "chapter23/section-23-2.html": listing(
        "app/admin.py (imports, replaced)",
        "from django.contrib import admin\n"
        "from .models import A, B\n",
    ),
}
FIXED = (
    '"""Admin."""\n'
    "from django.contrib import admin\n"
    "from .models import A, B\n"
)


def fake_fetch(url):
    """Return the page for url from PAGES."""
    return PAGES[url.removeprefix(check_listings.SITE)]


def offline():
    """Return a patch that serves PAGES instead of the site."""
    return mock.patch.object(check_listings, "fetch", fake_fetch)


class ListingTests(unittest.TestCase):
    """Pages are read in order and listings parsed by label."""

    def test_sections_are_read_in_order(self):
        with offline():
            pages = check_listings.chapter_pages(23)
            listings = check_listings.read_listings(pages)
        self.assertEqual(pages[0][0], "section-23-1")
        self.assertEqual(
            [(item["path"], item["qualifier"])
             for item in listings],
            [("app/admin.py", ""),
             ("app/admin.py", "imports, replaced")],
        )
        self.assertEqual(listings[0]["lines"][0],
                         '"""Admin."""')


class OnePageTests(unittest.TestCase):
    """A chapter printed on one page is split by its sections."""

    def test_sections_come_from_one_page(self):
        page = (
            '<section class="chapter-part" '
            'aria-labelledby="section-24-1">'
            + listing("app/forms.py", "one\n")
            + '</section><section class="chapter-part" '
            'aria-labelledby="section-24-2">'
            + listing("app/forms.py (replaced)", "two\n")
            + "</section>"
        )
        site = {"chapter24.html": "<p>moved</p>",
                "chapter24/": page}

        def fetch(url):
            """Return the page for url from site."""
            return site[url.removeprefix(check_listings.SITE)]

        with mock.patch.object(check_listings, "fetch", fetch):
            pages = check_listings.chapter_pages(24)
            listings = check_listings.read_listings(pages)
        self.assertEqual([name for name, _ in pages],
                         ["section-24-1", "section-24-2"])
        self.assertEqual(
            [(item["section"], item["lines"])
             for item in listings],
            [("section-24-1", ["one"]),
             ("section-24-2", ["two"])],
        )


class CheckFileTests(unittest.TestCase):
    """Each file gets the right status and differences."""

    def setUp(self):
        with offline():
            self.listings = check_listings.read_listings(
                check_listings.chapter_pages(23)
            )
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "app").mkdir()
        (self.root / "README.md").write_text(
            "# Notes\n", encoding="utf-8"
        )

    def write(self, text):
        """Write app/admin.py in the temporary repository."""
        (self.root / "app" / "admin.py").write_text(
            text, encoding="utf-8"
        )

    def check(self, path="app/admin.py"):
        """Return check_file's result for path."""
        return check_listings.check_file(
            path, self.listings, self.root
        )

    def test_replaced_lines_are_named(self):
        self.write(FIXED)
        whole, imports = self.check()["listings"]
        self.assertEqual(whole["missing"],
                         ["from .models import A"])
        self.assertEqual(whole["replaced_later_by"], [2])
        self.assertEqual(imports["missing"], [])

    def test_extra_and_long_lines_differ(self):
        self.write(FIXED + "x = 1  " + "#" * 70 + "\n")
        result = self.check()
        self.assertEqual(result["status"], "differs")
        self.assertEqual(len(result["extra"]), 1)
        self.assertEqual(result["long_lines"], [4])

    def test_unprinted_and_missing_files(self):
        self.assertEqual(self.check("README.md")["status"],
                         "not printed")
        self.assertEqual(self.check()["status"],
                         "missing from the repository")


class BaseTests(unittest.TestCase):
    """--base finds added lines that no fragment prints."""

    def test_added_unprinted_lines_differ(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        (root / "app").mkdir()
        target = root / "app" / "admin.py"
        target.write_text("x = 1\n", encoding="utf-8")

        def git(*args):
            subprocess.run(
                ["git", "-c", "user.name=t", "-c",
                 "user.email=t@example.org", *args],
                cwd=root, check=True, capture_output=True,
            )

        git("init", "-q")
        git("add", ".")
        git("commit", "-q", "-m", "base")
        target.write_text(
            "x = 1\nfrom django.contrib import admin\n"
            "y = 2\n", encoding="utf-8",
        )
        with offline():
            listings = check_listings.read_listings(
                check_listings.chapter_pages(23)
            )
        fragment = [
            item for item in listings if item["qualifier"]
        ]
        result = check_listings.check_file(
            "app/admin.py", fragment, root, "HEAD"
        )
        self.assertEqual(result["added_unprinted"], ["y = 2"])
        self.assertEqual(result["status"], "differs")
        (root / "app" / "new.py").write_text(
            "from django.contrib import admin\nz = 3\n",
            encoding="utf-8",
        )
        new = [
            dict(item, path="app/new.py") for item in fragment
        ]
        result = check_listings.check_file(
            "app/new.py", new, root, "HEAD"
        )
        self.assertEqual(result["added_unprinted"], ["z = 3"])


class SecondCopyTests(unittest.TestCase):
    """A second copy of a printed line is still reported."""

    def test_a_second_copy_is_reported(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        target = root / "app.py"
        old = "def old():" + chr(10) + "    check()" + chr(10)
        target.write_text(old, encoding="utf-8")
        for args in (["init", "-q"], ["add", "."],
                     ["commit", "-q", "-m", "base"]):
            subprocess.run(
                ["git", "-c", "user.name=t", "-c",
                 "user.email=t@example.org", *args],
                cwd=root, check=True, capture_output=True,
            )
        new = "def new():" + chr(10) + "    check()" + chr(10)
        target.write_text(
            old + new + "    check()" + chr(10), encoding="utf-8"
        )
        listing = {"number": 1, "section": "s", "path": "app.py",
                   "qualifier": "add at the end",
                   "lines": ["def new():", "    check()"]}
        result = check_listings.check_file(
            "app.py", [listing], root, "HEAD"
        )
        self.assertEqual(result["listings"][0]["missing"], [])
        self.assertEqual(result["added_unprinted"],
                         ["    check()"])


class ExitCodeTests(unittest.TestCase):
    """main() returns the exit codes its docstring promises."""

    def run_main(self, *args, fetch=fake_fetch, readme=True):
        """Run main() offline in a temporary repository."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.root = root
        (root / "app").mkdir()
        if readme:
            (root / "README.md").write_text(
                "# Notes\n", encoding="utf-8"
            )
        (root / "app" / "admin.py").write_text(
            FIXED + "from .models import A\n", encoding="utf-8"
        )
        argv = ["check_listings.py", "23", *args,
                "--root", str(root)]
        output = io.StringIO()
        with (mock.patch.object(check_listings, "fetch", fetch),
              mock.patch.object(sys, "argv", argv),
              contextlib.redirect_stdout(output)):
            code = check_listings.main()
        return code, output.getvalue()

    def test_no_difference_is_zero(self):
        code, _ = self.run_main("app/admin.py")
        self.assertEqual(code, 0)

    def test_unprinted_file_is_one(self):
        code, _ = self.run_main("app/admin.py", "README.md")
        self.assertEqual(code, 1)

    def test_expected_unprinted_file_is_a_note(self):
        code, output = self.run_main(
            "app/admin.py", "--not-printed", "README.md"
        )
        self.assertEqual(code, 0)
        self.assertIn(
            "NOTE: not printed by the book: README.md", output
        )

    def test_missing_unprinted_file_is_one(self):
        code, output = self.run_main(
            "app/admin.py", "--not-printed", "README.md",
            readme=False,
        )
        self.assertEqual(code, 1)
        self.assertIn("README.md: missing", output)

    def test_old_listings_are_removed(self):
        self.run_main("app/admin.py")
        listings = (
            self.root / "conformance" / "chapter23" / "listings"
        )
        stale = listings / "099-gone.py.txt"
        stale.write_text("old\n", encoding="utf-8")
        argv = ["check_listings.py", "23", "app/admin.py",
                "--root", str(self.root)]
        with (offline(), mock.patch.object(sys, "argv", argv),
              contextlib.redirect_stdout(io.StringIO())):
            check_listings.main()
        self.assertFalse(stale.exists())
        self.assertEqual(len(list(listings.iterdir())), 2)

    def test_linked_listings_folder_is_refused(self):
        self.run_main("app/admin.py")
        listings = (
            self.root / "conformance" / "chapter23" / "listings"
        )
        kept = sorted(listings.iterdir())
        real = Path.is_symlink

        def linked(path):
            return path == listings or real(path)

        argv = ["check_listings.py", "23", "app/admin.py",
                "--root", str(self.root)]
        output = io.StringIO()
        with (offline(), mock.patch.object(sys, "argv", argv),
              mock.patch.object(Path, "is_symlink", linked),
              contextlib.redirect_stdout(output)):
            code = check_listings.main()
        self.assertEqual(code, 2)
        self.assertIn("is a link", output.getvalue())
        self.assertEqual(sorted(listings.iterdir()), kept)

    def test_unreadable_file_is_two(self):
        with mock.patch.object(
            check_listings, "check_file",
            side_effect=UnicodeDecodeError(
                "utf-8", b"", 0, 1, "bad"
            ),
        ):
            code, output = self.run_main("app/admin.py")
        self.assertEqual(code, 2)
        self.assertIn("STOP: a named file could not be read",
                      output)

    def test_nothing_printed_is_two(self):
        code, output = self.run_main("README.md")
        self.assertEqual(code, 2)
        self.assertIn("STOP", output)

    def test_unreadable_book_is_two(self):
        def broken(url):
            raise UnicodeDecodeError("utf-8", b"", 0, 1, "bad")

        code, output = self.run_main(
            "app/admin.py", fetch=broken
        )
        self.assertEqual(code, 2)
        self.assertIn("STOP: the book could not be read", output)


if __name__ == "__main__":
    unittest.main()
