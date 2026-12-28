from pathlib import Path

from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width in (1200, 390):
        page = browser.new_page(viewport={"width": width, "height": 860}, offline=True)
        errors = []
        page.on("pageerror", lambda err, errors=errors: errors.append(str(err)))
        page.goto((root / "ScaleLookup.html").as_uri())
        assert page.locator("#rows tr").count() == 5, errors
        assert "Deferred" in page.locator("#rows tr").last.inner_text()
        if width == 1200:
            page.screenshot(path=str(root / ".work" / "lookup.png"))
        for term in ("EYVI", "Rīga Centrālā", "Hämerten", "Mettlach", "Špičák"):
            page.locator("#q").fill(term)
            assert term in page.locator("#command").inner_text()
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            if term == "Hämerten":
                assert "Shared" in page.locator("#rows tr").last.inner_text()
        page.locator("#q").fill("not a real railway 9x00")
        assert page.locator("article").is_hidden()
        assert not errors, errors
        print("Passed", width)
        page.close()
    browser.close()
