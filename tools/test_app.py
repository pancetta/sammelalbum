import asyncio, os, subprocess, sys, time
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
            ctx = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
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
            pg2 = await (await b.new_context(viewport={"width": 1100, "height": 900}, color_scheme="dark")).new_page()
            pg2.on("pageerror", lambda e: errors.append(str(e)))
            await pg2.add_init_script(MOCK)
            await pg2.goto("http://localhost:8765/index.html")
            await pg2.wait_for_selector("#welcome:not(.hide)", timeout=8000)
            await pg2.fill("#welcomeName", "Lena"); await pg2.click("#welcomeForm button")
            await pg2.fill("#entry", "1-40 52 52 99 128 146"); await pg2.click("#entryBtn")
            await pg2.screenshot(path=str(SHOTS)+"/08_desktop_dark.png")
            # public site: no checklist on the server -> load the file once per device
            ctx3 = await b.new_context(viewport={"width": 390, "height": 844})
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
            ctx4 = await b.new_context(viewport={"width": 390, "height": 844}, user_agent=ua)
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
            await b.close()
    finally:
        srv.terminate()
    print("ERRORS:", errors)
    assert not errors, errors

asyncio.run(main())
