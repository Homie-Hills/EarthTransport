"""Exercise every row, all visibility controls and tablet/phone widths offline."""

import json
from pathlib import Path

from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
routes = json.loads((root / "results/traces.json").read_bytes())
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width in [1160, 390]:
        page = browser.new_page(viewport={"width": width, "height": 900}, offline=True)
        errors = []
        page.on("pageerror", lambda err, errors=errors: errors.append(str(err)))
        page.goto((root / "Automatic.html").as_uri())
        assert page.locator("tbody tr").count() == len(routes)
        chosen = page.locator("#route")
        for i, row in enumerate(routes):
            chosen.select_option(index=i)
            assert page.locator("#name").text_content() == row["start"] + " → " + row["end"]
            assert page.locator("#review").text_content() == " · ".join(row["flags"])
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), row["start"]
        j = next(i for i, row in enumerate(routes) if row["spans"])
        page.locator("tbody button").nth(j).click()
        assert chosen.input_value() == str(j)
        canvas = page.locator("#plot")
        for layer in ("guide", "built", "structure"):
            before = canvas.evaluate("el=>el.toDataURL().length")
            page.locator("#" + layer).uncheck()
            assert before != canvas.evaluate("el=>el.toDataURL().length")
            page.locator("#" + layer).check()
        assert not errors, errors
        page.evaluate("scrollTo(0,0)")
        page.screenshot(path=str(root / f".work/automatic-{width}.png"))
        page.close()
        print("Passed", width, len(routes), "routes")
    browser.close()
