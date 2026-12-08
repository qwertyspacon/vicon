"""Каталог для магазинов — галерея с крупными фото, работает без интернета (отдельная страница /magazin/).
Данные те же, что у сайтов: balances.json / prices.json / my_order_items.json / new.json (+ описания info/info.json).
Фото каталога — свои, внутри папки (ph/): так служба памяти страницы видит их и работает офлайн.
Запуск: python3 build_magazin.py     (папка: SITES_OUT или ~/workspace/sites/linko)
"""
import json, os, re, shutil, time, contextlib, io, datetime

os.chdir(os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import build2 as B

OUT = os.environ.get('SITES_OUT') or os.path.expanduser('~/workspace/sites/linko')
b, cur, pop = B.b, B.cur, B.pop
avail = [i for i, x in b.items() if float(x['available']) > 0 and i in cur]


def ty(i):
    return b[i]['type']['name']


# Разделы. ПЕРВЫЕ 20 (TOP20) — то, что чаще всего спрашивают в любом продуктовом
# магазине; дальше "остальные товары" (детское, игрушки, телефонные аксессуары).
# Шароф, 08.12: «сначала топ-20 товаров, потом всё остальное, и в каждом разделе — все виды».
TOP20 = 20
G = [
    # ---- топ: ходовое в продуктовом магазине ----
    ('Батарейки и лампочки', 'Батарейки, лампочки', '🔋', ['Batarekalar', 'Lampochkalar']),
    ('Шампуни, гели, мыло', 'Для всей семьи', '🧴', ['Shampun  Xitoy', 'Hayat Shampun']),
    ('Уход за зубами', 'Щётки, пасты, зубочистки, флосс', '🦷', ["Tish Sho'tkalar", 'Zubnaya Pastalar', 'Zuba Chistkalar', "Sprey va Sho'tka idishlar"]),
    ('Мыльницы', 'Мыльницы и подставки', '🧼', ['Sovun Qutilar']),
    ('Губки для посуды', 'Губки и сетки для мытья посуды', '🧽', ['Gupkalar']),
    ('Металлические мочалки', 'Для кастрюль и сковородок', '🍳', ["Sim sho'tkalar"]),
    ('Чистящие средства', 'Для туалета и уборки', '🧹', ['Tozalash Maxsulotlari']),
    ('Ватные палочки, диски, салфетки', 'Ежедневная гигиена', '🧻', ['Uxa Chistkalar', 'Vatnie Diski', 'Salfetkalar']),
    ('Мочалки и для ванной', 'Мочалки, губки для тела', '🛁', ['Gigiena Banni Machalkalar']),
    ('Дезодоранты и освежители', 'Для тела и дома', '🌸', ['Dezodarantlar']),
    ('Скотч', 'Скотч разных размеров', '📦', ['Skoch']),
    ('От комаров и насекомых', 'Фумигаторы, спирали, спреи', '🦟', ['Dorilar']),
    ('Перчатки', 'Нитриловые и хозяйственные', '🧤', ['Perchatkalar']),
    ('Маникюр и бритьё', 'Щипчики, наборы, станки', '✂️', ['Kusachkalar', 'Britvalar']),
    ('Крючки', 'Крючки-наклейки', '🪝', ['Ilmoqlar']),
    ('Тряпки и микрофибра', 'Тряпки, полотенца из микрофибры', '🧺', ['Dilfin Latalar']),
    ('Щётки', 'Для ковров, одежды, хозяйства', '🪮', ['Shotkalar']),
    ('Для обуви', 'Крем и уход за обувью', '👞', ['Oyoq Kiyim']),
    ('Хозяйственные товары', 'Вешалки, прищепки и другое', '🏠', ["Xo'jalik Mollari"]),
    ('Разное', 'Другие товары', '🛍️', ['Aralash tovar', 'KPI dan tashqarisi', 'Zakolka', 'Penza toshlar', 'Kaltak']),
    # ---- всё остальное ----
    ('Для малышей', 'Соски, бутылочки, прорезыватели', '🍼', ['Chaqaloqlar']),
    ('Игрушки', 'Все игрушки склада', '🧸', ["O'yinchoqlar"]),
    ('Телефонные аксессуары', 'Наушники, кабели, зарядки', '🎧', ['Aksesuar']),
]

INFO = {}
# запасное узбекское слово, когда описания нет (Linko turlari)
UZ_KIND = {
    'Batarekalar': 'Batareya', 'Lampochkalar': 'Lampochka', 'Shampun  Xitoy': 'Shampun',
    'Hayat Shampun': 'Shampun', "Tish Sho'tkalar": "Tish cho'tkasi", 'Zubnaya Pastalar': 'Tish pastasi',
    'Zuba Chistkalar': 'Tish kovlagich', "Sprey va Sho'tka idishlar": "Idish cho'tkasi",
    'Sovun Qutilar': 'Sovun qutisi', 'Gupkalar': 'Idish shimgichi', "Sim sho'tkalar": 'Metall shimgich',
    'Tozalash Maxsulotlari': 'Hojatxona bloki', 'Uxa Chistkalar': 'Paxta tayoqchasi',
    'Vatnie Diski': 'Paxta diski', 'Salfetkalar': 'Salfetka', 'Gigiena Banni Machalkalar': 'Mochalka',
    'Dezodarantlar': 'Dezodorant', 'Skoch': 'Skotch', 'Dorilar': 'Hasharotga qarshi vosita',
    'Perchatkalar': "Qo'lqop", 'Kusachkalar': 'Tirnoq qisqichi', 'Britvalar': 'Ustara',
    'Ilmoqlar': 'Ilgak', 'Shotkalar': "Cho'tka", 'Dilfin Latalar': 'Mikrofibra lata',
    'Oyoq Kiyim': 'Poyabzal kremi', "Xo'jalik Mollari": "Xo'jalik buyumi",
    'Chaqaloqlar': 'Chaqaloq buyumi', 'Aksesuar': 'Telefon aksessuari', "O'yinchoqlar": "O'yinchoq",
    'Aralash tovar': 'Turli tovar', 'KPI dan tashqarisi': 'Turli tovar', 'Penza toshlar': 'Turli tovar',
    'Zakolka': 'Turli tovar', 'Kaltak': 'Turli tovar',
}
PHOTO_RX = re.compile(r"rasm|surat|ko'rin|ko\u2018rin|ko\u2019rin|yonida|fonda|ustunda|orqasida|ko'rsatil", re.I)
_IF = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'info', 'info.json')
if os.path.exists(_IF):
    INFO = json.load(open(_IF))
