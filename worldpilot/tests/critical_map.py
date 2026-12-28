"""Check offline Critical.html, or render the local template against a supplied JSON preview."""

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def open_report(page, path):
    if path.suffix == ".json":
        doc = (ROOT / "critical.in.html").read_text(encoding="utf8")
        data = path.read_text(encoding="utf8").replace("<", r"\u003c")
        page.set_content(doc.replace("__DATA__", data))
    else:
        page.goto(path.as_uri())
    return json.loads(page.locator("#data").text_content())


# Exercise the route buttons in the browser. Keep the full catalogue and canvas
# bytes off the Playwright transport during the per-section loop.
ALL = """() => {
 const {rows}=JSON.parse(document.querySelector('#data').textContent);
 const items=document.querySelectorAll('#results button');
 const errors=[];
 const get=id=>document.getElementById(id);
 const visible=id=>get(id).getClientRects().length>0;
 for(let i=0;i<rows.length;i++){
   items[i].click();
   const r=rows[i];
   const check=(ok,reason)=>{if(!ok)errors.push([r.index,reason])};
   check(items[i].getAttribute('aria-current')==='true','selected');
   check(get('name').textContent===r.request.replace(' > ',' → '),'station order');
   check(get('badge').textContent===r.status,'status');
   check(get('spans').children.length===r.spans.length,'spans');
   check(visible('profile')===!!r.live?.length,'profile');
   check(get('plan').width>0&&get('plan').height>0,'plan');
   for (const [k,n] of [['prior',0],['now',1],['live',2]]){
     check(get(k).disabled===!r[k]?.length,k+' availability');
     check((get('metrics').rows[n].cells[1].textContent!=='—')===!!r[k]?.length,k+' distance');
   }
   check(get('impact').textContent.includes(r.impact.toLocaleString('en-US')),'impact');
   check(document.documentElement.scrollWidth<=innerWidth,'page overflow');
   check(get('detail').scrollWidth<=get('detail').clientWidth+1,'detail overflow');
 }
 return errors;
}"""


def exercise(page, path, width):
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("request", lambda req: errors.append(req.url) if req.url.startswith("http") else None)
    doc = open_report(page, path)
    stats, rows = doc["stats"], doc["rows"]
    assert len(rows) == stats["total"] == len({r["index"] for r in rows}) == 649
    for field, metric in [("prior", "modelBefore"), ("now", "modelAfter"), ("live", "driven")]:
        assert sum(bool(r[field]) for r in rows) == stats[metric]
    loc = page.locator
    items = loc("#results button")
    assert items.count() == len(rows)
    initial = loc("#name").text_content()
    changed = [r for r in rows if r["live"] and r["now"] and r["prior"] != r["now"]]
    if changed:
        assert initial in [r["request"].replace(" > ", " → ") for r in changed]
    if stats["driven"]:
        assert loc("#profile").is_visible()
        loc("#profile").hover()
        assert "elevation" in loc("#readout").text_content()
    for layer in ("guide", "mapped", "prior", "now", "live"):
        control = loc("#" + layer)
        if not control.is_enabled():
            continue
        image = loc("#plan").evaluate("c=>c.toDataURL()")
        control.uncheck()
        assert image != loc("#plan").evaluate("c=>c.toDataURL()"), layer
        control.check()
    span = loc("#spans button").first
    span.click()
    assert span.get_attribute("aria-pressed") == "true"
    span.click()
    assert span.get_attribute("aria-pressed") == "false"
    nav = "#next" if loc("#next").is_enabled() else "#prev"
    loc(nav).click()
    assert initial != loc("#name").text_content()

    def browse():
        if not loc("#catalog").evaluate("el=>el.open"):
            loc("#browse").click()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")

    browse()
    loc("#priority").check()
    top = max(rows, key=lambda r: (r["impact"], -r["index"]))
    assert items.first.get_attribute("data-index") == str(top["index"])
    assert loc("#name").text_content() == top["request"].replace(" > ", " → ")
    loc("#priority").uncheck()
    for key in ["region", "status"]:
        for value in sorted({r[key] for r in rows}):
            loc("#" + key).select_option(value)
            assert items.count() == sum(r[key] == value for r in rows)
        loc("#" + key).select_option("")
    if any("evidence" in r for r in rows):
        for k,n in {"changed":11,"recovered":12,"loss":3,"small":379,
                    "review":sum(any(not a["short"] and not a["supported"] for a in r.get("evidence",[])) for r in rows),
                    "physical":sum(any(a["supported"] for a in r.get("evidence",[])) for r in rows)}.items():
            loc("#scope").select_option(k)
            assert items.count()==n,(k,items.count(),n)
        loc("#scope").select_option("")
    loc("#only").check()
    assert items.count() == stats["driven"]
    loc("#clear").click()
    loc("#search").fill("nonexistent trial pair")
    assert loc("#empty").is_visible() and not loc("#detail").is_visible()
    loc("#search").fill(str(rows[-1]["index"]))
    assert items.count() == 1
    items.first.click()
    assert loc("#name").text_content() == rows[-1]["request"].replace(" > ", " → ")
    browse()
    loc("#clear").click()
    assert items.count() == 649
    assert not (problems := page.evaluate(ALL)), problems[:10]
    assert not errors, errors
    print(width, "px passed", len(rows), "sections,", stats["driven"], "driven")


if __name__ == "__main__":
    path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "Critical.html"
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for width in (1360, 390, 320):
            page = browser.new_page(viewport={"width": width, "height": 880}, offline=True)
            exercise(page, path, width)
            page.close()
        browser.close()
