"""Validate the generated paper and optionally verify/record its live URL."""
from __future__ import annotations

import argparse
import json
import re
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse, unquote
from urllib.request import Request, urlopen

import build_paper as paper


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = []
        self.assets = []
        self.headings = []
        self.images = []
        self.forbidden = []
        self.lang = None

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if "id" in attrs:
            if attrs["id"] in self.ids:
                raise ValueError("Duplicate HTML id.")
            self.ids.add(attrs["id"])
        if tag == "html":
            self.lang = attrs.get("lang")
        if tag in {"script", "iframe", "form", "object", "embed"}:
            self.forbidden.append(tag)
        if re.fullmatch("h[1-6]", tag):
            self.headings.append(int(tag[1]))
        if tag == "a":
            self.links.append(attrs.get("href", ""))
        if tag in {"img", "source", "link"}:
            source = attrs.get("src") or attrs.get("srcset") or attrs.get("href")
            if source:
                self.assets.append(source)
        if tag == "img":
            self.images.append(attrs)
        if tag == "th" and attrs.get("scope") != "col":
            raise ValueError("Table column header lacks scope.")


def check():
    evidence = paper.load_evidence()
    doc = paper.manuscript()
    expected = ["abstract", "introduction", "data", "methodology", "results",
                "limitations", "recommendations", "reproducibility", "acknowledgments"]
    if [s["id"] for s in doc["sections"]] != expected:
        raise ValueError("All nine sections must remain in the required order.")
    abstract = paper.section_markdown("abstract", evidence)
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", abstract.strip())
    if len(sentences) != 5:
        raise ValueError(f"Abstract must have five sentences; found {len(sentences)}.")
    page = (paper.SITE / "index.html").read_text(encoding="utf-8")
    if "{{" in page or "PASTE-" in page or "<!-- TODO" in page:
        raise ValueError("Unresolved manuscript placeholder.")
    parser = Page()
    parser.feed(page)
    if parser.lang != "en" or parser.headings.count(1) != 1 or parser.forbidden:
        raise ValueError("Unexpected page structure or active content.")
    if not set(expected) <= parser.ids:
        raise ValueError("Required paper sections are missing.")
    if any(b > a + 1 for a, b in zip(parser.headings, parser.headings[1:])):
        raise ValueError("Heading levels skip a rank.")
    allowed_hosts = {"github.com", "huggingface.co", "flyrank.ai", "scikit-learn.org"}
    for link in parser.links:
        if link.startswith("#"):
            if unquote(link[1:]) not in parser.ids:
                raise ValueError("Broken internal section link.")
        else:
            parsed = urlparse(link)
            if parsed.scheme != "https" or parsed.hostname not in allowed_hosts:
                raise ValueError("Unexpected external link; review public safety.")
    for path in parser.assets:
        if urlparse(path).scheme or path.startswith("/"):
            raise ValueError("All page assets must use relative paths.")
        resolved = (paper.SITE / path).resolve()
        if not resolved.is_relative_to(paper.SITE.resolve()) or not resolved.is_file():
            raise ValueError("Missing or out-of-directory asset.")
    if not parser.images or any(not image.get("alt") for image in parser.images):
        raise ValueError("All figures require meaningful text alternatives.")
    if "https://flyrank.ai/" not in parser.links:
        raise ValueError("Required FlyRank data credit is missing.")
    if "Built on the FlyRank ML Internship dataset" not in page:
        raise ValueError("Required data-credit wording is missing.")
    for value in ("54.4%", "50.4%", "33.72%", "136", "114", "75,526", "37"):
        if value not in page:
            raise ValueError("Expected evidence display is missing.")
    expected_files = {"index.html", "style.css", "favicon.svg", ".nojekyll",
                      "assets/precision_mean.svg", "assets/precision_mean_mobile.svg",
                      "assets/precision_folds.svg", "assets/precision_folds_mobile.svg"}
    actual_files = {str(p.relative_to(paper.SITE)) for p in paper.SITE.rglob("*") if p.is_file()}
    if actual_files != expected_files:
        raise ValueError("Unexpected files in the public deployment directory.")
    secrets = re.compile(r"(?:hf_[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|"
                         r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY|"
                         r"(?:client|content)_[0-9a-f]{12,})")
    for path in paper.SITE.rglob("*"):
        if path.is_file() and secrets.search(path.read_text(encoding="utf-8")):
            raise ValueError("A credential or record-level identifier pattern appeared in the site.")
    forbidden_data = {".csv", ".parquet", ".feather", ".zip", ".ipynb"}
    if any(p.suffix in forbidden_data for p in paper.SITE.rglob("*")):
        raise ValueError("The public artifact must not include datasets or source notebooks.")
    return {
        "sections": len(expected), "abstract_sentences": len(sentences),
        "figures": len(parser.images), "public_files": len(actual_files),
        "source_evidence": "saved Week-6 execution, verified against aggregate receipt",
        "playbook_status": evidence["playbook"]["status"],
        "browser_checks": "Recorded separately in work/outputs/paper_browser_checks.json",
        "physical_phone_test_performed": False,
    }


def verify_live_url(url, record=False):
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname or "\n" in url or "\r" in url:
        raise ValueError("Deployment URL must be one HTTPS URL.")
    local_page = (paper.SITE / "index.html").read_bytes()
    last_error = None
    for attempt in range(6):
        try:
            request = Request(url, headers={"User-Agent": "CapstonePublicationCheck/1.0",
                                           "Cache-Control": "no-cache"})
            with urlopen(request, timeout=30) as response:
                final_url = response.geturl()
                remote = response.read(len(local_page) + 4096)
                if response.status != 200 or remote != local_page:
                    raise ValueError("Live page does not match the checked publication artifact.")
            if urlparse(final_url).scheme != "https":
                raise ValueError("Live page redirected away from HTTPS.")
            if record:
                destination = paper.ROOT / "submission/paper_url.txt"
                destination.write_text(final_url + "\n", encoding="utf-8")
                if destination.read_text().splitlines() != [final_url]:
                    raise ValueError("Submission URL did not round-trip as one line.")
            return final_url
        except Exception as error:
            last_error = error
            if attempt < 5:
                time.sleep(10)
    raise RuntimeError("Could not verify the deployed paper; submission URL was not recorded.") from last_error


if __name__ == "__main__":
    arguments = argparse.ArgumentParser()
    arguments.add_argument("--live-url")
    arguments.add_argument("--record-url", action="store_true")
    args = arguments.parse_args()
    report = check()
    output = paper.ROOT / "work/outputs/paper_checks.json"
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    if args.live_url:
        print("Verified public URL:", verify_live_url(args.live_url, args.record_url))
    elif args.record_url:
        raise ValueError("--record-url requires a verified --live-url.")
