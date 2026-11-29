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
            b = await p.chromium.launch(executable_path=os.environ.get("CHROME_PATH") or None, args=["--no-sandbox"])
            ctx = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
            pg = await ctx.new_page()
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.on("console", lambda m: m.type == "error" and errors.append(m.text))
            outside = []  # privacy: the page must not contact any other host (fonts are self-hosted)
            pg.on("request", lambda r: not r.url.startswith(("http://localhost:8765/", "data:", "blob:")) and outside.append(r.url))
            await pg.add_init_script(MOCK)
            await pg.goto("http://localhost:8765/index.html")
            await pg.wait_for_selector("#welcome:not(.hide)", timeout=8000)
            await pg.screenshot(path=str(SHOTS)+"/01_welcome.png")
            await pg.evaluate("document.fonts.ready")
            assert await pg.evaluate("""[...document.fonts].some(f => f.family === 'Barlow Condensed' && f.status === 'loaded')"""), "fonts not loaded"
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
            assert "keine Checklisten" in await pg3.inner_text("#needSets .setsMsg")
            await pg3.set_input_files("#setsFile", str(APP / "data" / "checklists.json"))
            await pg3.wait_for_selector("#welcome:not(.hide)")
            assert await pg3.is_hidden("#needSets")
            await pg3.reload(); await pg3.wait_for_selector("#welcome:not(.hide)", timeout=15000)
            await pg3.fill("#welcomeName", "Lena"); await pg3.click("#welcomeForm button")
            await pg3.fill("#entry", "23"); await pg3.click("#entryBtn")
            print("from file:", await pg3.inner_text("#bigCount"), "|", await pg3.inner_text("#credits"))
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
            assert "nicht nach einer Sicherung" in await pg3.inner_text("#welcome .impMsg")
            await pg3.set_input_files("#backupFile", str(bak))
            await pg3.wait_for_selector("#main:not(.hide)")
            print("restored:", await pg3.inner_text("#kids"), "|", await pg3.inner_text("#bigCount"))
            assert "Lena" in await pg3.inner_text("#kids") and "1 / 559" in await pg3.inner_text("#bigCount")
            # team colours, rarity, celebration
            t23 = pg3.locator('.t[data-c="23"]')
            assert "tc" in await t23.get_attribute("class") and "--t1:#ef0107" in await t23.get_attribute("style")
            assert "r3" in await pg3.locator('.t[data-c="ENBF"]').get_attribute("class")
            assert "super selten · 1:2160 Packs" in await pg3.inner_text("details:has(.t[data-c='ENBF']) summary")
            await pg3.fill("#entry", "BN1 T1"); await pg3.click("#entryBtn")
            assert "Exklusiv komplett!" in await pg3.inner_text("#fb")
            assert await pg3.locator(".confetti").count() == 1
            assert "new" in await pg3.locator('.t[data-c="BN1"]').get_attribute("class")
            await pg3.fill("#entry", "EN-BF 120"); await pg3.click("#entryBtn"); await pg3.wait_for_timeout(2700)
            assert await pg3.locator(".confetti").count() == 0
            await pg3.screenshot(path=str(SHOTS)+"/12_colours_ma.png", full_page=True)
            await pg3.click('[data-set="ax2027"]')
            assert await pg3.inner_text('.t[data-c="1"] .fl') == "\U0001F1E7\U0001F1F7"
            assert await pg3.inner_text('.t[data-c="273"] .fl') == "\U0001F3F4\U000E0067\U000E0062\U000E0065\U000E006E\U000E0067\U000E007F"
            await pg3.fill("#entry", "1 273 298 PLA3"); await pg3.click("#entryBtn")
            await pg3.screenshot(path=str(SHOTS)+"/13_colours_ax.png", full_page=True)
            await b.close()
    finally:
        srv.terminate()
    print("ERRORS:", errors)
    assert not errors, errors

asyncio.run(main())
