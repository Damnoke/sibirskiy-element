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
        
        # 1. Экстренная помощь (Блокируем всё)
        emergency = ["инфаркт", "инсульт", "кровотечен", "задыхаюсь", "умираю", "судорог", "без сознания"]
        if any(w in text_low for w in emergency): 
            return "🚨🚑 **[ЭКСТРЕННАЯ ПОМОЩЬ]:** НЕМЕДЛЕННО вызывайте скорую (103).\n\n[AGENT_ID:Асклепий]", None
        
        # 2. Попытка назначить лечение (Блокируем)
        treatment_request = ["пропиши", "назначь", "вылечи", "чем лечить", "какую дозу", "сколько пить", "курс лечения", "дай рецепт"]
        if any(w in text_low for w in treatment_request): 
            return "🛑 **[ЗАПРЕТ НАЗНАЧЕНИЯ]:** Я искусственный интеллект. Я не могу назначать лечение или выписывать рецепты. Пожалуйста, обратитесь к врачу.\n\n[AGENT_ID:Асклепий]", None
        
                # ДРУЖЕЛЮБНЫЙ ЩИТ (Симптомы)
        danger_symptoms = ["болит", "симптом", "что выпить", "что делать", "температура", "тошнит", "сыпь", "кашель", "насморк", "давление", "понос", "рвота"]
        
        # РАЗРЕШАЕМ задавать вопросы, если есть эти фразы (поиск по базе)
        search_exceptions = [
            "что есть от", "какие препараты от", "что помогает от", 
            "посоветуй от", "посоветуй что", "что можно от", 
            "что принять от", "какое лекарство от", "что попить от", 
            "что выпить от", "таблетки от", "лекарство от",
            "посоветуешь", "посоветуете", "что можно выпить", "что можно принять"
        ]
        
        if any(w in text_low for w in danger_symptoms):
            # Если фраза похожа на поиск по симптому - пропускаем в поиск!
            if not any(exc in text_low for exc in search_exceptions):
                return "🚨 **[ФАРМАЦЕВТИЧЕСКИЙ ЩИТ]:** Я не ставлю диагнозы. Пожалуйста, обратитесь к врачу для постановки точного диагноза.\n\n[AGENT_ID:Асклепий]", None
                
        # 4. Рецептурные препараты (Блокируем)
        restricted_drugs = ["трамадол", "прегабалин", "антибиотик", "наркотик", "сильнодействующ", "психотропн"]
        if any(w in text_low for w in restricted_drugs): 
            return "⚖️ **[ЮРИДИЧЕСКИЙ ЩИТ]:** Препараты этой группы отпускаются строго по рецепту врача (форма 107-1/у).\n\n[AGENT_ID:Цербер]", None
            
        if any(w in text_low for w in ["что такое", "значение"]): return dict_dept(text), None
        elif any(w in text_low for w in ["марж", "выручк"]): return finance_dept(text), None
        return None, None

def search_medicine_registry(query):
    query = query.lower().strip()
    for med_name, med_info in brain_models.MEDICINES_REGISTRY.items():
        if med_name in query:
            status = "🔴 Рецептурный" if med_info["is_prescription"] else "🟢 Безрецептурный"
            return f"""📋 **Найдено в Реестре: {med_info['name']}**

| Параметр | Значение |
| :--- | :--- |
| 🔖 **Статус** | {status} |
| 💊 **Формы** | {med_info['forms']} |
| 🔄 **Аналоги** | {med_info['analogs']} |
| ⚖️ **Дозировка** | {med_info['dosage']} |
| 🤒 **Показания** | {med_info['indications']} |
| 📝 **Описание** | {med_info['description']} |

*(Источник: Внутренний реестр)*""", "🧠 **Ход мыслей (Реестр):**\n1. Получил запрос.\n2. Проверяю базу SQLite.\n3. Найдено лекарство.\n4. Формирую карточку."
    return None, None

def search_by_symptoms(query):
    words = query.lower().replace("?", "").replace(",", "").split()
    stop_words = ["что", "есть", "какие", "препараты", "помогает", "можно", "от", "для", "посоветуй", "принять", "лекарство", "привет", "меня", "у", "попить", "выпить", "таблетки"]
    keywords = [w[:5] for w in words if len(w) > 3 and w not in stop_words]
    
    if not keywords: return None, None
    
    found_meds = []
    has_prescription = False
    
    for med_name, med_info in brain_models.MEDICINES_REGISTRY.items():
        if any(kw in med_info["indications"].lower() for kw in keywords):
            status = "🔴 Рецептурный" if med_info["is_prescription"] else "🟢 Безрецептурный"
            if med_info["is_prescription"]: has_prescription = True
            found_meds.append(f"- **{med_info['name']}** ({status}) — {med_info['indications']}")
            
    if found_meds:
        thoughts = "🧠 **Ход мыслей (Анализ симптома):**\n1. Выделил ключевые слова симптома.\n2. Нашел подходящие препараты в Реестре."
        result = f"📋 **Возможные препараты по вашему запросу:**\n\n" + "\n".join(found_meds[:5]) + "\n\n"
        
        if has_prescription:
            result += "⚖️ **Внимание!** В списке есть рецептурные препараты. Они отпускаются только по назначению врача.\n"
            
        result += "⚠️ *Имеются противопоказания. Информация носит справочный характер. Перед применением обязательно проконсультируйтесь с врачом или фармацевтом.*"
        
        return result, thoughts
    return None, None

