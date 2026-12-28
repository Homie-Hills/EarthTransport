"""Exercise a self-contained atlas with locally installed Playwright Chromium.

Pass a generated HTML path or use --pilot to render the previous network in memory.
"""

import argparse
import os
import subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def check(page, html, pilot):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_content(html)
    page.wait_for_function("window.document.querySelector('#counts').textContent.length > 0", timeout=5000)
    counts = page.evaluate("totals")
    assert counts[1] == 1254 and (counts[0] == 0) == pilot, counts
    assert not page.evaluate(
        "document.querySelector('aside').scrollWidth > document.querySelector('aside').clientWidth"
    )
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#country").select_option("PL")
    assert "27 named" in page.locator("#counts").inner_text() or not pilot
    page.locator("#search").fill("Suwalki")
    page.locator("#matches button").first.click()
    assert page.locator("#title").inner_text() == "Suwałki"
    page.locator("#search").fill("EPBK")
    page.locator("#matches button").first.click()
    assert page.locator("#use").is_hidden()
    page.locator("#country").select_option("")
    page.locator("#from").fill("Vilnius")
    page.locator("#fromList button").first.click()
    page.locator("#to").fill("Bialystok")
    page.locator("#toList button").first.click()
    page.locator("#go").click()
    assert page.locator("#stops button").count() > 10
    page.locator("#swap").click()
    assert page.locator("#from").input_value() == "Białystok"
    page.locator("#to").fill("Gavys")
    page.locator("#toList button").first.click()
    page.locator("#go").click()
    assert "separate" in page.locator("#trip").inner_text()
    page.locator("#depots").select_option(label="Białystok · PL")
    assert "Tested in 0.8" in page.locator("#info").inner_text()
    if not pilot:
        for destination in ["Dresden Hbf", "Frankfurt (Oder)", "Ostrava hlavní nádraží", "Žilina"]:
            reachable = page.evaluate(
                """destination => {
                    const path = shortest(stationByName.get('Rīga Centrālā'), stationByName.get(destination));
                    return path && path[1].some(i => links[i][2]) && path[1].some(i => !links[i][2]);
                }""",
                destination,
            )
            assert reachable, destination
        page.locator("#from").fill("Białystok")
        page.locator("#fromList button").first.click()
        target = page.evaluate(
            "named.find(t=>!t.tested && shortest(stationByName.get('Białystok'),t.i))?.name"
        )
        assert target
        page.locator("#to").fill(target)
        page.locator("#toList button").first.click()
        page.locator("#go").click()
        assert page.evaluate("route.some(i=>!places[i].tested)")
    assert not errors, errors
    print(page.viewport_size, counts[1], "tested sections,", counts[0], "planned sections")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", nargs="?", type=Path, default=ROOT / "Central.html")
    parser.add_argument("--pilot", action="store_true")
    args = parser.parse_args()
    if args.pilot:
        python = Path(os.environ["LOCALAPPDATA"]) / "EarthTransport/BuildLV/env/Scripts/python.exe"
        html = subprocess.check_output(
            [
                python,
                "-B",
                "-X",
                "utf8",
                "-c",
                'from atlas import render, PILOT; print(render(PILOT / "data"))',
            ],
            cwd=ROOT,
        ).decode("utf8")
    else:
        html = args.html.read_text(encoding="utf8")
    with sync_playwright() as session:
        browser = session.chromium.launch()
        for width, height in ((1150, 765), (390, 844), (320, 640), (667, 375)):
            page = browser.new_page(viewport={"width": width, "height": height}, offline=True)
            check(page, html, args.pilot)
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
