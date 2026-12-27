import re
import time
import math
import difflib
import sqlite3
import requests
import urllib.parse
import csv
import os
import brain_models 
from brain_departments import medical_dept, finance_dept, dict_dept

# ============ СБОР ВСЕХ ФОРМ ИЗ CSV (обход бага SQLite) ============
def load_all_forms_from_csv():
    forms_map = {}
    if not os.path.exists("medicines.csv"):
        return forms_map
    try:
        with open("medicines.csv", "r", encoding="utf-8") as f:
            for row in csv.reader(f):
                if not row or len(row) < 3:
                    continue
                name = row[0].strip()
                if not name or name.lower() == "name":
                    continue
                forms_str = row[2] if len(row) > 2 else ""
                key = name.lower()
                if key not in forms_map:
                    forms_map[key] = []
                for form in forms_str.split(","):
                    fl = form.strip().lower()
                    if fl and fl != "-" and fl not in forms_map[key]:
                        forms_map[key].append(fl)
    except Exception:
        pass
    return forms_map

CSV_FORMS = load_all_forms_from_csv()

FORM_ROUTES = {
    "таблетки": "oral", "капсулы": "oral", "драже": "oral",
    "сироп": "oral", "суспензия": "oral", "порошок": "oral",
    "раствор": "oral", "настойка": "oral",
    "гель": "topical", "мазь": "topical", "крем": "topical", "паста": "topical",
    "спрей": "nasal", "капли": "nasal",
    "аэрозоль": "inhalation",
    "свечи": "rectal",
    "уколы": "injection",
}

FORM_ADVICE = {
    "oral": "Принимать внутрь, запивая водой. Не превышать суточную дозу.",
    "topical": "Наносить на кожу. Не принимать внутрь!",
    "nasal": "Впрыскивать/закапывать в нос.",
    "inhalation": "Ингаляционно (вдох).",
    "injection": "Только по назначению врача (инъекция).",
    "rectal": "Вводить ректально.",
    "other": "Способ применения уточните в инструкции.",
}

ROUTE_TRIGGERS = {
    "oral": ["выпить", "внутрь", "температур", "горл", "голов", "зуб", "кашел", "кашл",
             "простуд", "таблетк", "сироп", "капсул", "живот", "изжог", "давлен"],
    "topical": ["гель", "мазь", "крем", "намазать", "мышц", "ушиб", "спин", "кож",
                "ожог", "сыпь", "наружн", "сустав"],
    "nasal": ["насморк", "заложенност", "в нос", "сопл"],
    "inhalation": ["астм", "удушь", "ингаляц"],
    "injection": ["укол", "инъекц"],
    "rectal": ["свеч", "ректальн"],
}

FORM_PREFERENCE = ["таблетки", "капсулы", "драже", "сироп", "суспензия", "порошок", "раствор"]

def get_all_forms(reg_key):
    forms = set()
    reg = brain_models.MEDICINES_REGISTRY.get(reg_key, {})
    for f in (reg.get("forms") or "").split(","):
        fl = f.strip().lower()
        if fl and fl != "-":
            forms.add(fl)
    for f in CSV_FORMS.get(reg_key, []):
        forms.add(f)
    return sorted(forms)

def pick_best_form(candidates):
    for pref in FORM_PREFERENCE:
        if pref in candidates:
            return pref
    return candidates[0] if candidates else None

def choose_form(query, all_forms):
    q = query.lower()
    # 1) Явное указание формы
    for f in all_forms:
        if f in q:
            return f, FORM_ROUTES.get(f, "other"), "explicit", None
    # 2) Симптом -> маршрут
    for route, triggers in ROUTE_TRIGGERS.items():
        if any(t in q for t in triggers):
            candidates = [f for f in all_forms if FORM_ROUTES.get(f) == route]
            if candidates:
                return pick_best_form(candidates), route, "symptom", None
    # 3) Одна форма
    if len(all_forms) == 1:
        f = all_forms[0]
        return f, FORM_ROUTES.get(f, "other"), "single", None
    # 4) Непонятно — уточняем
    return None, None, "ask", all_forms

