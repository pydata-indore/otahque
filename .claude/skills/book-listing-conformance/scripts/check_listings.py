"""Compare repository files with the listings a chapter prints.

Usage, beside manage.py:

    python .claude/skills/book-listing-conformance/scripts/\
check_listings.py 23 accounts/admin.py config/tests.py

The script reads the chapter's pages on https://otahque.tech,
keeps every listing labelled with a file path, and checks each
named file against them. It writes report.md, report.json and
the extracted listings to conformance/chapterNN/ (ignored by
Git). Exit codes: 0 no difference, 1 differences found or a
named file the book does not print, 2 the book could not be read
or prints none of the named files. Name a file the ticket does
not need printed with --not-printed PATH; it is then listed on a
NOTE line and does not change the exit code. With --base REF,
every line added since REF that no listing prints is reported
too, which catches extra code in a file the book prints only in
fragments.
"""

import argparse
import difflib
import html
import http.client
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

SITE = "https://otahque.tech/chapters/"
LISTING = re.compile(
    r'<p class="code-label code-label--file"[^>]*>(.*?)</p>'
    r'\s*<pre class="code-listing code-listing--file"[^>]*>'
    r"<code>(.*?)</code></pre>",
    re.DOTALL,
)
TAG = re.compile(r"<[^>]+>")
LIMIT = 65