NEW = set()
if os.path.exists('new.json'):
    try:
        NEW = {int(k) for k in json.load(open('new.json'))}
    except Exception:
        NEW = set()


def short(i, lang, fallback):
    """Краткое понятное описание для карточки: первое предложение из «Подробнее», иначе вид товара.
    Для узбекского сначала выкидываем фразы про сам снимок («rasmda», «yonida ko'rinadi»)."""
    v = (INFO.get(str(i)) or {}).get(lang) or {}
    t = (v.get('t') or '').strip()
    if t:
        t = re.sub(r'\s+', ' ', t)
        if lang == 'uz':
            parts = re.split(r'(?<=[.!?])\s+', t)
            keep = [x for x in parts if not PHOTO_RX.search(x)]
            if keep:
                t = ' '.join(keep)
        m = re.split(r'(?<=[.!?])\s', t)
        s = m[0] if m else t
        if len(s) < 25 and len(m) > 1:
            s = (s + ' ' + m[1]).strip()
        if len(s) < 30:   # слишком коротко — добавляем факты (объём, количество в упаковке)
            fs = []
            for f in (v.get('f') or []):
                if re.match(r'(Nomi|Artikul)\s*:', f) or f in fs:
                    continue
                if f.split(':')[0].strip().lower() in s.lower():
                    continue
                fs.append(f)
            if fs:
                s = (s + ' · ' + ' · '.join(fs[:2])).strip(' ·')
        if len(s) > 72:
            s = s[:70].rsplit(' ', 1)[0] + '…'
        return s
    return fallback


def key(i):
    return (-len(pop[i]), -float(b[i]['available']))


cats, prods, seen = [], [], set()
n = 0
for title, sub, icon, types in G:
    ids = sorted([i for i in avail if ty(i) in types and i not in seen], key=key)
    if not ids:
        continue
    n += 1
    cats.append(dict(id=n, title=title, sub=sub, icon=icon, count=len(ids), top=(n <= TOP20)))
    for i in ids:
        seen.add(i)
        x = b[i]
        unit = x['measurement']['name']
        bx = B.box(x['title'])
        m = re.search(r'(\d+)\s*sht\s*$', x['title'], re.I)
        note = ''
        if bx and unit == 'шт':
            note = 'В коробке %s шт' % bx
        elif m and 'ZAPAS' in x['title'].upper() and unit == 'шт':
            note = 'В упаковке %s шт, цена за упаковку' % m.group(1)
        kd = B.kind(i)
        prods.append(dict(
            id=i, cat=n, img=os.path.exists(f'img_big/{i}.jpg'),
            name=B.clean(x['title']) or x['title'], raw=x['title'],
            art=str(x['vendor_code'] or x['barcode'] or i),
            price=int(cur[i]), per=('за шт' if unit == 'шт' else 'за ' + unit.lower()),
            stock=int(float(x['available'])), unit=unit,
            box=(int(bx) if bx and unit == 'шт' and 1 < int(bx) <= 5000 else 0),
            note=note, hits=len(pop[i]), new=int(i in NEW),
            desc_ru=short(i, 'ru', kd or sub), desc_uz=short(i, 'uz', UZ_KIND.get(ty(i)) or kd or sub), catTitle=title))