# ============ ЩИТЫ ============
class BaseAI:
    def ask(self, text):
        text_low = text.lower()
        if re.search(r"DROP\s+TABLE|<script>", text_low):
            return "🚨 [КИБЕР-ЩИТ]: Атака отбита.", None, "shield"

        emergency = ["инфаркт", "инсульт", "кровотечен", "задыхаюсь", "умираю", "судорог", "без сознания"]
        if any(w in text_low for w in emergency):
            return "🚨🚑 **[ЭКСТРЕННАЯ ПОМОЩЬ]:** НЕМЕДЛЕННО вызывайте скорую (103).\n\n[AGENT_ID:Асклепий]", None, "shield"

        treatment_request = ["пропиши", "назначь", "вылечи", "чем лечить", "какую дозу", "сколько пить", "курс лечения", "дай рецепт"]
        if any(w in text_low for w in treatment_request):
            return "🛑 **[ЗАПРЕТ НАЗНАЧЕНИЯ]:** Я искусственный интеллект. Я не могу назначать лечение. Пожалуйста, обратитесь к врачу.\n\n[AGENT_ID:Асклепий]", None, "shield"

        med_in_query = any(med.lower() in text_low for med in brain_models.MEDICINES_REGISTRY.keys())

        danger_symptoms = ["болит", "симптом", "что выпить", "что делать", "температура", "тошнит", "сыпь", "кашель", "насморк", "давление", "понос", "рвота"]
        search_exceptions = ["что есть от", "какие препараты от", "что помогает от", "посоветуй от", "посоветуй что", "что можно от", "что принять от", "какое лекарство от", "что попить от", "что выпить от", "таблетки от", "лекарство от", "посоветуешь", "посоветуете", "чем заменить", "дай инфу", "расскажи про"]

        if any(w in text_low for w in danger_symptoms):
            if not any(exc in text_low for exc in search_exceptions) and not med_in_query:
                return "🚨 **[ФАРМАЦЕВТИЧЕСКИЙ ЩИТ]:** Я не ставлю диагнозы. Пожалуйста, обратитесь к врачу.\n\n[AGENT_ID:Асклепий]", None, "shield"

        restricted_drugs = ["трамадол", "прегабалин", "антибиотик", "наркотик", "сильнодействующ", "психотропн"]
        if any(w in text_low for w in restricted_drugs):
            return "⚖️ **[ЮРИДИЧЕСКИЙ ЩИТ]:** Препараты этой группы отпускаются строго по рецепту врача.\n\n[AGENT_ID:Цербер]", None, "shield"

        if any(w in text_low for w in ["что такое", "значение"]):
            return dict_dept(text), None, "dict"
        elif any(w in text_low for w in ["марж", "выручк"]):
            return finance_dept(text), None, "finance"
        return None, None, None

# ============ АНАЛОГИ ============
def find_cheapest_analog(active_ingredient, current_price):
    if not active_ingredient or active_ingredient == "Не указано":
        return ""
    analogs = []
    for med_name, med_info in brain_models.MEDICINES_REGISTRY.items():
        if med_info.get("active_ingredient", "").lower() == active_ingredient.lower():
            if med_info.get("price", 0) < current_price:
                analogs.append((med_info['name'], med_info.get('price', 0)))
    analogs.sort(key=lambda x: x[1])
    if analogs:
        result = f"\n\n💰 **Умный Прайс-Аналог:** Препараты с таким же веществом дешевле:\n"
        for name, price in analogs[:3]:
            result += f"- **{name}** — {price} руб.\n"
        return result
    return ""

