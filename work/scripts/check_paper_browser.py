"""Check real browser rendering and save public-only review screenshots."""
import json
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

import build_paper as paper

review = paper.PAPER / "review"
review.mkdir(exist_ok=True)
checks = []
with sync_playwright() as driver:
    executable = shutil.which("google-chrome") or shutil.which("chromium")
    options = {"executable_path": executable} if executable else {}
    browser = driver.chromium.launch(headless=True, **options)
    for name, width, height in [("desktop", 1440, 1000), ("mobile", 390, 844), ("narrow", 320, 740)]:
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto((paper.SITE / "index.html").as_uri(), wait_until="networkidle")
        page.emulate_media(reduced_motion="reduce")
        assert page.locator("h1").count() == 1
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name + " overflows"
        assert page.locator("img").evaluate_all("images => images.every(i => i.complete && i.naturalWidth > 0)"), name + " has an unloaded image"
        assert page.locator("table:not(.wide-table)").evaluate_all("tables => tables.every(t => t.scrollWidth <= t.parentElement.clientWidth + 1)"), name + " hides a compact table column"
        if name != "narrow":
            page.screenshot(path=str(review / (name + "_top.png")))
            for section in ("results", "recommendations", "acknowledgments"):
                page.locator("#" + section).scroll_into_view_if_needed()
                page.screenshot(path=str(review / (name + "_" + section + ".png")))
            for index, figure in enumerate(page.locator("figure").all(), start=1):
                figure.screenshot(path=str(review / (name + "_figure_" + str(index) + ".png")))
            page.locator("#recommendations table").last.screenshot(path=str(review / (name + "_action_counts.png")))
        if width < 821:
            page.locator(".mobile-contents summary").click()
            page.locator('.mobile-contents a[href="#results"]').click()
            assert page.url.endswith("#results")
        page.emulate_media(media="print")
        assert not page.locator(".site-header").is_visible()
        assert not errors, errors
        checks.append({"viewport": name, "width": width, "height": height,
                       "document_overflow": False, "images_loaded": True,
                       "page_errors": errors, "print_header_hidden": True})
        page.close()
    browser.close()
result = {"engine": "Chromium", "checks": checks,
          "screenshots": sorted(p.name for p in review.glob("*.png")),
          "physical_phone_test_performed": False}
(paper.ROOT / "work/outputs/paper_browser_checks.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, indent=2))
