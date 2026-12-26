import csv, re
from collections import Counter

IN_FILE = "medicines.csv"
OUT_FILE = "medicines_clean.csv"

def split_list(s):
    if not s: return []
    return [x.strip() for x in s.split(',') if x.strip() and x.strip() != '-']

def norm_name(name):
    name = re.sub(r'\s+', ' ', name.strip())
    if name:
        name = name[0].upper() + name[1:]
    return name

def norm_form_token(tok):
    t = tok.strip().lower().replace('.', '')
    t = re.sub(r'\s+', ' ', t)
    repl = {'табл': 'таблетки', 'таблетка': 'таблетки',
            'капс': 'капсулы', 'капсула': 'капсулы',
            'р-р': 'раствор', 'рр': 'раствор'}
    t = repl.get(t, t)
    words = t.split()
    if words:
        words[0] = words[0].capitalize()
    return ' '.join(words)

def merge_forms(forms_list):
    seen = []
    for forms in forms_list:
        for tok in split_list(forms):
            nt = norm_form_token(tok)
            if nt and nt not in seen:
                seen.append(nt)
    pref = ["Таблетки", "Капсулы", "Драже", "Сироп", "Суспензия", "Раствор",
            "Капли", "Спрей", "Аэрозоль", "Порошок", "Гель", "Мазь", "Крем",
            "Свечи", "Паста"]
    def k(f):
        for i, p in enumerate(pref):
            if f == p or f.startswith(p): return i
        return 99
    seen.sort(key=k)
    return ", ".join(seen)

rows_by_name = {}
order = []

with open(IN_FILE, newline='', encoding='utf-8') as f:
    reader = csv.reader(f)
    for row in reader:
        if not row: continue
        if row[0].strip().lower() == 'name': continue
        name = norm_name(row[0])
        if not name: continue
        orig_len = len(row)
        cells = [c.strip() for c in row]
        while len(cells) < 11:
            cells.append('')
        key = name.lower().replace('ё','е')
        if key not in rows_by_name:
            rows_by_name[key] = []
            order.append(key)
        rows_by_name[key].append({
            'name': name,
            'is_prescription': cells[1],
            'forms': cells[2],
            'analogs': cells[3],
            'dosage': cells[4],
            'description': cells[5],
            'indications': cells[6],
            'incompatible': cells[7],
            'active_ingredient': cells[8],
            'pack_sizes': cells[9],
            'price': cells[10],
            'orig_len': orig_len
        })

NSAIDS = {'аспирин','ибупрофен','диклофенак','нимесулид','кеторолак','кеторол',
          'мелоксикам','индометацин','кетопрофен','найз','нимулид','вольтарен','мовалис'}

def merge_group(rows):
    name = rows[0]['name']
    forms = merge_forms([r['forms'] for r in rows])
    analogs = []
    for r in rows:
        for a in split_list(r['analogs']):
            if a not in analogs: analogs.append(a)
    dosage = max((r['dosage'] for r in rows), key=len, default='')
    description = max((r['description'] for r in rows), key=len, default='')
    inds = []
    for r in rows:
        for x in split_list(r['indications']):
            if x not in inds: inds.append(x)
    indications = ", ".join(inds)
    incs = []
    for r in rows:
        for x in split_list(r['incompatible']):
            if x.lower() not in [y.lower() for y in incs]:
                incs.append(x)
    active_cands = [r['active_ingredient'] for r in rows
                    if r['active_ingredient'] and r['active_ingredient'].lower() not in ('не указано','')]
    active = active_cands[0] if active_cands else 'Не указано'
    packs = set()
    for r in rows:
        for p in split_list(r['pack_sizes']):
            for d in re.findall(r'\d+', p):
                packs.add(int(d))
    if not packs: packs = {10, 20}
    pack_sizes = ", ".join(str(x) for x in sorted(packs))
    prices = []
    for r in rows:
        if r['orig_len'] >= 11:
            m = re.findall(r'\d+', r['price'])
            if m: prices.append(int(m[0]))
    price = Counter(prices).most_common(1)[0][0] if prices else 500
    is_pres = 1 if any(r['is_prescription'].strip() == '1' for r in rows) else 0
    desc_low = description.lower()
    if (name.lower() in NSAIDS or 'нпвс' in desc_low or active.lower() in NSAIDS):
        if not any('беремен' in x.lower() for x in incs):
            incs.append('Беременность')
    incompatible = ", ".join(incs) if incs else 'Нет данных'
    return {
        'name': name, 'is_prescription': is_pres, 'forms': forms,
        'analogs': ", ".join(analogs) if analogs else '-',
        'dosage': dosage, 'description': description, 'indications': indications,
        'incompatible': incompatible, 'active_ingredient': active,
        'pack_sizes': pack_sizes, 'price': price
    }

merged = {k: merge_group(rows_by_name[k]) for k in order}

DERIVED = {
    "Нурофен": "ибупрофен", "Миг 400": "ибупрофен",
    "Панадол": "парацетамол", "Эффералган": "парацетамол",
    "Найз": "нимесулид", "Кеторол": "кеторолак",
    "Мовалис": "мелоксикам", "Вольтарен": "диклофенак",
}
for brand, parent_key in DERIVED.items():
    bk = brand.lower().replace('ё','е')
    if parent_key in merged and bk not in merged:
        p = merged[parent_key].copy()
        p['name'] = brand
        an = split_list(p['analogs'])
        if p['name'] not in an: an.append(p['name'])
        p['analogs'] = ", ".join(an)
        merged[bk] = p

with open(OUT_FILE, 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f, quoting=csv.QUOTE_ALL)
    w.writerow(['name','is_prescription','forms','analogs','dosage','description',
                'indications','incompatible','active_ingredient','pack_sizes','price'])
    for key in order + [k for k in merged if k not in order]:
        r = merged[key]
        w.writerow([r['name'], r['is_prescription'], r['forms'], r['analogs'],
                    r['dosage'], r['description'], r['indications'], r['incompatible'],
                    r['active_ingredient'], r['pack_sizes'], r['price']])

print("Готово:", OUT_FILE)