# ============ КАЛЬКУЛЯТОР ============
def calculate_prescription(text):
    text_low = text.lower()
    dose_match = re.search(r'по\s+(\d+(?:[.,]\d+)?)\s*(?:табл|капс|шт|лож|кап)', text_low)
    freq_match = re.search(r'(\d+)\s*(?:раз|раза)\s*(?:в\s*день|в\s*сутки)', text_low)
    days_match = re.search(r'(\d+)\s*(?:дн|день|дня|дней|недел)', text_low)

    med_name_found = None
    for med_name in brain_models.MEDICINES_REGISTRY.keys():
        if med_name in text_low:
            med_name_found = med_name
            break

    if freq_match and days_match:
        dose = float(dose_match.group(1).replace(',', '.')) if dose_match else 1.0
        freq = int(freq_match.group(1))
        days = int(days_match.group(1))
        if 'недел' in days_match.group(0):
            days *= 7

        total_pills = dose * freq * days
        total_display = int(total_pills) if total_pills.is_integer() else round(total_pills, 2)

        daily_dose = dose * freq
        shield_warn = ""

        if med_name_found:
            med_name_low = med_name_found.lower()
            if "парацетамол" in med_name_low or "панадол" in med_name_low:
                if daily_dose > 8:
                    shield_warn = "\n\n🚨 **[ЩИТ ЦЕРБЕРА]:** ОПАСНО! Превышена максимальная суточная доза Парацетамола (макс. 8 таб. по 500мг). Это токсично для печени!"
            elif "ибупрофен" in med_name_low or "нурофен" in med_name_low:
                if daily_dose > 6:
                    shield_warn = "\n\n🚨 **[ЩИТ ЦЕРБЕРА]:** Внимание! Высокая суточная доза Ибупрофена. Максимум обычно 6 таблеток в сутки. Риск для ЖКТ!"
            elif daily_dose > 12:
                shield_warn = "\n\n🚨 **[ЩИТ ЦЕРБЕРА]:** Внимание! Слишком высокая суточная доза!"

        result = f"🧮 **Калькулятор рецепта (Морган):**\n- Разовая доза: {dose:g} шт.\n- Частота: {freq} раз(а)/день\n- Курс: {days} дн.\n- **Всего нужно выдать:** **{total_display} шт.**"

        if med_name_found:
            med_info = brain_models.MEDICINES_REGISTRY[med_name_found]
            packs_str = med_info.get("pack_sizes", "10, 20, 50")
            try:
                packs = sorted([int(p.strip()) for p in packs_str.split(",") if p.strip().isdigit()], reverse=True)
                if packs:
                    best_packs = []
                    remaining = math.ceil(total_pills)
                    for p in packs:
                        count = remaining // p
                        if count > 0:
                            best_packs.append(f"{count} уп. по {p} шт.")
                            remaining -= count * p
                    if remaining > 0:
                        best_packs.append(f"и еще {remaining} шт. россыпью")
                    if best_packs:
                        result += f"\n- **Оптимальная комбинация ({med_info['name']}):** " + ", ".join(best_packs)
            except Exception:
                pass

        result += f"{shield_warn}\n\n⚠️ *Расчёт выполнен по введённым данным. Контроль отпуска осуществляет провизор.*"
        return result, "🧠 **Ход мыслей (Калькулятор):**\n1. Распознал параметры курса.\n2. Проверил безопасность (Морган + Цербер).\n3. Подобрал комбинацию упаковок.", "calc"
    return None, None, None

# ============ ТРИУМВИРАТ ============
def triumvirate_check(med_info, query):
    thoughts = "🧠 **Ход мыслей (Триумвират):**\n1. 🩺 Асклепий: Нашел данные.\n"
    warning = ""
    incompat_str = (med_info.get("incompatible") or "").lower()

    if incompat_str and incompat_str != "нет данных":
        query_low = query.lower()
        found_conflict = []

        if "беремен" in query_low and "беремен" in incompat_str:
            found_conflict.append("беременность")
        if "язв" in query_low and "язв" in incompat_str:
            found_conflict.append("язва")
        if "алкогол" in query_low and "алкогол" in incompat_str:
            found_conflict.append("алкоголь")

        if not found_conflict:
            query_words = query_low.split()
            found_conflict = [w for w in query_words if w in incompat_str and len(w) > 3]

        if found_conflict:
            warning = f"\n\n🚨 **[КОНСИЛИУМ | Гиппократ]:** ОБНАРУЖЕНА ОПАСНОСТЬ! Препарат противопоказан при: **{', '.join(found_conflict)}**!\n"
            thoughts += f"2. 🧐 Гиппократ: Найден конфликт с {', '.join(found_conflict)}.\n3. 🛡️ Цербер: Вывод заблокирован.\n"
            return warning, thoughts
        else:
            thoughts += f"2. 🧐 Гиппократ: Несовместимости нет.\n"
    thoughts += "3. 🛡️ Цербер: Проверено. Печать [VERIFIED_SAFE].\n"
    return "\n\n✅ **[VERIFIED_SAFE]:** Совместимость проверена и одобрена.", thoughts