def fetch(url):
    """Return the text of one page of the published book."""
    request = urllib.request.Request(
        url, headers={"User-Agent": "otahque-conformance"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8")


def text_of(fragment):
    """Return markup as plain text, tags removed."""
    return html.unescape(TAG.sub("", fragment))


def chapter_pages(chapter):
    """Return (section, html) pairs in reading order.

    The site prints a chapter on one page, /chapters/chapterNN/,
    with a <section aria-labelledby="section-N-M"> per section.
    Older builds split it into section pages, linked from
    chapterNN.html; those are read when the page links them.
    """
    name = f"chapter{chapter:02d}"
    index = fetch(f"{SITE}{name}.html")
    pattern = (
        rf'href="({name}/section-{chapter}-' r'(\d+)\.html)"'
    )
    found = {}
    for link, number in re.findall(pattern, index):
        found[int(number)] = SITE + link
    if found:
        return [
            (found[key].rsplit("/", 1)[1].removesuffix(".html"),
             fetch(found[key]))
            for key in sorted(found)
        ]
    page = fetch(f"{SITE}{name}/")
    parts = re.split(
        r'(?=<section [^>]*aria-labelledby="section-)', page)
    pages = []
    for part in parts:
        match = re.match(
            r'<section [^>]*aria-labelledby='
            r'"(section-[\d-]+)"', part)
        if match:
            pages.append((match[1], part))
    return pages


def read_listings(pages):
    """Return every file listing, in book order."""
    listings = []
    for section, page in pages:
        for label, code in LISTING.findall(page):
            label = " ".join(text_of(label).split())
            path, _, note = label.partition(" (")
            listings.append({
                "number": len(listings) + 1,
                "section": section,
                "path": path,
                "qualifier": note.removesuffix(")"),
                "lines": text_of(code).splitlines(),
            })
    return listings


def align(listing, repo_lines):
    """Return the missing lines and the file lines it covers.

    Lines are compared after removing trailing spaces; a
    listing's blank lines are not counted. Each listing line is
    matched to at most one line of the file, in order.
    """
    wanted = [line.rstrip() for line in listing["lines"]]
    matcher = difflib.SequenceMatcher(
        None, wanted, repo_lines, autojunk=False
    )
    matched, covered = set(), set()
    for block in matcher.get_matching_blocks():
        matched.update(range(block.a, block.a + block.size))
        covered.update(range(block.b, block.b + block.size))
    missing = [
        line for index, line in enumerate(wanted)
        if index not in matched and line.strip()
    ]
    return missing, covered


HUNK = re.compile(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@")


def added_numbers(path, root, base, size):
    """Return the indexes of the file's lines added since base.

    A file Git does not track yet is new, so all its lines count.
    """
    tracked = subprocess.run(
        ["git", "ls-files", "--error-unmatch", "--", path],
        cwd=root, capture_output=True,
    ).returncode == 0
    if not tracked:
        return set(range(size))
    done = subprocess.run(
        ["git", "diff", "--unified=0", base, "--", path],
        cwd=root, capture_output=True, text=True,
        encoding="utf-8", check=True,
    )
    added = set()
    for line in done.stdout.splitlines():
        found = HUNK.match(line)
        if found:
            start = int(found.group(1)) - 1
            count = int(found.group(2) or 1)
            added.update(range(start, start + count))
    return added


def check_file(path, listings, root, base=None):
    """Return the result of comparing one file with the book."""
    own = [item for item in listings if item["path"] == path]
    result = {"path": path, "listings": [], "extra": None}
    target = root / path
    if not target.exists():
        result["status"] = "missing from the repository"
        return result
    if not own:
        result["status"] = "not printed"
        return result
    repo_lines = [
        line.rstrip() for line in
        target.read_text(encoding="utf-8").splitlines()
    ]
    aligned = {
        item["number"]: align(item, repo_lines) for item in own
    }
    for item in own:
        later = [
            other["number"] for other in own
            if other["number"] > item["number"]
            and "replaced" in other["qualifier"]
        ]
        result["listings"].append({
            "number": item["number"],
            "section": item["section"],
            "qualifier": item["qualifier"] or "whole file",
            "missing": aligned[item["number"]][0],
            "replaced_later_by": later,
        })
    printed = {
        line.rstrip() for item in own for line in item["lines"]
    }
    if base:
        # A line counts as printed only if a listing line was
        # matched to that very line, so a second copy of a
        # printed line is still reported.
        covered = set().union(
            *(found for _, found in aligned.values())
        )
        added = added_numbers(path, root, base, len(repo_lines))
        result["added_unprinted"] = [
            repo_lines[index] for index in sorted(added)
            if index < len(repo_lines)
            and repo_lines[index].strip()
            and index not in covered
        ]
    if any(not item["qualifier"] for item in own):
        result["extra"] = [
            line for line in repo_lines
            if line.strip() and line not in printed
        ]
    if path.endswith((".py", ".html")):
        result["long_lines"] = [
            number for number, line in enumerate(repo_lines, 1)
            if len(line) > LIMIT
        ]
    differs = any(item["missing"] for item in result["listings"])
    differs = differs or bool(result["extra"])
    differs = differs or bool(result.get("long_lines"))
    differs = differs or bool(result.get("added_unprinted"))
    result["status"] = "differs" if differs else "matches"
    return result


def write_report(chapter, pages, listings, results, out):
    """Write report.json, report.md and each listing to out."""
    old = out / "listings"
    # A link could point anywhere, so never write through one.
    for path in (out.parent, out, old):
        if path.is_symlink():
            raise OSError(f"{path} is a link; not using it")
    out.mkdir(parents=True, exist_ok=True)
    # An earlier run's listings would read as current evidence.
    if old.exists():
        for stale in old.glob("*.txt"):
            stale.unlink()
    for item in listings:
        slug = item["path"].replace("/", "__")
        name = f"{item['number']:03d}-{slug}.txt"
        (out / "listings").mkdir(exist_ok=True)
        (out / "listings" / name).write_text(
            "\n".join(item["lines"]) + "\n", encoding="utf-8"
        )
    data = {"chapter": chapter,
            "pages": [name for name, _ in pages],
            "files": results}
    (out / "report.json").write_text(
        json.dumps(data, indent=2), encoding="utf-8"
    )
    lines = [f"# Chapter {chapter} listing check", ""]
    lines += [f"Pages read: {len(pages)}, file listings: "
              f"{len(listings)}", ""]
    for result in results:
        lines.append(f"## {result['path']}: {result['status']}")
        for item in result["listings"]:
            state = "missing lines" if item["missing"] else "ok"
            where = f"{item['section']}, {item['qualifier']}"
            lines.append(
                f"- listing {item['number']} ({where}): {state}"
            )
            for line in item["missing"]:
                lines.append(f"    - `{line}`")
            if item["missing"] and item["replaced_later_by"]:
                later = item["replaced_later_by"]
                lines.append(
                    "    - a later listing replaces part of "
                    f"this file: {later}"
                )
        if result["extra"]:
            lines.append("- lines no listing prints:")
            lines += [
                f"    - `{line}`" for line in result["extra"]
            ]
        if result.get("added_unprinted"):
            lines.append("- lines added since the base that no "
                         "listing prints:")
            lines += [
                f"    - `{line}`"
                for line in result["added_unprinted"]
            ]
        if result.get("long_lines"):
            lines.append(
                f"- lines over {LIMIT} characters: "
                f"{result['long_lines']}"
            )
        lines.append("")
    (out / "report.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )
    return "\n".join(lines)


def main():
    """Run the comparison and return the exit code."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("chapter", type=int)
    parser.add_argument("files", nargs="+")
    parser.add_argument("--root", default=".")
    parser.add_argument(
        "--not-printed", action="append", default=[],
        metavar="PATH",
        help="a named file the ticket does not need printed",
    )
    parser.add_argument(
        "--base", metavar="REF",
        help="also report lines added since REF and not printed",
    )
    args = parser.parse_args()
    root = Path(args.root)
    out = root / "conformance" / f"chapter{args.chapter:02d}"
    try:
        pages = chapter_pages(args.chapter)
        listings = read_listings(pages)
    except (OSError, ValueError,
            http.client.HTTPException) as error:
        print(f"STOP: the book could not be read: {error}")
        return 2
    # A bad --base is a usage error, not a difference.
    if args.base and subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet",
         args.base + "^{commit}"],
        cwd=root, capture_output=True,
    ).returncode:
        print(f"STOP: --base {args.base} is not a commit.")
        return 2
    if not pages or not listings:
        print("STOP: the chapter prints no file listings.")
        return 2
    files = args.files + [
        path for path in args.not_printed
        if path not in args.files
    ]
    try:
        results = [
            check_file(path, listings, root, args.base)
            for path in files
        ]
    except (OSError, ValueError,
            subprocess.CalledProcessError) as error:
        print(f"STOP: a named file could not be read: {error}")
        return 2
    for result in results:
        if (result["status"] == "not printed"
                and result["path"] in args.not_printed):
            result["status"] = "not printed, as expected"
    try:
        report = write_report(
            args.chapter, pages, listings, results, out
        )
    except OSError as error:
        print(f"STOP: the evidence was not written: {error}")
        return 2
    print(report)
    unprinted = [
        r["path"] for r in results
        if r["status"].startswith("not printed")
    ]
    if unprinted:
        print("NOTE: not printed by the book: "
              + ", ".join(unprinted))
    if len(unprinted) == len(results):
        print("STOP: the book prints none of these files.")
        return 2
    bad = {"differs", "missing from the repository",
           "not printed"}
    return 1 if any(r["status"] in bad for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
