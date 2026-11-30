import asyncio, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app"
SHOTS = ROOT / "shots"
SHOTS.mkdir(exist_ok=True)

MOCK = """
window.__db = {};
const subs = [];
const emit = () => { const docs = Object.entries(window.__db).map(([id, d]) => ({id, data: () => JSON.parse(JSON.stringify(d))})); subs.forEach(f => f({docs})); };
window.claude = { use: async (n) => {
  await new Promise(r => setTimeout(r, 300));
  if (n === 'db') return {
    collection: () => ({ onSnapshot: (cb) => { subs.push(cb); setTimeout(emit, 50); return () => {}; } }),
    doc: (p) => ({ set: async (d) => { window.__db[p.split('/')[1]] = d; setTimeout(emit, 30); },
                   delete: async () => { delete window.__db[p.split('/')[1]]; setTimeout(emit, 30); } }) };
  if (n === 'sample') { const s = async () => ({text: '{}'}); s.limits = async () => ({images: true});
    s.json = async () => ({cards: [{code: '23', name: 'Jurriën Timber', variant: 'gold'}, {code: '', name: 'Haaland', team: 'Manchester City'}]}); return s; }
  return null; } };
"""

async def main():
    srv = subprocess.Popen([sys.executable, "-m", "http.server", "8765", "-d", str(APP)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)
    errors = []
    try:
        async with async_playwright() as p:
            engine = os.environ.get("BROWSER", "chromium")  # chromium or webkit (Safari's engine)
            print("browser:", engine)
            b = await (p.chromium.launch(executable_path=os.environ.get("CHROME_PATH") or None, args=["--no-sandbox"]) if engine == "chromium" else p.webkit.launch())
            ctx = await b.new_context(service_workers="block", viewport={"width": 390, "height": 844}, device_scale_factor=2)
            pg = await ctx.new_page()
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.on("console", lambda m: m.type == "error" and errors.append(m.text))
            outside = []  # privacy: the page must not contact any other host (fonts are self-hosted)
            pg.on("request", lambda r: not r.url.startswith(("http://localhost:8765/", "data:", "blob:")) and outside.append(r.url))
            await pg.add_init_script(MOCK)
            await pg.goto("http://localhost:8765/index.html")
            await pg.wait_for_selector("#welcome:not(.hide)", timeout=8000)
            await pg.click("#welcomeForm button")  # empty name: form must stay, no blank screen
            assert await pg.is_visible("#welcome") and await pg.is_hidden("#main")
            await pg.screenshot(path=str(SHOTS)+"/01_welcome.png")
            await pg.evaluate("document.fonts.ready")
            assert await pg.evaluate("""[...document.fonts].some(f => f.family.replace(/["']/g, '') === 'Barlow Condensed' && f.status === 'loaded')"""), "fonts not loaded"
            await pg.fill("#welcomeName", "Lena"); await pg.click("#welcomeForm button")
            await pg.wait_for_selector("#main:not(.hide)")
            await pg.fill("#entry", "23 147 LE-3 GH 1 999 10-12 23 aoh5")
            await pg.click("#entryBtn")
            print("feedback:", await pg.inner_text("#fb"))
            print("count:", await pg.inner_text("#bigCount"))
            await pg.screenshot(path=str(SHOTS)+"/02_entered.png")
            # tap a missing tile -> adds
            await pg.click('.t[data-c="30"]')
            print("after tap:", await pg.inner_text("#bigCount"))
            # tap owned tile -> dialog, add parallel
            await pg.click('.t[data-c="23"]')
            await pg.click('[data-par="gold"]'); await pg.click("#dPlus")
            print("dialog count:", await pg.inner_text("#dCount"))
            await pg.screenshot(path=str(SHOTS)+"/03_dialog.png")
            await pg.click("#dClose")
            # undo
            await pg.fill("#entry", "40"); await pg.click("#entryBtn"); await pg.click("#undo")
            print("after undo:", await pg.inner_text("#bigCount"), "|", await pg.inner_text("#fb"))
            # filter dup
            await pg.click('[data-f="dup"]')
            print("dup tiles:", await pg.eval_on_selector_all(".t", "els=>els.map(e=>e.dataset.c)"))
            await pg.click('[data-f="all"]')
            # scan
            await pg.set_input_files("#scanFile", str(SHOTS)+"/01_welcome.png")
            await pg.wait_for_selector("#scanDlg[open]", timeout=8000)
            await pg.screenshot(path=str(SHOTS)+"/04_scan.png")
            await pg.select_option('[data-scan="1"]', index=1)
            await pg.check('[data-chk="1"]')
            await pg.click("#scanOk")
            print("after scan:", await pg.inner_text("#fb"))
            # second kid + sibling trade
            await pg.click("#addKid"); await pg.wait_for_timeout(1200)  # a sync snapshot lands meanwhile; form must stay open
            await pg.fill("#welcomeName", "Max"); await pg.click("#welcomeForm button")
            assert "Max" in await pg.inner_text("#kids")
            await pg.fill("#entry", "10 11 11 500"); await pg.click("#entryBtn")
            await pg.click('[data-v="trade"]')
            print("swap:", (await pg.inner_text("#swapText"))[:300])
            print("sib:", (await pg.inner_text("#sib"))[:300])
            await pg.screenshot(path=str(SHOTS)+"/05_trade.png", full_page=True)
            # Adrenalyn set
            await pg.click('[data-v="coll"]'); await pg.click('[data-set="ax2027"]')
            await pg.fill("#entry", "7 1015 XXL7 PLA3 aut-haa mom1"); await pg.click("#entryBtn")
            print("ax:", await pg.inner_text("#fb"), "|", await pg.inner_text("#bigCount"))
            await pg.screenshot(path=str(SHOTS)+"/06_ax.png")
            await pg.click('[data-v="opts"]')
            await pg.screenshot(path=str(SHOTS)+"/07_opts.png", full_page=True)
            assert not outside, outside
            print("db docs:", list((await pg.evaluate("window.__db")).keys()))
            # reload -> persisted
            await pg.reload(); await pg.wait_for_selector("#main:not(.hide)", timeout=8000); await pg.wait_for_timeout(1000)
            print("after reload status:", await pg.inner_text("#status"), "|", await pg.inner_text("#kids"))
            # desktop + dark
            pg2 = await (await b.new_context(service_workers="block", viewport={"width": 1100, "height": 900}, color_scheme="dark")).new_page()
            pg2.on("pageerror", lambda e: errors.append(str(e)))
            await pg2.add_init_script(MOCK)
            await pg2.goto("http://localhost:8765/index.html")
            await pg2.wait_for_selector("#welcome:not(.hide)", timeout=8000)
            await pg2.fill("#welcomeName", "Lena"); await pg2.click("#welcomeForm button")
            await pg2.fill("#entry", "1-40 52 52 99 128 146"); await pg2.click("#entryBtn")
            await pg2.screenshot(path=str(SHOTS)+"/08_desktop_dark.png")
            # public site: no checklist on the server -> load the file once per device
            ctx3 = await b.new_context(service_workers="block", viewport={"width": 390, "height": 844})
            await ctx3.route("**/data/checklists.json", lambda r: r.fulfill(status=404, body=""))
            pg3 = await ctx3.new_page()
            pg3.on("pageerror", lambda e: errors.append(str(e)))
            await pg3.goto("http://localhost:8765/index.html")
            await pg3.wait_for_selector("#needSets:not(.hide)", timeout=15000)
            assert await pg3.is_hidden("#welcome") and await pg3.is_hidden("#main")
            await pg3.screenshot(path=str(SHOTS)+"/09_need_sets.png")
            bad = SHOTS / "bad.json"; bad.write_text('{"v":1,"kids":[]}')
            await pg3.set_input_files("#setsFile", str(bad))
            await pg3.wait_for_function("document.querySelector('#needSets .setsMsg').textContent.includes('keine Checklisten')", timeout=5000)
            await pg3.set_input_files("#setsFile", str(APP / "data" / "checklists.json"))
            await pg3.wait_for_selector("#welcome:not(.hide)")
            assert await pg3.is_hidden("#needSets")
            await pg3.reload(); await pg3.wait_for_selector("#welcome:not(.hide)", timeout=15000)
            await pg3.fill("#welcomeName", "Lena"); await pg3.click("#welcomeForm button")
            await pg3.fill("#entry", "23"); await pg3.click("#entryBtn")
            print("from file:", await pg3.inner_text("#bigCount"), "|", await pg3.inner_text("#credits"))
            await pg3.fill("#entry", "24"); await pg3.press("#entry", "Enter"); await pg3.reload()  # reload right after a change
            await pg3.wait_for_selector("#main:not(.hide)", timeout=15000)
            assert "2 / 559" in await pg3.inner_text("#bigCount"), await pg3.inner_text("#bigCount")
            await pg3.click("#modeSub"); await pg3.fill("#entry", "24"); await pg3.press("#entry", "Enter"); await pg3.click("#modeAdd")
            # backup to a file, then restore it on a "new device" from the welcome screen
            assert "Sicherung machen" in await pg3.inner_text("#status")
            await pg3.click('.tabs [data-v="opts"]')
            async with pg3.expect_download() as dl:
                await pg3.click("#saveFile")
            bak = SHOTS / "backup.json"; await (await dl.value).save_as(str(bak))
            assert "heute" in await pg3.inner_text("#bakInfo") and "Sicherung machen" not in await pg3.inner_text("#status")
            await pg3.screenshot(path=str(SHOTS)+"/10_backup.png", full_page=True)
            await pg3.evaluate("localStorage.removeItem('sa-kids')"); await pg3.reload()
            await pg3.wait_for_selector("#welcome:not(.hide)", timeout=15000)
            await pg3.set_input_files("#backupFile", str(bad))
            assert "keine Sicherung" not in await pg3.inner_text("#welcome .impMsg")  # bad.json has kids:[] -> valid, empty
            await pg3.set_input_files("#backupFile", str(SHOTS / "01_welcome.png"))
            await pg3.wait_for_function("document.querySelector('#welcome .impMsg').textContent.includes('nicht nach einer Sicherung')", timeout=5000)
            await pg3.set_input_files("#backupFile", str(bak))
            await pg3.wait_for_selector("#main:not(.hide)")
            print("restored:", await pg3.inner_text("#kids"), "|", await pg3.inner_text("#bigCount"))
            assert "Lena" in await pg3.inner_text("#kids") and "1 / 559" in await pg3.inner_text("#bigCount")
            # team colours, rarity, celebration
            t23 = pg3.locator('.t[data-c="23"]')
            assert "tc" in await t23.get_attribute("class") and "--t1:#ef0107" in await t23.get_attribute("style")
            assert "r3" in await pg3.locator('.t[data-c="ENBF"]').get_attribute("class")
            assert "super selten · 1:2160 Packs" in await pg3.text_content("details:has(.t[data-c='ENBF']) summary")  # off-screen sections are skipped by content-visibility
            await pg3.fill("#entry", "BN1 T1"); await pg3.click("#entryBtn")
            assert "Exklusiv komplett!" in await pg3.inner_text("#fb")
            assert await pg3.locator(".confetti").count() == 1
            assert "new" in await pg3.locator('.t[data-c="BN1"]').get_attribute("class")
            await pg3.fill("#entry", "EN-BF 120"); await pg3.click("#entryBtn"); await pg3.wait_for_timeout(2700)
            assert await pg3.locator(".confetti").count() == 0
            await pg3.screenshot(path=str(SHOTS)+"/12_colours_ma.png", full_page=True)
            await pg3.click('[data-set="ax2027"]')
            assert await pg3.text_content('.t[data-c="1"] .fl') == "\U0001F1E7\U0001F1F7"
            assert await pg3.text_content('.t[data-c="273"] .fl') == "\U0001F3F4\U000E0067\U000E0062\U000E0065\U000E006E\U000E0067\U000E007F"
            await pg3.fill("#entry", "1 273 298 PLA3"); await pg3.click("#entryBtn")
            await pg3.screenshot(path=str(SHOTS)+"/13_colours_ax.png", full_page=True)
            # iPhone in Safari: home-screen notice; "Später" hides it; hidden in the home-screen app
            ua = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"
            ctx4 = await b.new_context(service_workers="block", viewport={"width": 390, "height": 844}, user_agent=ua)
            pg4 = await ctx4.new_page(); pg4.on("pageerror", lambda e: errors.append(str(e)))
            await pg4.goto("http://localhost:8765/index.html"); await pg4.wait_for_selector("#welcome:not(.hide)", timeout=15000)
            assert await pg4.is_visible("#a2hs") and await pg4.is_hidden("#a2hsBak")
            await pg4.fill("#welcomeName", "Lena"); await pg4.click("#welcomeForm button")
            assert await pg4.is_visible("#a2hsBak")
            async with pg4.expect_download():
                await pg4.click("#a2hsSave")
            await pg4.click("#a2hsLater"); assert await pg4.is_hidden("#a2hs")
            await pg4.reload(); await pg4.wait_for_selector("#main:not(.hide)", timeout=15000); assert await pg4.is_hidden("#a2hs")
            pg5 = await ctx4.new_page(); await pg5.add_init_script("Object.defineProperty(navigator,'standalone',{get:()=>true}); localStorage.removeItem('sa-a2hs')")
            await pg5.goto("http://localhost:8765/index.html"); await pg5.wait_for_selector("#main:not(.hide)", timeout=15000)
            assert await pg5.is_hidden("#a2hs"); await pg5.click("[data-v=opts]")
            assert "Home-Bildschirm" in await pg5.inner_text("#storeInfo")
            # a failed save on the device must be visible, not silent
            pg6 = await ctx4.new_page()
            await pg6.add_init_script("const o=Storage.prototype.setItem; Storage.prototype.setItem=function(k,v){if(k==='sa-kids'&&window.__full)throw new DOMException('full','QuotaExceededError');return o.call(this,k,v)}")
            await pg6.goto("http://localhost:8765/index.html"); await pg6.wait_for_selector("#main:not(.hide)", timeout=15000)
            await pg6.evaluate("window.__full=1"); await pg6.fill("#entry", "30"); await pg6.press("#entry", "Enter")
            assert "Speichern auf diesem Gerät klappt nicht" in await pg6.inner_text("#status"), await pg6.inner_text("#status")
            # new features: achievements, team progress, pack opening, album, swap code, all in local mode
            ctx7 = await b.new_context(service_workers="block", viewport={"width": 390, "height": 844})
            q = await ctx7.new_page(); q.on("pageerror", lambda e: errors.append(str(e)))
            await q.goto("http://localhost:8765/index.html"); await q.wait_for_selector("#welcome:not(.hide)", timeout=15000)
            await q.fill("#welcomeName", "Lena"); await q.click("#welcomeForm button")
            await q.fill("#entry", "23 23 24 24 25"); await q.press("#entry", "Enter")
            await q.wait_for_selector("#toast.on"); assert "Erste Karte" in await q.inner_text("#toast")
            await q.click("[data-v=goals]")
            assert await q.locator(".ach.on").count() >= 1 and "Arsenal" in await q.inner_text("#teams")
            await q.click('.tp[data-team="Arsenal"]')
            assert await q.input_value("#q") == "Arsenal" and await q.is_visible("#v-coll")
            await q.fill("#q", ""); await q.dispatch_event("#q", "input")
            # names as on the cards
            assert await q.text_content('.t[data-c="56"] .nm') == "Amad" and await q.text_content('.t[data-c="83"] .nm') == "van Dijk"
            # tapping a card far down must not move the page (it used to jump)
            for code in ("300", "420"):
                el = q.locator(f'.t[data-c="{code}"]'); await el.scroll_into_view_if_needed(); await q.wait_for_timeout(200)
                y0 = (await el.bounding_box())["y"]; await el.click(); await q.wait_for_timeout(300)
                if await q.is_visible("#dlg"):
                    await q.click("#dPlus"); await q.click("#dClose"); await q.wait_for_timeout(200)
                y1 = (await q.locator(f'.t[data-c="{code}"]').bounding_box())["y"]
                assert abs(y1 - y0) < 60, f"card {code} moved {y0:.0f} -> {y1:.0f}"
            await q.locator('.t[data-c="300"]').click(); await q.wait_for_timeout(200)  # owned now -> dialog -> add again
            await q.click("#dMinus"); await q.click("#dClose")
            await q.evaluate("scrollTo(0, 0)")
            # pack opening
            await q.click("#packBtn"); await q.fill("#packEntry", "26 26 999"); await q.press("#packEntry", "Enter")
            assert "NEU!" in await q.inner_text("#packCard") and "26" in await q.inner_text("#packCard")
            await q.click("#packCard"); assert "DOPPELT" in await q.inner_text("#packCard")
            await q.click("#packCard"); summary = await q.inner_text("#packList")
            assert "2 Karten: 1 neu, 1 doppelt" in summary and "999" in summary, summary
            await q.click("#packDone")
            # album: pages, swipe buttons, position kept after adding a card
            await q.click('[data-lay="album"]'); assert await q.is_hidden("#filterRow")
            assert (await q.inner_text("#pgInfo")).startswith("Seite 1 von")
            await q.click('[data-pg="1"]'); await q.wait_for_timeout(900)
            assert (await q.inner_text("#pgInfo")).startswith("Seite 2 von"), await q.inner_text("#pgInfo")
            await q.click('#album .t[data-c="12"]'); await q.wait_for_timeout(200)
            assert (await q.inner_text("#pgInfo")).startswith("Seite 2 von") and "h" in (await q.get_attribute('#album .t[data-c="12"]', "class")).split()
            await q.screenshot(path=str(SHOTS)+"/14_album.png")
            await q.click('[data-lay="grid"]')
            # swap code: QR generated, read back with jsQR, compared on a second child
            await q.click("[data-v=trade]"); await q.click("#qrShow"); await q.wait_for_selector("#qrBox svg")
            code = await q.evaluate("""async () => {
              const svg = document.querySelector('#qrBox svg').cloneNode(true); svg.setAttribute('width', 600); svg.setAttribute('height', 600);
              const img = new Image(); img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(new XMLSerializer().serializeToString(svg)); await img.decode();
              const c = document.createElement('canvas'); c.width = c.height = 600; const x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, 600, 600); x.drawImage(img, 0, 0, 600, 600);
              await new Promise((ok, no) => { const s = document.createElement('script'); s.src = 'vendor/jsQR.js'; s.onload = ok; s.onerror = no; document.head.append(s) });
              const r = jsQR(x.getImageData(0, 0, 600, 600).data, 600, 600); return r && r.data }""")
            assert code and code.startswith("SA1|ma2627|559|Lena|"), code
            await q.screenshot(path=str(SHOTS)+"/15_qr.png"); await q.click("#qrClose")
            await q.click("#addKid"); await q.fill("#welcomeName", "Max"); await q.click("#welcomeForm button")
            await q.click("[data-v=coll]"); await q.fill("#entry", "23 30 30"); await q.press("#entry", "Enter")
            await q.click("[data-v=trade]"); await q.click("#qrScan")
            await q.wait_for_timeout(500); await q.evaluate("document.querySelector('#camPaste').open = true")  # no camera in the test browser: use the text fallback
            await q.fill("#camTxt", "kaputt"); await q.click("#camTxtGo"); assert "kein Tausch-Code" in await q.inner_text("#camMsg")
            await q.fill("#camTxt", code); await q.click("#camTxtGo")
            res = await q.text_content("#swapRes")
            assert "Du kannst Lena geben (1)" in res and "Lena kann dir geben (2)" in res, res  # Max: 30 twice; Lena: 24 and 26 twice
            for box in await q.locator("#swapRes input").all():
                await box.check()
            await q.click("#swapApply"); await q.click("[data-v=coll]")
            assert "getauscht" in await q.inner_text("#fb")
            for c in ("24", "26"):
                assert "h" in (await q.get_attribute(f'.t[data-c="{c}"]', "class")).split()
            assert "×" not in await q.text_content('.t[data-c="30"]')
            # offline start with the service worker (Chromium only: Playwright's WebKit can't emulate offline with a service worker)
            if engine == "chromium":
                ctx8 = await b.new_context(service_workers="allow", viewport={"width": 390, "height": 844})
                o = await ctx8.new_page(); o.on("pageerror", lambda e: errors.append(str(e)))
                await o.goto("http://localhost:8765/index.html"); await o.wait_for_selector("#welcome:not(.hide)", timeout=15000)
                await o.fill("#welcomeName", "Lena"); await o.click("#welcomeForm button")
                await o.evaluate("navigator.serviceWorker.ready.then(() => new Promise(r => setTimeout(r, 500)))")
                await ctx8.set_offline(True); await o.reload(); await o.wait_for_selector("#main:not(.hide)", timeout=15000)
                assert "Lena" in await o.inner_text("#kids")
                await ctx8.set_offline(False)
                # update notice: a copy of the app on a second server gets a new page, the app offers to load it
                tmp = Path(tempfile.mkdtemp()); shutil.copytree(APP, tmp / "app")
                srv2 = subprocess.Popen([sys.executable, "-m", "http.server", "8766", "-d", str(tmp / "app")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                time.sleep(1)
                try:
                    ctx9 = await b.new_context(service_workers="allow", viewport={"width": 390, "height": 844})
                    u = await ctx9.new_page(); u.on("pageerror", lambda e: errors.append(str(e)))
                    await u.goto("http://localhost:8766/index.html"); await u.wait_for_selector("#welcome:not(.hide)", timeout=15000)
                    await u.fill("#welcomeName", "Lena"); await u.click("#welcomeForm button")
                    await u.wait_for_function("!!navigator.serviceWorker.controller", timeout=10000)
                    await u.click(".tabs [data-v=opts]"); await u.click("#updCheck")
                    await u.wait_for_function("document.querySelector('#updMsg').textContent.includes('neueste')", timeout=5000)
                    assert await u.is_hidden("#upd")
                    page = tmp / "app" / "index.html"; page.write_text(page.read_text().replace("</body>", "<!-- v2 --></body>"))
                    await u.click("#updCheck"); await u.wait_for_selector("#upd:not(.hide)", timeout=5000)
                    await u.click("#updGo"); await u.wait_for_selector("#main:not(.hide)", timeout=15000)
                    assert "<!-- v2 -->" in await u.content() and "Lena" in await u.inner_text("#kids")
                    await u.wait_for_timeout(1500); assert await u.is_hidden("#upd")  # no repeat notice after the reload
                finally:
                    srv2.terminate(); shutil.rmtree(tmp)
            await b.close()
    finally:
        srv.terminate()
    print("ERRORS:", errors)
    assert not errors, errors

asyncio.run(main())