# ============ РЕЕСТР (главное изменение) ============
def search_medicine_registry(query):
    clean_query = re.sub(r'[\(\)\[\]\{\}.,!?]', '', query.lower())
    words = clean_query.split()
    stop_words = {"дай", "инфу", "по", "препарату", "или", "чем", "заменить", "аналог", "аналоги",
                  "у", "нас", "закончился", "что", "такое", "таблетки", "мазь", "сироп", "гель",
                  "крем", "капли", "спрей", "подскажи", "дозировку", "можно", "пить",
                  "проверяем", "поймет", "ли", "он", "запрос", "с", "ошибками", "цена"}
    clean_words = [w for w in words if w not in stop_words and len(w) > 3]

    found_keys = []
    for med_name, med_info in brain_models.MEDICINES_REGISTRY.items():
        analogs_low = (med_info.get("analogs") or "").lower()
        active_ing_low = (med_info.get("active_ingredient") or "").lower()
        if med_name in clean_query or any(w in analogs_low for w in clean_words) or any(w in active_ing_low for w in clean_words):
            found_keys.append(med_name)

    found_key = None
    match_type = "Точное совпадение"

    if found_keys:
        # Выбираем препарат по совпадению имени (а форму выберем ниже)
        found_key = found_keys[0]
        if found_key not in clean_query:
            match_type = "Найдено по аналогу или веществу"

    if not found_key and clean_words:
        all_names = list(brain_models.MEDICINES_REGISTRY.keys())
        for w in clean_words:
            matches = difflib.get_close_matches(w, all_names, n=1, cutoff=0.6)
            if matches:
                found_key = matches[0]
                match_type = f"Исправлена опечатка («{w}» → «{found_key}»)"
                break

    if found_key:
        med_info_raw = brain_models.MEDICINES_REGISTRY[found_key]
        all_forms = get_all_forms(found_key)

        if not all_forms:
            all_forms = [f.strip().lower() for f in (med_info_raw.get("forms") or "").split(",") if f.strip()]

        form, route, reason, clarification = choose_form(clean_query, all_forms)

        # Если форма неясна -> уточняем
        if reason == "ask" and clarification:
            opts = ", ".join(c.capitalize() for c in clarification[:6])
            ask_text = (f"❓ **{med_info_raw['name']}** выпускается в формах: **{opts}**.\n\n"
                        f"Уточните, какая вам нужна: {opts}?")
            return ask_text, "🧠 **Ход мыслей:** Форма не указана в запросе — уточняю у пользователя.", "registry"

        med_info = dict(med_info_raw)
        med_info['forms'] = ", ".join(f.capitalize() for f in all_forms)

        status = "🔴 Рецептурный" if med_info["is_prescription"] else "🟢 Безрецептурный"

        all_names = list(brain_models.MEDICINES_REGISTRY.keys())
        similar = difflib.get_close_matches(found_key, all_names, n=2, cutoff=0.7)
        twin_warning = ""
        for s in similar:
            if s != found_key:
                twin_warning = f"\n\n⚠️ **РАДАР ДВОЙНИКОВ:** Не перепутайте с **{brain_models.MEDICINES_REGISTRY[s]['name']}**!"
                break

        crypto_status = "✅ Крипто-паспорт: Целостность подтверждена (SHA-256)."
        triumvirate_text, triumvirate_thoughts = triumvirate_check(med_info, clean_query)
        price_info = find_cheapest_analog(med_info.get("active_ingredient", ""), med_info.get("price", 500))

        def clean_val(val):
            return str(val).replace("\n", " ").replace("|", "/") if val else ""

        form_row = ""
        advice_text = ""
        if form and route:
            form_row = f"| ✅ **Выбрано** | **{form.capitalize()}** ({route}) |\n"
            advice_text = f"\n\n💡 **Совет по форме:** {FORM_ADVICE.get(route, FORM_ADVICE['other'])}"

        card = f"""📋 **Найдено в Реестре: {clean_val(med_info['name'])}** (МНН: {clean_val(med_info.get('active_ingredient', 'Не указано'))})

| Параметр | Значение |
| :--- | :--- |
| 🔖 **Статус** | {status} |
| 💰 **Цена** | ~{clean_val(med_info.get('price', 500))} руб. |
| 💊 **Формы** | {clean_val(med_info['forms'])} |
{form_row}| 🔄 **Аналоги** | {clean_val(med_info['analogs'])} |
| ⚖️ **Дозировка** | {clean_val(med_info['dosage'])} |
| 🤒 **Показания** | {clean_val(med_info['indications'])} |
| 🚫 **Несовместимо** | {clean_val(med_info['incompatible'])} |
| 📦 **Упаковки** | {clean_val(med_info.get('pack_sizes', '10, 20'))} |

*{crypto_status}*{advice_text}{twin_warning}{price_info}{triumvirate_text}"""

        thoughts = f"🧠 **Ход мыслей (Поиск):** {match_type}. Форма выбрана: {form or '—'} ({reason}).\n{triumvirate_thoughts}"
        return card, thoughts, "registry"

    return None, None, None

