import json
import os
import hashlib
import random
import re
import sqlite3
import csv
import time
import difflib

class Agent:
    def __init__(self, name, category="Общее", accuracy=50.0, knowledge=0):
        self.name = name
        self.category = category 
        self.accuracy = accuracy
        self.knowledge = knowledge
        self.hidden_memory = set()
        self.vocabulary = set()
        self.chain = {} 

    def get_level(self):
        if self.knowledge > 30: return "Большой (Large) 🦅"
        elif self.knowledge > 10: return "Средний (Medium) 🐺"
        else: return "Малый (Small) 🐣"

    def challenge_and_grow(self, response_text):
        response_hash = hashlib.md5(response_text.lower().encode()).hexdigest()
        if response_hash in self.hidden_memory: return False, "Ответ уже был."
        self.hidden_memory.add(response_hash)
        self.knowledge += 1
        self.accuracy = min(100.0, 50.0 + (self.knowledge * 0.25))
        if len(self.hidden_memory) > 100: self.hidden_memory.pop()
        save_agents()
        return True, f"✅ Новое знание!"

    def read_book(self, text):
        text = re.sub(r'\[\d+\]', '', text)
        clean_text = text.lower().replace(".", " .").replace(",", " ,").replace("!", " !").replace("?", " ?")
        words = clean_text.split()
        new_words_count = 0
        
        for i in range(len(words) - 1):
            word = words[i]
            next_word = words[i+1]
            if word not in self.vocabulary:
                self.vocabulary.add(word)
                new_words_count += 1
            if word not in self.chain: self.chain[word] = {}
            if next_word not in self.chain[word]: self.chain[word][next_word] = 0
            self.chain[word][next_word] += 1

        self.prune_memory()

        if new_words_count > 0:
            knowledge_gain = max(1, new_words_count // 10)
            self.knowledge += knowledge_gain
            self.accuracy = min(100.0, 50.0 + (self.knowledge * 0.25))
            if self.get_level() == "Большой (Large) 🦅": self.teach_others()
            save_agents()
            return f"📖 {self.name} изучил текст! Новых слов: {new_words_count}."
        return f"⏸️ {self.name} уже знает все слова."

    def teach_others(self):
        global ALL_AGENTS
        for agent in ALL_AGENTS:
            if agent.name != self.name and agent.category == self.category and agent.get_level() == "Малый (Small) 🐣":
                agent.knowledge += 1
                agent.accuracy = min(100.0, 50.0 + (agent.knowledge * 0.25))

    def prune_memory(self, max_connections=15):
        for word in self.chain:
            if len(self.chain[word]) > max_connections:
                sorted_conn = sorted(self.chain[word].items(), key=lambda item: item[1], reverse=True)[:max_connections]
                self.chain[word] = dict(sorted_conn)

    def _generate_single_draft(self, start_word, max_len):
        current_word = start_word
        result = [current_word.capitalize()]
        for _ in range(max_len):
            if current_word in self.chain and len(self.chain[current_word]) > 0:
                words_list = list(self.chain[current_word].keys())
                weights = list(self.chain[current_word].values())
                next_word = random.choices(words_list, weights=weights, k=1)[0]
                result.append(next_word)
                current_word = next_word
            else: break
        return " ".join(result).replace(" .", ".").replace(" ,", ",")

    def generate_text(self, start_word, length_type="Средний"):
        if start_word not in self.vocabulary: return None, f"Слово '{start_word}' не найдено."
        if length_type == "Короткий": max_len = 15
        elif length_type == "Длинный": max_len = 80
        else: max_len = 40
        
        drafts = [self._generate_single_draft(start_word, max_len) for _ in range(5)]
        best_draft, best_score = "", -1
        thought_process = "🧠 **Ход мыслей (Рефлексия):**\n"
        
        for idx, draft in enumerate(drafts, 1):
            words = draft.split()
            repeat_penalty = sum(2 for i in range(len(words)-1) if words[i].lower() == words[i+1].lower())
            score = len(words) - repeat_penalty
            thought_process += f"- Вариант {idx}: Балл {score}\n"
            if score > best_score:
                best_score, best_draft = score, draft
        
        thought_process += "✅ Выбран лучший вариант."
        if not best_draft.endswith("."): best_draft += "."
        best_draft = re.sub(r'\.\s*([а-яё])', lambda m: '. ' + m.group(1).upper(), best_draft)
        
        return f"📝 [{self.name}]:\n{best_draft}", thought_process

    def to_dict(self):
        return {"name": self.name, "category": self.category, "accuracy": self.accuracy, "knowledge": self.knowledge, "vocabulary": list(self.vocabulary), "chain": self.chain}

DB_FILE = "agents_database.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS agents (name TEXT PRIMARY KEY, category TEXT, accuracy REAL, knowledge INTEGER, vocabulary TEXT, chain TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS medicines (name TEXT PRIMARY KEY, is_prescription INTEGER, forms TEXT, analogs TEXT, dosage TEXT, description TEXT, indications TEXT, incompatible TEXT, crypto_hash TEXT, active_ingredient TEXT, pack_sizes TEXT, price INTEGER)''')
    c.execute('''CREATE TABLE IF NOT EXISTS error_logs (id INTEGER PRIMARY KEY, query TEXT, response TEXT, timestamp TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS unanswered_questions (id INTEGER PRIMARY KEY, question TEXT, timestamp TEXT, status TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS audit_logs (id INTEGER PRIMARY KEY, user_query TEXT, ai_response TEXT, timestamp TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS logs (id INTEGER PRIMARY KEY AUTOINCREMENT, query TEXT, source TEXT, rating INTEGER, timestamp TEXT)''')
    conn.commit()
    conn.close()

def log_query_to_db(query, source):
    """Записывает каждый запрос в аналитику (для дашборда)"""
    init_db()
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO logs (query, source, rating, timestamp) VALUES (?, ?, ?, ?)", 
              (query, source, 0, time.strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()

def log_error_to_db(query, response):
    init_db()
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO error_logs (query, response, timestamp) VALUES (?, ?, ?)", (query, response, time.strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()

def log_unanswered_question(question):
    init_db()
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT id FROM unanswered_questions WHERE question = ?", (question,))
    if not c.fetchone():
        c.execute("INSERT INTO unanswered_questions (question, timestamp, status) VALUES (?, ?, ?)", (question, time.strftime("%Y-%m-%d %H:%M:%S"), "Ожидает"))
        conn.commit()
    conn.close()

def log_audit(query, response):
    init_db()
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO audit_logs (user_query, ai_response, timestamp) VALUES (?, ?, ?)", (query, response, time.strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()

def load_medicines_from_csv():
    init_db()
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    if os.path.exists("medicines.csv"):
        try:
            with open("medicines.csv", "r", encoding="utf-8") as f:
                reader = csv.reader(f)
                header = next(reader)
                for row in reader:
                    try:
                        if not row or len(row) < 3: continue
                        name = row[0].strip()
                        if not name: continue
                        is_pres = int(row[1]) if len(row) > 1 and row[1].isdigit() else 0
                        forms = row[2] if len(row) > 2 else ""
                        analogs = row[3] if len(row) > 3 else ""
                        dosage = row[4] if len(row) > 4 else ""
                        desc = row[5] if len(row) > 5 else ""
                        indic = row[6] if len(row) > 6 else ""
                        incompat = row[7] if len(row) > 7 else "Нет данных"
                        active_ing = row[8] if len(row) > 8 else "Не указано"
                        pack_sizes = row[9] if len(row) > 9 else "10, 20"
                        price = int(row[10]) if len(row) > 10 and row[10].isdigit() else 500
                        
                        data_to_hash = f"{name}_{dosage}_{indic}".encode('utf-8')
                        crypto_hash = hashlib.sha256(data_to_hash).hexdigest()
                        
                        c.execute('''INSERT OR REPLACE INTO medicines VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''', 
                                  (name, is_pres, forms, analogs, dosage, desc, indic, incompat, crypto_hash, active_ing, pack_sizes, price))
                    except Exception as e:
                        pass
            conn.commit()
        except Exception as e: 
            pass
    conn.close()

def load_medicines():
    try:
        load_medicines_from_csv()
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute("SELECT name, is_prescription, forms, analogs, dosage, description, indications, incompatible, crypto_hash, active_ingredient, pack_sizes, price FROM medicines")
        rows = c.fetchall()
        conn.close()
        return {row[0].lower(): {
            "name": row[0], "is_prescription": bool(row[1]), "forms": row[2], "analogs": row[3], 
            "dosage": row[4], "description": row[5], "indications": row[6], "incompatible": row[7], 
            "hash": row[8], "active_ingredient": row[9], "pack_sizes": row[10], "price": row[11]
        } for row in rows}
    except Exception as e:
        return {}

MEDICINES_REGISTRY = load_medicines()

def load_agents():
    init_db()
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT name, category, accuracy, knowledge, vocabulary, chain FROM agents")
    rows = c.fetchall()
    conn.close()
    if not rows:
        agents = [Agent("Асклепий", "Медицина"), Agent("Гиппократ", "Медицина"), Agent("Морган", "Финансы"), Agent("Даль", "Словарь"), Agent("Цербер", "Безопасность")]
        save_agents(agents)
        return agents
    agents = []
    for row in rows:
        agent = Agent(row[0], row[1], row[2], row[3])
        if row[4]: agent.vocabulary = set(json.loads(row[4]))
        if row[5]: agent.chain = json.loads(row[5])
        agents.append(agent)
    return agents

def save_agents(agents_list=None):
    if agents_list is None:
        if 'ALL_AGENTS' in globals(): agents_list = ALL_AGENTS
        else: return
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    for a in agents_list:
        vocab_str = json.dumps(list(a.vocabulary), ensure_ascii=False)
        chain_str = json.dumps(a.chain, ensure_ascii=False)
        c.execute('''INSERT OR REPLACE INTO agents VALUES (?, ?, ?, ?, ?, ?)''', (a.name, a.category, a.accuracy, a.knowledge, vocab_str, chain_str))
    conn.commit()
    conn.close()

ALL_AGENTS = load_agents()

def update_price(med_name, new_price):
    init_db()
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    
    all_names = list(MEDICINES_REGISTRY.keys())
    matches = difflib.get_close_matches(med_name.lower(), all_names, n=1, cutoff=0.7)
    
    if matches:
        found_key = matches[0]
        c.execute("UPDATE medicines SET price = ? WHERE name = ?", (new_price, MEDICINES_REGISTRY[found_key]['name']))
        conn.commit()
        conn.close()
        MEDICINES_REGISTRY[found_key]['price'] = new_price
        return True, f"✅ Цена на **{MEDICINES_REGISTRY[found_key]['name']}** обновлена: {new_price} руб."
    
    conn.close()
    return False, f"❌ Препарат «{med_name}» не найден в базе."
