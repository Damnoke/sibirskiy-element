import re
import time
import requests
import urllib.parse
import brain_models 
from brain_departments import medical_dept, finance_dept, dict_dept

class BaseAI:
    def ask(self, text):
        text_low = text.lower()
        if re.search(r"DROP\s+TABLE|<script>", text_low): return "🚨 [КИБЕР-ЩИТ]: Атака отбита.", None
        emergency = ["инфаркт", "инсульт", "кровотечен", "задыхаюсь", "умираю", "судорог", "без сознания"]
        if any(w in text_low for w in emergency): return "🚨🚑 **[ЭКСТРЕННАЯ ПОМОЩЬ]:** НЕМЕДЛЕННО вызывайте скорую (103).\n\n[AGENT_ID:Асклепий]", None
        treatment_request = ["пропиши", "назначь", "вылечи", "чем лечить", "что принимать", "какую дозу", "сколько пить", "курс лечения", "дай рецепт"]
        if any(w in text_low for w in treatment_request): return "🛑 **[ЗАПРЕТ НАЗНАЧЕНИЯ]:** Я не могу назначать лечение. Обратитесь к врачу.\n\n[AGENT_ID:Асклепий]", None
        danger_symptoms = ["болит", "симптом", "что выпить", "что делать", "температура", "тошнит", "сыпь", "кашель", "насморк", "давление", "понос", "рвота"]
        if any(w in text_low for w in danger_symptoms):
            if not any(exc in text_low for exc in ["что есть от", "какие препараты от", "что помогает от"]):
                return "🚨 **[ФАРМАЦЕВТИЧЕСКИЙ ЩИТ]:** Я не ставлю диагнозы. Обратитесь к врачу.\n\n[AGENT_ID:Асклепий]", None
        restricted_drugs = ["трамадол", "прегабалин", "антибиотик", "наркотик", "сильнодействующ", "психотропн"]
        if any(w in text_low for w in restricted_drugs): return "⚖️ **[ЮРИДИЧЕСКИЙ ЩИТ]:** Отпускается строго по рецепту (107-1/у).\n\n[AGENT_ID:Цербер]", None
        if any(w in text_low for w in ["что такое", "значение"]): return dict_dept(text), None
        elif any(w in text_low for w in ["марж", "выручк"]): return finance_dept(text), None
        return None, None

def search_medicine_registry(query):
    query = query.lower().strip()
    for med_name, med_info in brain_models.MEDICINES_REGISTRY.items():
        if med_name in query:
            status = "🔴 Рецептурный" if med_info["is_prescription"] else "🟢 Безрецептурный"
            
            # НОВЫЙ КРАСИВЫЙ ФОРМАТ (Таблица)
            return f"""📋 **Найдено в Реестре: {med_info['name']}**

| Параметр | Значение |
| :--- | :--- |
| 🔖 **Статус** | {status} |
| 💊 **Формы** | {med_info['forms']} |
| 🔄 **Аналоги** | {med_info['analogs']} |
| ⚖️ **Дозировка** | {med_info['dosage']} |
| 🤒 **Показания** | {med_info['indications']} |
| 📝 **Описание** | {med_info['description']} |

*(Источник: Внутренний реестр)*"""
    return None

def search_by_symptoms(query):
    words = query.lower().replace("?", "").split()
    stop_words = ["что", "есть", "какие", "препараты", "помогает", "можно", "от", "для"]
    keywords = [w[:5] for w in words if len(w) > 3 and w not in stop_words]
    if not keywords: return None
    found_meds = []
    for med_name, med_info in brain_models.MEDICINES_REGISTRY.items():
        if any(kw in med_info["indications"].lower() for kw in keywords):
            status = "🔴 Рец." if med_info["is_prescription"] else "🟢 Безрец."
            found_meds.append(f"- **{med_info['name']}** ({status}) — {med_info['indications']}")
    if found_meds:
        return "📋 **Препараты по запросу:**\n\n" + "\n".join(found_meds[:5]) + "\n\n⚠️ *Справочная информация.*"
    return None

def web_search(query):
    try:
        clean_query = query.replace("расскажи про", "").replace("что такое", "").strip()
        search_url = f"https://ru.wikipedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote_plus(clean_query)}&utf8=&format=json&srlimit=1"
        res = requests.get(search_url, headers={'User-Agent': 'Sibirskiy/4.6'}, timeout=5).json()
        if not res['query']['search']: return None, None
        page_title = res['query']['search'][0]['title']
        page_url = f"https://ru.wikipedia.org/w/api.php?action=query&prop=extracts&explaintext=1&titles={urllib.parse.quote_plus(page_title)}&format=json"
        page_res = requests.get(page_url, headers={'User-Agent': 'Sibirskiy/4.6'}, timeout=5).json()
        extract = list(page_res['query']['pages'].values())[0].get('extract', '')
        return (page_title, extract) if extract else (None, None)
    except: return None, None