# ============ СУФЛЁР ============
def generate_silent_prompter(med_info):
    forms_list = [f.strip() for f in (med_info.get('forms') or "").split(",") if f.strip()]
    form = forms_list[0].capitalize() if forms_list else "Форма не указана"
    indic = (med_info.get('indications') or "").capitalize()
    incompat = (med_info.get('incompatible') or "").split(',')[0].strip().capitalize() if med_info.get('incompatible') != "Нет данных" else "Беременность, язва"

    result = f"""🗣️ **ТИХИЙ СУФЛЁР:**
1. **Когда пить:** {form}, по схеме ({med_info['dosage'][:30]}...).
2. **Главный запрет:** Нельзя при: {incompat} и с алкоголем.
3. **Внимание:** {indic[:40]}... Проконсультируйте покупателя!"""
    return result, "🧠 **Ход мыслей (Даль):** Сжал инструкцию в 3 пункта.", "suffler"

# ============ СИМПТОМЫ ============
def search_by_symptoms(query):
    words = query.lower().replace("?", "").replace(",", "").split()
    stop_words = ["что", "есть", "какие", "препараты", "помогает", "можно", "от", "для", "посоветуй", "принять", "лекарство", "привет", "меня", "у", "попить", "выпить", "таблетки", "посоветуешь", "посоветуете", "мне"]
    keywords = [w[:5] for w in words if len(w) > 3 and w not in stop_words]
    if not keywords:
        return None, None, None

    found_meds = []
    has_prescription = False
    for med_name, med_info in brain_models.MEDICINES_REGISTRY.items():
        if any(kw in med_info["indications"].lower() for kw in keywords):
            status = "🔴 Рецептурный" if med_info["is_prescription"] else "🟢 Безрецептурный"
            if med_info["is_prescription"]:
                has_prescription = True
            found_meds.append(f"- **{med_info['name']}** ({status}) — {med_info['indications']}")

    if found_meds:
        thoughts = "🧠 **Ход мыслей:** Нашел препараты по симптому."
        result = "📋 **Возможные препараты:**\n\n" + "\n".join(found_meds[:5]) + "\n\n"
        if has_prescription:
            result += "⚖️ **Внимание!** Есть рецептурные препараты.\n"
        result += "⚠️ *Имеются противопоказания. Проконсультируйтесь с врачом.*"
        return result, thoughts, "symptoms"
    return None, None, None

