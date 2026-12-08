"""Проверка каталога для магазинов: страница, разделы, топ-20, поиск, карточка, язык, работа без интернета.
Телефон 390x844 и компьютер. Ничего не отправляет.
Использование: ~/tools/venv/bin/python tools/magazin_test.py [адрес]
   без адреса — живой https://qwertyspacon.github.io/vicon/magazin/
   локально: BASE=http://127.0.0.1:8797/magazin/ ~/tools/venv/bin/python tools/magazin_test.py
Выход 0 = MAGAZIN: PASS
"""
import asyncio, os, sys, time
from playwright.async_api import async_playwright

if {"-h", "--help"} & set(sys.argv[1:]):
    print(__doc__); sys.exit(0)
URL = sys.argv[1] if len(sys.argv) > 1 else (os.environ.get('BASE') or "https://qwertyspacon.github.io/vicon/magazin/")
fails = []


def ok(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f" :: {extra}" if extra else ""))
    if not cond:
        fails.append(name)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for dev, opts in (("телефон", dict(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2)),
                          ("компьютер", dict(viewport={"width": 1366, "height": 800}))):
            ctx = await b.new_context(**opts)
            page = await ctx.new_page()
            errs, bad = [], []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.on("response", lambda r: bad.append(f"{r.status} {r.url}") if r.status >= 400 else None)
            t0 = time.time()
            await page.goto(URL, wait_until="load", timeout=60000)
            await page.wait_for_selector(".card", timeout=30000)
            opened = time.time() - t0
            cards = await page.locator(".card").count()
            secs = await page.locator("section.sec").count()
            top = await page.locator("section.sec:first-child .card").count()
            photos = await page.evaluate("window.DATA.photos.length")
            ok(f"{dev}: страница открылась", True, f"{opened:.1f} с")
            ok(f"{dev}: топ-20, разделы, фото", top == 20 and cards > 400 and secs > 20 and photos > 300,
               f"топ={top}, карточек={cards}, разделов={secs}, фото={photos}")
            ok(f"{dev}: ошибок страницы и битых файлов нет", not errs and not bad, "; ".join((errs + bad)[:3]))
            await page.screenshot(path=f"/home/sharof/workspace/tmp/mag-{dev}.jpg", quality=70, type="jpeg")
            await page.fill("#q", "скотч")
            await page.wait_for_timeout(500)
            found = await page.locator(".card").count()
            ok(f"{dev}: поиск «скотч» находит", 0 < found < cards, f"{found} карточек")
            await page.fill("#q", "")
            await page.wait_for_timeout(500)
            # язык: узбекский по умолчанию, кнопка RU
            t1 = await page.locator("section.sec:nth-child(2) h2").inner_text()
            await page.locator("#lang").click()
            await page.wait_for_timeout(500)
            t2 = await page.locator("section.sec:nth-child(2) h2").inner_text()
            ok(f"{dev}: язык переключается", bool(t1) and bool(t2) and t1 != t2, f"{t1.split(chr(10))[-1][:22]} → {t2.split(chr(10))[-1][:22]}")
            ok(f"{dev}: кнопки «в ряд» на месте", await page.locator("#cols button").count() == 3)
            if dev == "телефон":
                await page.locator("section.sec:nth-child(2) .card").first.click()
                await page.wait_for_timeout(700)
                vis = await page.locator("#viewer").is_visible()
                txt = (await page.locator(".vtxt").inner_text()).strip()
                img = await page.locator("#vph").get_attribute("src")
                ok("телефон: карточка открывается крупно", vis and len(txt) > 20 and img.startswith("ph/"), txt.replace("\n", " · ")[:80])
                await page.screenshot(path="/home/sharof/workspace/tmp/mag-view.jpg", quality=70, type="jpeg")
                await page.locator("#vr").click()
                await page.wait_for_timeout(400)
                ok("телефон: листается на следующий товар", bool(await page.locator("#vn").inner_text()))
                await page.locator("#vx").click()
                # работа без интернета
                await page.reload(wait_until="load")
                await page.wait_for_selector(".card")
                await page.wait_for_timeout(800)
                ctrl = await page.evaluate("!!navigator.serviceWorker.controller")
                ok("телефон: страница умеет работать из памяти телефона", ctrl)
                pid = await page.evaluate("""async () => {
                    for (const p of window.DATA.prods) {
                        if (!p.img) continue;
                        try { const r = await fetch('ph/' + p.id + '.jpg'); if (r.ok) return p.id; } catch (e) {}
                    }
                    return 0;
                }""")
                ok("телефон: фото товаров на месте", bool(pid), f"товар {pid}")
                await page.evaluate("""async (id) => {
                    const r = await navigator.serviceWorker.ready;
                    const urls = ['ph/' + id + '.jpg'].concat(window.DATA.photos.slice(0, 30));
                    await new Promise(res => {
                        const h = e => { if (e.data && e.data.t === 'done') { navigator.serviceWorker.removeEventListener('message', h); res(); } };
                        navigator.serviceWorker.addEventListener('message', h);
                        r.active.postMessage({ t: 'precache', tag: 'Фото каталога', urls });
                        setTimeout(res, 60000);
                    });
                }""", pid)
                await ctx.set_offline(True)
                await page.reload(wait_until="load", timeout=60000)
                await page.wait_for_selector(".card", timeout=30000)
                cards2 = await page.locator(".card").count()
                im = await page.evaluate("""async (id) => {
                    try { const r = await fetch('ph/' + id + '.jpg'); return r.ok && (await r.blob()).size > 1000 ? 1 : 0 } catch (e) { return 0 }
                }""", pid)
                ok("телефон БЕЗ ИНТЕРНЕТА: каталог открывается", cards2 > 400, f"{cards2} карточек")
                ok("телефон БЕЗ ИНТЕРНЕТА: фото из памяти телефона", im == 1, f"товар {pid}")
                await page.screenshot(path="/home/sharof/workspace/tmp/mag-offline.jpg", quality=70, type="jpeg")
                await ctx.set_offline(False)
            await ctx.close()
        await b.close()
    print("MAGAZIN: " + ("PASS" if not fails else "FAIL " + ", ".join(fails)))
    return 1 if fails else 0

sys.exit(asyncio.run(main()))