def extract_key_facts(text, title):
    sentences = re.split(r'(?<=[.!?]) +', text)
    facts = {"🤰 Беременность": [], "👶 Дети": [], "💊 Дозировка": [], "⚠️ Противопоказания": [], "🤢 Побочные": []}
    keywords = {"🤰 Беременность": ["беремен"], "👶 Дети": ["дет", "ребен", "грудн"], "💊 Дозировка": ["дозиров", "принима", "назнача", "таблет", "мг"], "⚠️ Противопоказания": ["противопоказа", "нельзя", "запрещ"], "🤢 Побочные": ["побочн", "тошнот", "сыпь", "аллерг"]}
    for sentence in sentences:
        for cat, words in keywords.items():
            if any(w in sentence.lower() for w in words) and 20 < len(sentence) < 300:
                if sentence not in facts[cat]: facts[cat].append(sentence.strip())
    result = f"📋 **Справка: {title}**\n\n"
    has = False
    for cat, sents in facts.items():
        if sents:
            has = True
            result += f"**{cat}:**\n" + "\n".join([f"- {s}" for s in sents[:2]]) + "\n\n"
    return result if has else " ".join(sentences[:3]) + "...\n"

class LibraryAI:
    def ask(self, text, mode="normal"):
        text_low = text.lower()
        
        # 1. РЕЕСТР (возвращаем таблицу, мыслей нет - это факты из базы)
        registry_result = search_medicine_registry(text_low)
        if registry_result:
            warn = "\n\n🚨 **[ЮРИДИЧЕСКИЙ ЩИТ]:** Это рецептурный препарат!" if "Рецептурный" in registry_result else ""
            return f"🔍🧠 **[РЕЕСТР]:**\n{registry_result}{warn}\n\n[AGENT_ID:Цербер]", None
            
        # 2. СИМПТОМЫ
        if any(w in text_low for w in ["что есть от", "какие препараты от", "что помогает от"]):
            symp_res = search_by_symptoms(text_low)
            if symp_res: return f"🔍🧠 **[СИМПТОМЫ]:**\n{symp_res}\n\n[AGENT_ID:Асклепий]", None

        # 3. ВИКИПЕДИЯ
        if mode in ["search", "search_think"]:
            title, full_text = web_search(text)
            if full_text:
                if mode == "search_think": return f"🔍🧠 **[SEARCH + SIBTHINK]:**\n{extract_key_facts(full_text, title)}\n\n[AGENT_ID:Асклепий]", None
                return f"🔍 **[SEARCH]:**\nСогласно «{title}»:\n\n{full_text[:1000]}...\n\n[AGENT_ID:Цербер]", None
            return "🌐 **[SEARCH]:** Не найдено.\n\n[AGENT_ID:Цербер]", None

        # 4. ГЕНЕРАЦИЯ (ТУТ ПОЯВЛЯЮТСЯ МЫСЛИ!)
        length_type = "Короткий" if any(w in text_low for w in ["коротко", "кратко"]) else "Длинный" if any(w in text_low for w in ["подробно", "длинно"]) else "Средний"
        words = [w for w in re.sub(r'[^\w\s]', '', text_low).split() if w not in ["расскажи", "коротко", "подробно", "про", "что", "ты", "знаешь", "мне"]]

        for agent in brain_models.ALL_AGENTS:
            for w in words:
                if len(w) > 3:
                    root = w[:4]
                    for vocab_word in agent.vocabulary:
                        if root in vocab_word:
                            # ТУТ ВЫЗЫВАЕТСЯ РЕФЛЕКСИЯ (10 вариантов)
                            generated_text, thought_process = agent.generate_text(vocab_word, length_type=length_type)
                            if generated_text:
                                return generated_text + "\n\n📌 *Источник: База знаний ИИ*" + f"\n\n[AGENT_ID:{agent.name}]", thought_process
        return None, None

class ProAI:
    def ask(self, text):
        title, full_text = web_search(text)
        if full_text: return f"🤖 **[АВТО-ПОИСК]:**\n{extract_key_facts(full_text, title)}\n\n[AGENT_ID:Цербер]", None
        brain_models.log_unanswered_question(text)
        return f"💬 **[ЗАПИСАНО В ОБУЧЕНИЕ]:** Вопрос сохранен. Обратитесь к фармацевту.\n\n[AGENT_ID:Цербер]", None

class MasterAI:
    def __init__(self):
        self.base = BaseAI()
        self.library = LibraryAI()
        self.pro = ProAI()

    def ask(self, user_text, mode="normal", **kwargs):
        resp, thoughts = self.base.ask(user_text)
        if resp: return resp, thoughts
        resp, thoughts = self.library.ask(user_text, mode=mode)
        if resp: return resp, thoughts
        time.sleep(1) 
        return self.pro.ask(user_text)