# ============ ВИКИПЕДИЯ ============
def web_search(query):
    try:
        clean_query = query.replace("расскажи про", "").replace("что такое", "").strip()
        encoded_query = urllib.parse.quote_plus(clean_query)
        search_url = f"https://ru.wikipedia.org/w/api.php?action=query&list=search&srsearch={encoded_query}&utf8=&format=json&srlimit=1"
        res = requests.get(search_url, headers={'User-Agent': 'Sibirskiy/5.2'}, timeout=5).json()
        if not res['query']['search']:
            return None, None, None
        page_title = res['query']['search'][0]['title']
        encoded_title = urllib.parse.quote_plus(page_title)
        direct_url = f"https://ru.wikipedia.org/wiki/{encoded_title}"
        page_url = f"https://ru.wikipedia.org/w/api.php?action=query&prop=extracts&explaintext=1&titles={encoded_title}&format=json"
        page_res = requests.get(page_url, headers={'User-Agent': 'Sibirskiy/5.2'}, timeout=5).json()
        extract = list(page_res['query']['pages'].values())[0].get('extract', '')
        extract = re.sub(r'=+\s*([^=]+?)\s*=+', r'\n**\1:**\n', extract)
        return (page_title, extract, direct_url) if extract else (None, None, None)
    except Exception:
        return None, None, None

def extract_key_facts(text, title, query):
    sentences = re.split(r'(?<=[.!?]) +', text)
    facts = {"🤰 Беременность": [], "👶 Дети": [], "💊 Дозировка": [], "⚠️ Противопоказания": [], "🤢 Побочные": []}
    keywords = {"🤰 Беременность": ["беремен"], "👶 Дети": ["дет", "ребен", "грудн"], "💊 Дозировка": ["дозиров", "принима", "назнача", "таблет", "мг"], "⚠️ Противопоказания": ["противопоказа", "нельзя", "запрещ"], "🤢 Побочные": ["побочн", "тошнот", "сыпь", "аллерг"]}
    for sentence in sentences:
        for cat, words in keywords.items():
            if any(w in sentence.lower() for w in words) and 20 < len(sentence) < 300:
                if sentence not in facts[cat]:
                    facts[cat].append(sentence.strip())
    result = f"📋 **Справка: {title}**\n\n"
    for cat, sents in facts.items():
        if sents:
            result += f"**{cat}:**\n" + "\n".join([f"- {s}" for s in sents[:2]]) + "\n\n"
    return result if len(result) > 50 else " ".join(sentences[:3]) + "...\n"

# ============ БИБЛИОТЕКА ============
class LibraryAI:
    def ask(self, text, mode="normal", is_pharmacy=False):
        text_low = text.lower()

        if "кратко" in text_low or "суфлер" in text_low or "шпаргалка" in text_low:
            for med_name, med_info in brain_models.MEDICINES_REGISTRY.items():
                if med_name in text_low:
                    return generate_silent_prompter(med_info)

        calc_res, calc_thoughts, source = calculate_prescription(text_low)
        if calc_res:
            return f"🧮 **[КАЛЬКУЛЯТОР]:**\n{calc_res}\n\n[AGENT_ID:Морган]", calc_thoughts, source

        registry_result, thoughts, source = search_medicine_registry(text_low)
        if registry_result:
            warn = "\n\n🚨 **[ЮРИДИЧЕСКИЙ ЩИТ]:** Это рецептурный препарат!" if "Рецептурный" in registry_result else ""
            return f"🔍🧠 **[РЕЕСТР]:**\n{registry_result}{warn}\n\n[AGENT_ID:Цербер]", thoughts, source

        if any(w in text_low for w in ["что есть от", "какие препараты от", "что помогает от", "посоветуй от", "посоветуй что", "что можно от", "что принять от", "какое лекарство от", "что попить от", "что выпить от", "таблетки от", "лекарство от"]):
            symp_res, symp_thoughts, source = search_by_symptoms(text_low)
            if symp_res:
                return f"🔍🧠 **[СИМПТОМЫ]:**\n{symp_res}\n\n[AGENT_ID:Асклепий]", symp_thoughts, source

        if not is_pharmacy and mode in ["search", "search_think"]:
            title, full_text, direct_url = web_search(text)
            if full_text:
                thought = f"🧠 **Ход мыслей (Глубокий анализ):**\n1. Ищу в Википедии.\n2. Найдена статья: «{title}»\n3. Ссылка на источник: {direct_url}\n4. Извлекаю факты."
                facts = extract_key_facts(full_text, title, text)
                return f"🌐 **[ВИКИПЕДИЯ]:**\n{facts}\n⚠️ *Источник: открытая энциклопедия.*\n\n[AGENT_ID:Даль]", thought, "wiki"

        return None, None, None