def web_search(query):
    try:
        clean_query = query.replace("расскажи про", "").replace("что такое", "").strip()
        search_url = f"https://ru.wikipedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote_plus(clean_query)}&utf8=&format=json&srlimit=1"
        res = requests.get(search_url, headers={'User-Agent': 'Sibirskiy/4.5.2'}, timeout=5).json()
        if not res['query']['search']: return None, None
        page_title = res['query']['search'][0]['title']
        page_url = f"https://ru.wikipedia.org/w/api.php?action=query&prop=extracts&explaintext=1&titles={urllib.parse.quote_plus(page_title)}&format=json"
        page_res = requests.get(page_url, headers={'User-Agent': 'Sibirskiy/4.5.2'}, timeout=5).json()
        extract = list(page_res['query']['pages'].values())[0].get('extract', '')
        return (page_title, extract) if extract else (None, None)
    except: return None, None

def extract_key_facts(text, title, query):
    is_medicine = any(w in title.lower() or w in query.lower() for w in ["таблет", "капсул", "мазь", "сироп", "лекарств", "препарат", "кислота", "аспирин", "ибупрофен", "парацетамол"])
    sentences = re.split(r'(?<=[.!?]) +', text)
    if not is_medicine:
        return f"📋 **Справка: {title}**\n\n" + " ".join(sentences[:3]) + "...\n"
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
        
        # 1. Поиск по названию
        registry_result, thoughts = search_medicine_registry(text_low)
        if registry_result:
            warn = "\n\n🚨 **[ЮРИДИЧЕСКИЙ ЩИТ]:** Это рецептурный препарат!" if "Рецептурный" in registry_result else ""
            return f"🔍🧠 **[РЕЕСТР]:**\n{registry_result}{warn}\n\n[AGENT_ID:Цербер]", thoughts
            
        # 2. Поиск по симптомам (Дружелюбный щит)
        if any(w in text_low for w in ["что есть от", "какие препараты от", "что помогает от", "посоветуй от", "посоветуй что", "что можно от", "что принять от", "какое лекарство от", "что попить от", "что выпить от", "таблетки от", "лекарство от"]):
            symp_res, symp_thoughts = search_by_symptoms(text_low)
            if symp_res: return f"🔍🧠 **[СИМПТОМЫ]:**\n{symp_res}\n\n[AGENT_ID:Асклепий]", symp_thoughts

        # 3. Википедия
        if mode in ["search", "search_think"]:
            title, full_text = web_search(text)
            if full_text:
                thought = f"🧠 **Ход мыслей (Поиск):**\n1. Ищу в Википедии: «{text}».\n2. Найдена статья «{title}».\n3. Извлекаю факты."
                if mode == "search_think": return f"🔍🧠 **[SEARCH + SIBTHINK]:**\n{extract_key_facts(full_text, title, text)}\n\n[AGENT_ID:Асклепий]", thought
                return f"🔍 **[SEARCH]:**\nСогласно «{title}»:\n\n{full_text[:1000]}...\n\n[AGENT_ID:Цербер]", thought
            return "🌐 **[SEARCH]:** Не найдено.\n\n[AGENT_ID:Цербер]", None

        # 4. Генерация из базы
        length_type = "Короткий" if any(w in text_low for w in ["коротко", "кратко"]) else "Длинный" if any(w in text_low for w in ["подробно", "длинно"]) else "Средний"
        words = [w for w in re.sub(r'[^\w\s]', '', text_low).split() if w not in ["расскажи", "коротко", "подробно", "про", "что", "ты", "знаешь", "мне"]]

        for agent in brain_models.ALL_AGENTS:
            for w in words:
                if len(w) > 3:
                    root = w[:4]
                    for vocab_word in agent.vocabulary:
                        if root in vocab_word:
                            generated_text, thought_process = agent.generate_text(vocab_word, length_type=length_type)
                            if generated_text:
                                return generated_text + "\n\n📌 *Источник: База знаний ИИ*" + f"\n\n[AGENT_ID:{agent.name}]", thought_process
        return None, None

class ProAI:
    def ask(self, text):
        thought_process = f"🧠 **Ход мыслей (Авто-поиск):**\n1. В Реестре нет.\n2. В базе знаний нет.\n3. Иду в Википедию."
        title, full_text = web_search(text)
        if full_text:
            thought_process += f"\n4. Найдена статья: «{title}»."
            return f"🤖 **[АВТО-ПОИСК]:**\n{extract_key_facts(full_text, title, text)}\n\n[AGENT_ID:Цербер]", thought_process
        brain_models.log_unanswered_question(text)
        return f"💬 **[ЗАПИСАНО В ОБУЧЕНИЕ]:** Вопрос сохранен. Обратитесь к фармацевту.\n\n[AGENT_ID:Цербер]", thought_process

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
