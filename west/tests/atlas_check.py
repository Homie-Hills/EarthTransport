"""Validate the self-contained national atlas, including command text and searches."""
from pathlib import Path
from playwright.sync_api import sync_playwright

html=(Path(__file__).resolve().parents[1]/"CentralEurope.html").read_text(encoding="utf8")
with sync_playwright() as p:
    browser=p.chromium.launch()
    for width,height in ((1280,780),(390,844)):
        page=browser.new_page(viewport=dict(width=width,height=height),offline=True)
        errors=[]
        page.on("pageerror",lambda err:errors.append(str(err)))
        page.set_content(html)
        page.wait_for_function("document.querySelector('#counts').textContent.length>0")
        for target in ("Berlin Hauptbahnhof","Praha hlavní nádraží","Bratislava hlavná stanica","Garmisch-Partenkirchen","Niebüll","Plesná"):
            assert page.evaluate("t=>!!shortest(stationByName.get('Rīga Centrālā'),stationByName.get(t))", target),target
        page.evaluate("()=>{document.getElementById('from').value='Rīga Centrālā';document.getElementById('to').value='Berlin Hauptbahnhof';go()}")
        legs=[text.removeprefix("/etbuild ").split(" > ") for text in page.locator("#buildRoute code").all_text_contents()]
        assert len(legs)>1 and legs[0][0]=="Rīga Centrālā" and legs[-1][1]=="Berlin Hauptbahnhof"
        assert all(a[1]==b[0] for a,b in zip(legs,legs[1:]))
        assert all(page.evaluate("([a,b])=>shortest(stationByName.get(a),stationByName.get(b))[1].length",part)<=255 for part in legs)
        for city in ("Falkensee","Seegefeld"):
            key="from" if city=="Falkensee" else "to"
            page.locator("#"+key).fill(city)
            page.locator("#"+key+"List button").first.click()
        page.locator("#go").click()
        assert page.locator("#buildRoute").text_content()=="/etbuild Falkensee > Seegefeld"
        page.locator("#search").fill("LZPP")
        page.locator("#matches button").first.click()
        assert page.locator("#buildSite").text_content()=="/etbuild LZPP"
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert page.evaluate("document.querySelector('aside').scrollWidth<=document.querySelector('aside').clientWidth")
        assert not errors,errors
        print(width,height,"OK",page.evaluate("totals"))
        page.close()
    browser.close()
