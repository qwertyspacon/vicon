"""Сверка живого каталога Vicon с Linko (только чтение) — быстрый точный ответ на вопрос
«на сайте стоит товар, а в Линку он закончился?». Появилась после двух жалоб Шарофа (П-132, повтор 07.12, П-138).

Проверяет по каталогу «все товары» (tovary):
  1. нет в Linko — товар есть на сайте, а в остатках Linko его нет  → FAIL;
  2. остаток 0 — в Linko 0: страница такие товары скрывает сама (так и должно быть);
  3. расходится остаток — сравнение со живыми остатками stock.json, которые страница берёт каждые 3 мин
     (в сборке числа всегда чуть старше — это норма, показываем как «хвост»);
  4. есть в Linko, нет на сайте — товар с остатком и ценой не попал в каталог (кроме списка
     projects/vicon-stock.ignore — их не показываем намеренно) → FAIL.

Использование: ~/tools/venv/bin/python tools/stock_check.py [адрес]
Выход 0 = STOCK: PASS.
"""
import json, os, sys, time, urllib.request

SIGNIN = os.path.expanduser('~/workspace/projects/linko/.signin.json')
IGN = os.path.expanduser('~/workspace/projects/vicon-stock.ignore')
URL = sys.argv[1] if len(sys.argv) > 1 else 'https://qwertyspacon.github.io/vicon/tovary/'
API = 'https://vicontoshkent.linko.uz/ru/api/v1/'
TOKEN = json.load(open(SIGNIN))['token']


def get_all(url):
    out = []
    while url:
        d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'Authorization': 'Token ' + TOKEN}), timeout=90))
        out += d['results']
        url = d.get('next')
    return out


def site_data(base):
    txt = urllib.request.urlopen(base + 'data.js?t=' + str(int(time.time())), timeout=60).read().decode()
    return json.loads(txt[txt.index('=') + 1:txt.rstrip().rindex(';')])


bal = {x['id']: x for x in get_all(API + 'stock/all_balances/?stock=1&page_size=200')}
priced = {x['product']['id'] for x in get_all(API + 'sales/price_list_item/?price_list=4&page_size=200')}
live = json.load(urllib.request.urlopen('https://raw.githubusercontent.com/qwertyspacon/vicon/stock/stock.json?t=' + str(int(time.time())), timeout=60))
try:
    ignore = {int(i) for i in json.load(open(IGN))}
except Exception:
    ignore = set()
d = site_data(URL)
prods = d['prods']
ids = {p['id'] for p in prods}
print(f"Linko: остатков {len(bal)}, с ценой {len(priced)}; сайт: {len(prods)} товаров, данные от {d['date']}; "
      f"живые остатки от {time.strftime('%H:%M', time.localtime(live['t']))}")

fails = []
# страница прячет товар, которого нет в живых остатках (или там 0): видимая ошибка — только если живые остатки его показывают
absent = [p['id'] for p in prods if p['id'] not in bal]
gone = [i for i in absent if live['s'].get(str(i), 0) > 0]
hidden = [i for i in absent if i not in gone]
zero = [(p['id'], bal[p['id']]['available']) for p in prods if p['id'] in bal and float(bal[p['id']]['available']) <= 0]
lst = [p for p in prods if str(p['id']) in live['s'] and live['s'][str(p['id'])] <= 0]
tail = [(p['id'], p['name'], p['stock'], int(float(bal[p['id']]['available']))) for p in prods
        if p['id'] in bal and abs(p['stock'] - int(float(bal[p['id']]['available']))) > 0]
lonly = [i for i, x in bal.items() if float(x['available']) > 0 and i in priced and i not in ids and i not in ignore]

for name, n, bad, extra in (
        ('нет в Linko (стоит на сайте)', len(gone), bool(gone), gone[:8]),
        ('нет в Linko, страница уже скрывает (уйдёт при сборке)', len(hidden), False, hidden[:8]),
        ('в Linko 0 — страница скрывает', len(lst), False, []),
        ('в Linko 0, но сборка старая (страница уберёт сама)', len(zero), False, zero[:5]),
        ('расходится с Linko (хвост сборки ≤ продажи за 3 мин)', len(tail), False, tail[:6]),
        ('есть в Linko, нет на сайте', len(lonly), bool(lonly), lonly[:8])):
    print(('  FAIL ' if bad else '  OK   ') + f'{name}: {n}' + (f' {extra}' if extra else ''))
    if bad:
        fails.append(name)
print('STOCK: ' + ('PASS' if not fails else 'FAIL ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
