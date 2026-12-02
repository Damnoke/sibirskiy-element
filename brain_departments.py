import difflib
import random
import brain_models

DEFAULT_MED = {"голов": "Цитрамон 1 таб.", "давлен": "Капотен."}
DEFAULT_FIN = {"марж": "Маржа = (Цена - Закупка) / Цена * 100%"}
DEFAULT_DICT = {"эмпатия": "способность понимать чувства."}

def medical_dept(text):
    text_low = text.lower()
    if "беремен" in text_low or "аллерг" in text_low:
        return "🚨 [ВЕТО]: Беременность/Аллергия! Только к врачу."
        
    for k, v in DEFAULT_MED.items():
        if k in text_low:
            # Находим агента Асклепия в общем списке и повышаем ему знания
            agent = next((a for a in brain_models.ALL_AGENTS if a.name == "Асклепий"), None)
            if agent:
                agent.knowledge += 1
                agent.accuracy = min(100.0, 50.0 + (agent.knowledge * 0.25))
                brain_models.save_agents()
                return f"💊 [МЕДИЦИНА] {v}\n⚠️ К врачу! (Асклепий: {agent.accuracy:.0f}%)"
    return None

def finance_dept(text):
    for k, v in DEFAULT_FIN.items():
        if k in text.lower():
            agent = next((a for a in brain_models.ALL_AGENTS if a.name == "Морган"), None)
            if agent:
                agent.knowledge += 1
                agent.accuracy = min(100.0, 50.0 + (agent.knowledge * 0.25))
                brain_models.save_agents()
                return f"📈 [ФИНАНСЫ] {v} (Морган: {agent.accuracy:.0f}%)"
    return None

def dict_dept(text):
    clean = text.lower().replace("что такое", "").replace("?", "").strip()
    if clean in DEFAULT_DICT:
        agent = next((a for a in brain_models.ALL_AGENTS if a.name == "Даль"), None)
        if agent:
            agent.knowledge += 1
            agent.accuracy = min(100.0, 50.0 + (agent.knowledge * 0.25))
            brain_models.save_agents()
            return f"📖 [СЛОВАРЬ] {clean.capitalize()} — это {DEFAULT_DICT[clean]} (Даль: {agent.accuracy:.0f}%)"
    return None
