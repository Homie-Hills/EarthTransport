"""Exercise all station pairs and both chart layers in the offline crossing review."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
report = json.loads((root / "results/fit.json").read_bytes())
cases = [(t["seed"], r) for t in report["trials"] for r in t["sections"]]
assert len(cases) == 26
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width in [1160, 390]:
        page = browser.new_page(viewport={"width": width, "height": 900}, offline=True)
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto((root / "Crossings.html").as_uri())
        assert page.locator("#all tbody tr").count() == len(cases)
        chosen = page.locator("#route")
        default = chosen.input_value()
        for i, (seed, row) in enumerate(cases):
            chosen.select_option(index=i)
            title = page.locator("#name").text_content()
            assert sorted(title.split(" → ")) == row["pair"]
            assert str(seed) in page.locator("#location").text_content()
            assert page.locator("#spans tbody tr").count() == max(1,len(row["spans"]))
            assert page.locator("#old").is_visible() == (i < 10)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (width, title)
            assert "undefined" not in page.locator("body").inner_text()
        page.locator("#all button").nth(0).click()
        assert chosen.input_value() == "0"
        chosen.select_option(default)
        canvas = page.locator("#plan")
        for layer in ("guide", "old", "newRail", "cross"):
            before = canvas.evaluate("el=>el.toDataURL()")
            page.locator("#" + layer).uncheck()
            assert before != canvas.evaluate("el=>el.toDataURL()")
            page.locator("#" + layer).check()
        page.locator("#profile").hover()
        assert "elevation" in page.locator("#readout").text_content()
        assert not errors, errors
        page.mouse.move(0,0)
        page.evaluate("scrollTo(0,0)")
        page.screenshot(path=str(root / f".work/crossings-{width}.png"))
        page.close()
        print("Passed", width, len(cases), "sections")
    browser.close()
