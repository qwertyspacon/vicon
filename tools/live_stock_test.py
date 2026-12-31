"""Живые остатки меняют только изменившиеся карточки, страница не перерисовывается (П-176).
Открывает каталог, подставляет поддельные остатки (в Linko и на сайт ничего не пишет): у одного товара
стало 3, другой закончился. Проверяет на русском и узбекском. Замедление процессора x6 = слабый телефон.
Использование: python3 tools/live_stock_test.py [адрес] [--html файл]  (--html: проверить index.html из tpl_preview.py до выкладки)   Выход 0 = LIVE: PASS.
"""
import asyncio, json, re, sys, time
from playwright.async_api import async_playwright
if {"-h", "--help"} & set(sys.argv[1:]): print(__doc__); sys.exit(0)
A = sys.argv[1:]; HTML = None
if "--html" in A: i = A.index("--html"); HTML = open(A[i+1]).read(); del A[i:i+2]
URL = (A or ["https://qwertyspacon.github.io/vicon/tovary/"])[0]
fails = []
def ok(n, c, x=""):
    print(("PASS " if c else "FAIL ") + n + (f" :: {x}" if x != "" else ""))
    if not c: fails.append(n)

async def run(b, uz):
    tag = "узб" if uz else "рус"; S = {"t": int(time.time()), "s": {}}; errs = []
    ctx = await b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    pg = await ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)[:150]))
    async def fake(r): await r.fulfill(status=200, content_type="application/json", headers={"Access-Control-Allow-Origin": "*"}, body=json.dumps(S))
    for pat in ("**/raw.githubusercontent.com/**", "**/api.github.com/**"): await pg.route(pat, fake)
    if HTML:
        async def page(r): await r.fulfill(status=200, content_type="text/html; charset=utf-8", body=HTML)
        await pg.route(URL, page)
    await ctx.add_init_script(f"localStorage.setItem('vc_lang','{'uz' if uz else 'ru'}')")
    await pg.goto(URL, wait_until="load"); await pg.wait_for_selector("#q", state="visible")
    S["s"] = await pg.evaluate("Object.fromEntries(ALL.map(p=>[p.id,p.stock]))")
    # живые остатки старше данных сборки (Linko молчал) не должны портить свежие числа (П-181)
    good = dict(S["s"]); S["s"] = {**{k: 0 for k in good}, **{f"x{i}": 1 for i in range(300)}}; S["t"] = await pg.evaluate("(D.dts||D.ts)-86400")
    await pg.reload(wait_until="load"); await pg.wait_for_timeout(2500)
    ok(f"{tag}: старые остатки не перекрывают свежую сборку", await pg.evaluate("Object.fromEntries(ALL.map(p=>[p.id,p.stock]))") == good)
    S["s"] = good; S["t"] = int(time.time()); await pg.evaluate("liveStock()"); await pg.wait_for_timeout(500)
    for i in range(300): S["s"].setdefault(f"x{i}", 1)
    # обещание «каждые 3 минуты» видно только при свежих остатках (П-181)
    vis = """()=>[...document.querySelectorAll('.trust b')].filter(e=>e.offsetParent).map(e=>e.innerText).join('|')"""
    fr = await pg.evaluate(vis); S["t"] -= 2*86400; await pg.evaluate("liveStock()"); await pg.wait_for_timeout(500)   # сборка свежая, живые старые
    ol = await pg.evaluate(vis); S["t"] += 2*86400; await pg.evaluate("liveStock()"); await pg.wait_for_timeout(500)
    ok(f"{tag}: «каждые 3 минуты» — при свежих есть, при старых нет", bool(re.search(r"3 (мин|daq)", fr)) and bool(ol) and not re.search(r"3 (мин|daq)", ol), ol.split("|")[0])
    cid = await pg.evaluate("C.map(c=>[c.id,P.filter(p=>p.cat==c.id).length]).sort((a,b)=>b[1]-a[1])[0][0]")
    await pg.evaluate("id=>{location.hash='#/cat/'+id}", cid); await pg.wait_for_timeout(1500)
    if await pg.locator(".card").count() < 3: await pg.fill("#q", "10"); await pg.wait_for_timeout(1500)
    ids = await pg.evaluate("[...document.querySelectorAll('.card [data-q]')].map(e=>e.dataset.q)")
    ok(f"{tag}: карточки на экране", len(ids) >= 3, len(ids))
    a, z = ids[0], ids[1]
    await pg.evaluate("()=>{document.querySelectorAll('.card').forEach(c=>c._m=1);window.scrollTo(0,900)}"); await pg.wait_for_timeout(300)
    S["s"][a] = 3; S["s"][z] = 0; S["t"] += 60
    cdp = await ctx.new_cdp_session(pg); await cdp.send("Emulation.setCPUThrottlingRate", {"rate": 6})
    ms = await pg.evaluate("""async()=>{while(stBusy)await new Promise(r=>setTimeout(r,20));let m=0;const o=new PerformanceObserver(l=>l.getEntries().forEach(e=>m=Math.max(m,e.duration)));o.observe({entryTypes:['longtask']});
      await liveStock();await new Promise(r=>setTimeout(r,1500));return Math.round(m)}""")
    await cdp.send("Emulation.setCPUThrottlingRate", {"rate": 1})
    r = await pg.evaluate("""([a,z])=>({kept:[...document.querySelectorAll('.card')].filter(c=>c._m).length,all:document.querySelectorAll('.card').length,
      meta:(document.querySelector('.card [data-q="'+a+'"]')||{closest:()=>null}).closest('.card')?.querySelector('.meta').innerText,gone:!document.querySelector('.card [data-q="'+z+'"]')})""", [a, z])
    ok(f"{tag}: остальные карточки не перерисованы", r["kept"] == r["all"] == len(ids) - 1, f"{r['kept']} из {r['all']}")
    ok(f"{tag}: новое число видно", "3" in (r["meta"] or ""), (r["meta"] or "").replace("\n", " | "))
    ok(f"{tag}: закончившийся товар убран", r["gone"])
    if uz: ok("узб: обновлённая карточка на узбекском", "В наличии" not in (r["meta"] or "") and "закончится" not in (r["meta"] or ""))
    ok(f"{tag}: самое долгое подвисание меньше 300 мс", ms < 300, f"{ms} мс")
    # открытая карточка товара и открытая заявка тоже обновляются
    b1, b2 = ids[2], ids[3]
    await pg.evaluate("id=>openP(+id)", b1); S["s"][b1] = 2; S["t"] += 60; await pg.evaluate("liveStock()"); await pg.wait_for_timeout(400)
    t = await pg.inner_text("#sheet b[data-st]") if await pg.locator("#sheet b[data-st]").count() else ""
    ok(f"{tag}: в открытой карточке новое число", t.startswith("2 "), t)
    await pg.evaluate("([x,y])=>{cart[x]=1;cart[y]=1;save();openOrder()}", [b1, b2]); S["s"][b2] = 0; S["t"] += 60
    await pg.evaluate("liveStock()"); await pg.wait_for_timeout(400)
    n = await pg.evaluate("y=>[byId[y].art,document.querySelectorAll('#sheet .ordrow').length,Object.keys(cart).length]", b2)
    ok(f"{tag}: закончившийся товар ушёл из открытой заявки", n[1] == 1 and n[2] == 1, n)
    # остатки двухдневной давности: видно число и жёлтое предупреждение (П-181)
    old = int(time.time()) - 2*86400; S["t"] = old
    await pg.evaluate("lastStock=0;liveStock()"); await pg.wait_for_timeout(500)
    lv = await pg.inner_text("#live"); day = time.localtime(old).tm_mday
    ok(f"{tag}: у старых остатков видно число", re.search(rf"\b{day}\b[ -]\D", lv) is not None, lv)
    ok(f"{tag}: у старых остатков есть предупреждение", await pg.evaluate("$('#stale').style.display") == "block")
    ok(f"{tag}: ошибок страницы нет", not errs, errs[:2]); await ctx.close()

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for uz in (False, True):
            try: await run(b, uz)
            except Exception as e: ok(f"{'узб' if uz else 'рус'}: прошёл до конца", False, str(e)[:250])
        await b.close()
    print("LIVE:", "PASS" if not fails else f"FAIL ({len(fails)})"); sys.exit(bool(fails))
asyncio.run(main())