# топ-20: что магазины берут чаще всего (по заказам Шарофа), без телефонных аксессуаров,
# игрушек и детского — это «остальные товары» (Шароф, 08.12)
SKIP_TOP = {'Aksesuar', "O'yinchoqlar", 'Chaqaloqlar'}
# Сезонное: средства от мух и комаров (тип Dorilar) в топ-20 не показываем с октября по март
# (замечание брата 08.12: в декабре спирали и липучки в «ходовом» смотрятся странно).
if datetime.date.today().month in (10, 11, 12, 1, 2, 3):
    SKIP_TOP = SKIP_TOP | {'Dorilar'}
top_pool = sorted([p for p in prods if ty(p['id']) not in SKIP_TOP and p['img']],
                  key=lambda p: (-p['hits'], -p['stock'], p['price']))
top = [p['id'] for p in top_pool[:20]]
# дата словами на узбекском (в узбекском виде страницы русское «декабря» не должно мелькать)
_MON_UZ = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr']
_now5 = B._now
DATE_UZ = '%d %s %d' % (_now5.day, _MON_UZ[_now5.month - 1], _now5.year)
pos = {p['id']: k for k, p in enumerate(prods)}
for k, p in enumerate(prods):
    p['pos'] = k
D = dict(date=B.DATE_RU, date_uz=DATE_UZ, ts=int(time.time()), cats=cats, prods=prods,
         top=[pos[i] for i in top],
         photos=['ph/%d.jpg' % p['id'] for p in prods if p['img']])

d = os.path.join(OUT, 'magazin.new')
shutil.rmtree(d, ignore_errors=True)
os.makedirs(os.path.join(d, 'ph'))

# Фото каталога — свои, среднего размера, внутри папки каталога (иначе офлайн не работает).
from PIL import Image
made = 0
for p in prods:
    if not p['img']:
        continue
    im = Image.open(f'img_big/{p["id"]}.jpg').convert('RGB')
    im.thumbnail((760, 760))
    dst = os.path.join(d, 'ph', '%d.jpg' % p['id'])
    im.save(dst + '.tmp', format='JPEG', quality=76, optimize=True, progressive=True)
    os.replace(dst + '.tmp', dst)
    made += 1

DATA = json.dumps(D, ensure_ascii=False, separators=(',', ':'))
UZ = open('uz.json').read()
h = (open('magazin_tpl.html').read().replace('__DATA__', DATA.replace('</', '<\\/')).replace('__UZ__', UZ.replace('</', '<\\/')))
open(os.path.join(d, 'index.html'), 'w').write(h)
shutil.copy('magazin_sw.js', os.path.join(d, 'sw.js'))
json.dump(dict(name='Vicon — katalog', short_name='Vicon', start_url='./', display='standalone',
               background_color='#0e2a47', theme_color='#0e2a47',
               icons=[dict(src='icon192.png', sizes='192x192', type='image/png'),
                      dict(src='icon512.png', sizes='512x512', type='image/png')]),
          open(os.path.join(d, 'manifest.json'), 'w'), ensure_ascii=False)
try:
    from PIL import ImageDraw
    for s in (192, 512):
        im = Image.new('RGB', (s, s), (14, 42, 71))
        dr = ImageDraw.Draw(im)
        dr.rectangle([int(s * .12), int(s * .12), int(s * .88), int(s * .88)], outline=(243, 194, 82), width=max(2, s // 24))
        dr.text((s * .34, s * .4), 'V', fill=(255, 255, 255))
        im.save(os.path.join(d, 'icon%d.png' % s))
except Exception as e:
    print('иконки пропущены:', e)
old = os.path.join(OUT, 'magazin')
if os.path.exists(old):
    shutil.rmtree(old + '.old', ignore_errors=True)
    os.rename(old, old + '.old')
os.rename(d, old)
shutil.rmtree(old + '.old', ignore_errors=True)
print('magazin: %d товаров, %d разделов, фото %d, топ-20 %s' % (
    len(prods), len(cats), made, ', '.join(str(i) for i in top[:5])))
print('остатки на', B.DATE_RU)
