from pathlib import Path

from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width in [1120, 390]:
        page = browser.new_page(viewport={"width": width, "height": 840}, offline=True)
        errors = []
        page.on("pageerror", lambda err, errors=errors: errors.append(str(err)))
        page.goto((root / "Terrain.html").as_uri())
        assert not errors, errors
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        if width == 1120:
            page.screenshot(path=str(root / ".work/map.png"), full_page=True)
        for layer, canvas in (("old", "tas"), ("new", "hk"), ("guide", "airport")):
            selector = page.locator("#" + canvas)
            before = selector.evaluate("el=>el.toDataURL().length")
            page.locator("#" + layer).uncheck()
            assert before != selector.evaluate("el=>el.toDataURL().length")
            page.locator("#" + layer).check()
            assert not errors, errors
        page.close()
        print("Passed", width)
    browser.close()