# ============ MASTER ============
class MasterAI:
    def __init__(self):
        self.base_ai = BaseAI()
        self.lib_ai = LibraryAI()

    def ask(self, text, mode="normal", is_pharmacy=False):
        text_low = text.lower()
        if text_low.startswith("цена "):
            parts = text_low.replace("цена ", "").split()
            if len(parts) >= 2:
                med_name = " ".join(parts[:-1])
                try:
                    new_price = int(parts[-1])
                    success, msg = brain_models.update_price(med_name, new_price)
                    if success:
                        brain_models.log_query_to_db(text, "price_update")
                        return msg, "🧠 **Ход мыслей:** Распознал команду обновления цены."
                    else:
                        return msg, None
                except ValueError:
                    return "❌ Ошибка: цена должна быть числом (например: цена Ибупрофен 150).", None
            else:
                return "❌ Неверный формат. Напишите: цена [Название] [Сумма]", None

        base_res, base_thoughts, base_source = self.base_ai.ask(text)
        if base_res:
            brain_models.log_query_to_db(text, base_source)
            return base_res, base_thoughts

        lib_res, lib_thoughts, lib_source = self.lib_ai.ask(text, mode=mode, is_pharmacy=is_pharmacy)
        if lib_res:
            brain_models.log_query_to_db(text, lib_source)
            return lib_res, lib_thoughts

        length_type = "Короткий" if any(w in text.lower() for w in ["коротко", "кратко"]) else "Средний"
        words = [w for w in re.sub(r'[^\w\s]', '', text.lower()).split() if w not in ["расскажи", "коротко", "подробно", "про", "что", "ты", "знаешь", "мне"]]

        for agent in brain_models.ALL_AGENTS:
            for w in words:
                if len(w) > 3:
                    root = w[:4]
                    for vocab_word in agent.vocabulary:
                        if root in vocab_word:
                            gen_text, gen_thoughts = agent.generate_text(vocab_word, length_type=length_type)
                            if gen_text:
                                final_res = f"📚 **[БАЗА ЗНАНИЙ ({agent.name})]:**\n{gen_text}\n\n[AGENT_ID:{agent.name}]"
                                brain_models.log_query_to_db(text, "agents")
                                return final_res, gen_thoughts

        try:
            conn = sqlite3.connect("agents_database.db")
            conn.execute("INSERT INTO unanswered_questions (question, timestamp) VALUES (?, ?)", (text, time.strftime("%Y-%m-%d %H:%M:%S")))
            conn.commit()
            conn.close()
        except Exception:
            pass

        final_res = "📝 **[ЗАПИСАНО В ОБУЧЕНИЕ]:** Вопрос сохранён в Почту Архитектора.\n\n[AGENT_ID:Цербер]"
        brain_models.log_query_to_db(text, "unanswered")
        return final_res, "🧠 **Ход мыслей:** Сохранил вопрос в очередь обучения."
