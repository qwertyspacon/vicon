"""Свежи ли остатки и данные на сайте Vicon (П-181: 25–27.12 Linko молчал 1,5 дня, а проверки этого не видели).
Смотрит время в живом stock.json и дату данных в каталоге; в Linko не ходит, идёт пару секунд.
Норма: живым остаткам не больше 2 ч в рабочее время (07:00–22:00), ночью — не старше вчерашних 20:00; данным сайта — до 30 ч.
Запуск: python3 tools/fresh_check.py   Выход 0 = FRESH: PASS.
"""
import datetime as dt, json, sys, time, urllib.request
if {"-h", "--help"} & set(sys.argv[1:]): print(__doc__); sys.exit(0)
TZ = dt.timezone(dt.timedelta(hours=5)); now = dt.datetime.now(TZ); bad = 0
def get(u): return urllib.request.urlopen(f"{u}?t={int(time.time())}", timeout=40).read().decode()
def show(name, ts, limit):
    global bad
    t = dt.datetime.fromtimestamp(ts, TZ); ok = t >= limit; bad += not ok
    print("PASS" if ok else "FAIL", f"{name}: {t:%d.%m %H:%M} ({(now - t).total_seconds() / 3600:.1f} ч назад)")
if 7 <= now.hour < 22: lim = now - dt.timedelta(hours=2)
else: lim = (now - dt.timedelta(days=now.hour < 7)).replace(hour=20, minute=0, second=0)
show("живые остатки", json.loads(get("https://raw.githubusercontent.com/qwertyspacon/vicon/stock/stock.json"))["t"], lim)
js = get("https://qwertyspacon.github.io/vicon/tovary/data.js"); d = json.loads(js[js.index("=") + 1:js.rstrip().rindex(";")])
if "dts" in d: show("данные сайта", d["dts"], now - dt.timedelta(hours=30))
else: bad += 1; print("FAIL данные сайта: нет даты данных (старая сборка)")
print("FRESH:", "FAIL" if bad else "PASS"); sys.exit(bool(bad))
