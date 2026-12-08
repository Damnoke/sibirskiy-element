import streamlit as st
import importlib
import brain_models
importlib.reload(brain_models)
import PyPDF2
import sqlite3
import time
from brain_core import MasterAI

st.set_page_config(page_title="Сибирский Элемент v5.0", page_icon="💊", layout="wide")

if "ai_brain" not in st.session_state or st.session_state.get("version") != "5.0":
    st.session_state.ai_brain = MasterAI()
    st.session_state.version = "5.0"

if "messages" not in st.session_state:
    st.session_state.messages = []

# Инициализация таблиц (на всякий случай, если их нет)
def init_analytics_db():
    conn = sqlite3.connect("agents_database.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS feedback_logs 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, query TEXT, response TEXT, rating INTEGER, timestamp TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS unanswered_questions 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, question TEXT, timestamp TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS logs 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, query TEXT, source TEXT, timestamp TEXT)''')
    conn.commit()
    conn.close()

init_analytics_db()

# --- БОКОВАЯ ПАНЕЛЬ ---
with st.sidebar:
    st.title("🏢 Сибирский Элемент")
    st.caption("v5.0 Промышленный MedTech")
    
    app_mode = st.radio("Режим работы:", ["🏥 Боевой режим (Аптека)", "💻 Режим Разработки"])
    is_pharmacy_mode = app_mode.startswith("🏥")
    
    st.divider()
    
    admin_pass = st.text_input("Пароль Архитектора:", type="password")
    if admin_pass == st.secrets.get("ADMIN_PASSWORD", "1234"):
        st.success("👑 Доступ разрешён!")
        
        with st.expander("📬 Центр Управления", expanded=False):
            conn = sqlite3.connect("agents_database.db")
            c = conn.cursor()
            
            tab_metrics, tab_unk, tab_dis, tab_like = st.tabs(["📊 Аналитика", "❓ Неизвестные", "👎 Дизлайки", "👍 Лайки"])
            
            with tab_metrics:
                c.execute("SELECT count(*) FROM feedback_logs WHERE rating = 1")
                likes = c.fetchone()[0]
                c.execute("SELECT count(*) FROM feedback_logs WHERE rating <= -1")
                dislikes = c.fetchone()[0]
                total_feedback = likes + dislikes
                accuracy = (likes / total_feedback * 100) if total_feedback > 0 else 100.0
                
                c.execute("SELECT count(*) FROM logs")
                total_queries = c.fetchone()[0]
                c.execute("SELECT count(*) FROM logs WHERE source = 'unanswered'")
                unanswered = c.fetchone()[0]
                autonomy = ((total_queries - unanswered) / total_queries * 100) if total_queries > 0 else 0.0
                
                c.execute("SELECT count(*) FROM logs WHERE source = 'shield'")
                shields = c.fetchone()[0]
                
                col_m1, col_m2, col_m3 = st.columns(3)
                col_m1.metric("Точность", f"{accuracy:.1f}%")
                col_m2.metric("Автономность", f"{autonomy:.1f}%")
                col_m3.metric("Щиты", f"{shields}")
                
            with tab_unk:
                c.execute("SELECT question FROM unanswered_questions ORDER BY id DESC LIMIT 5")
                for unk in c.fetchall(): st.info(f"Вопрос: {unk[0]}")
                    
            with tab_dis:
                c.execute("SELECT query, response FROM feedback_logs WHERE rating <= -1 ORDER BY id DESC LIMIT 5")
                for d in c.fetchall(): st.warning(f"Вопрос: {d[0]}\nОтвет: {d[1][:50]}...")
                    
            with tab_like:
                c.execute("SELECT query, response FROM feedback_logs WHERE rating = 1 ORDER BY id DESC LIMIT 5")
                for l in c.fetchall(): st.success(f"Вопрос: {l[0]}\nОтвет: {l[1][:50]}...")
            conn.close()

        with st.expander("⚙️ Обучение (Архитектор)", expanded=False):
            agent_names = [a.name for a in brain_models.ALL_AGENTS]
            selected_agent = st.selectbox("Отдел:", agent_names)
            agent = next(a for a in brain_models.ALL_AGENTS if a.name == selected_agent)
            
            text_input = st.text_area("Текст:", height=100)
            if st.button("Обучить текст"):
                if text_input.strip():
                    st.success(agent.read_book(text_input))
                    st.rerun()

                    with st.expander("⚙️ Обучение (Архитектор)", expanded=False):
            agent_names = [a.name for a in brain_models.ALL_AGENTS]
            selected_agent = st.selectbox("Отдел:", agent_names)
            agent = next(a for a in brain_models.ALL_AGENTS if a.name == selected_agent)
            
            text_input = st.text_area("Текст:", height=100)
            if st.button("Обучить текст"):
                if text_input.strip():
                    st.success(agent.read_book(text_input))
                    st.rerun()
            
            st.markdown("---")
            uploaded_file = st.file_uploader("Загрузите PDF/TXT", type=["pdf", "txt"])
            if uploaded_file is not None:
                if st.button("Обучить из файла"):
                    # ... (тут твой старый код для PDF) ...
                    pass

            # 👇 ВОТ НАШ НОВЫЙ БЛОК ОЧИСТКИ 👇
            st.markdown("### 🧹 Обслуживание Базы Данных")
            st.warning("Внимание! Эта кнопка удалит дубликаты лекарств и допишет противопоказания (например, Беременность для Аспирина).")
            
            if st.button("🧹 Очистить и обновить medicines.csv", type="primary"):
                import csv
                try:
                    input_file = 'medicines.csv'
                    output_file = 'medicines_clean.csv'
                    seen = set()
                    clean_rows = []
                    
                    with open(input_file, mode='r', encoding='utf-8') as f:
                        reader = csv.reader(f)
                        for i, row in enumerate(reader):
                            if i == 0:
                                clean_rows.append(row)
                                continue
                            if not row or len(row) < 5 or row[0].strip().lower() == 'name':
                                continue
                            
                            name = row[0].strip()
                            forms = row[2].strip() if len(row) > 2 else ""
                            unique_key = f"{name}_{forms}".lower()
                            
                            if unique_key not in seen:
                                seen.add(unique_key)
                                if name.lower() in ["аспирин", "ибупрофен", "диклофенак", "нимесулид"]:
                                    if len(row) > 7:
                                        if "беремен" not in row[7].lower():
                                            row[7] = row[7] + ", Беременность" if row[7] else "Беременность"
                                clean_rows.append(row)
                                
                    with open(output_file, mode='w', encoding='utf-8', newline='') as f:
                        writer = csv.writer(f)
                        writer.writerows(clean_rows)
                        
                    import os
                    os.replace(output_file, input_file) # Заменяем старый файл новым
                    
                    # Перезагружаем базу в память
                    import importlib
                    importlib.reload(brain_models)
                    
                    st.success(f"✅ База очищена! Осталось препаратов: {len(clean_rows)-1}. Перезагрузите страницу (F5).")
                    time.sleep(1)
                    st.rerun()
                except Exception as e:
                    st.error(f"Ошибка при очистке: {e}")
            
            st.markdown("---")
            uploaded_file = st.file_uploader("Загрузите PDF/TXT", type=["pdf", "txt"])
            if uploaded_file is not None:
                if st.button("Обучить из файла"):
                    file_text = ""
                    if uploaded_file.name.endswith(".pdf"):
                        pdf_reader = PyPDF2.PdfReader(uploaded_file)
                        for page in pdf_reader.pages:
                            extracted = page.extract_text()
                            if extracted: file_text += extracted + "\n"
                    else:
                        file_text = uploaded_file.read().decode("utf-8", errors="ignore")
                    
                    if file_text.strip():
                        st.success(agent.read_book(file_text))
                        st.rerun()

    elif admin_pass != "":
        st.error("⛔ Неверный пароль!")

# --- ОСНОВНОЙ ИНТЕРФЕЙС ---
st.title(f"💊 Аптечный помощник ({'Аптека' if is_pharmacy_mode else 'Разработка'})")
st.markdown("Спросите про препарат, аналоги или расчёт рецепта.")

for i, msg in enumerate(st.session_state.messages):
    with st.chat_message(msg["role"], avatar=msg.get("avatar")):
        content = msg["content"]
        
        if msg["role"] == "assistant" and "[AGENT_ID:" in content:
            parts = content.split("\n\n[AGENT_ID:")
            text_part = parts[0]
            
            if "thoughts" in msg and msg["thoughts"]:
                with st.expander("🧠 Показать ход мыслей (Chain of Thought)"):
                    st.markdown(msg["thoughts"])
            
            st.markdown(text_part)
            
            # КНОПКИ ОЦЕНКИ (с добавленным st.rerun())
            col1, col2, col3, _ = st.columns([1, 1, 1, 7])
            with col1:
                if st.button("👍", key=f"like_{i}"):
                    prev_q = st.session_state.messages[i-1]["content"] if i > 0 else ""
                    conn = sqlite3.connect("agents_database.db")
                    conn.execute("INSERT INTO feedback_logs (query, response, rating, timestamp) VALUES (?, ?, ?, ?)", 
                                 (prev_q, text_part, 1, time.strftime("%Y-%m-%d %H:%M:%S")))
                    conn.commit()
                    conn.close()
                    st.toast("👍 Лайк сохранён!")
                    time.sleep(0.5)
                    st.rerun()
            with col2:
                if st.button("👎", key=f"dislike_{i}"):
                    prev_q = st.session_state.messages[i-1]["content"] if i > 0 else ""
                    conn = sqlite3.connect("agents_database.db")
                    conn.execute("INSERT INTO feedback_logs (query, response, rating, timestamp) VALUES (?, ?, ?, ?)", 
                                 (prev_q, text_part, -1, time.strftime("%Y-%m-%d %H:%M:%S")))
                    conn.commit()
                    conn.close()
                    st.toast("👎 Дизлайк сохранён!")
                    time.sleep(0.5)
                    st.rerun()
            with col3:
                if st.button("🚩", key=f"error_{i}"): 
                    prev_q = st.session_state.messages[i-1]["content"] if i > 0 else ""
                    conn = sqlite3.connect("agents_database.db")
                    conn.execute("INSERT INTO feedback_logs (query, response, rating, timestamp) VALUES (?, ?, ?, ?)", 
                                 (prev_q, text_part, -2, time.strftime("%Y-%m-%d %H:%M:%S")))
                    conn.commit()
                    conn.close()
                    st.toast("🚩 Жалоба отправлена Архитектору!")
                    time.sleep(0.5)
                    st.rerun()
        else:
            st.markdown(content)

st.markdown("---")
mode_selection = st.radio("Режим ИИ:", ["🚀 Авто", "🌐 Поиск", "🧠 SibThink"], horizontal=True, label_visibility="collapsed")
current_mode = {"🚀 Авто": "normal", "🌐 Поиск": "search", "🧠 SibThink": "sibthink"}.get(mode_selection, "normal")

if prompt := st.chat_input("Введите запрос..."):
    with st.chat_message("user"):
        st.markdown(prompt)
    st.session_state.messages.append({"role": "user", "content": prompt})
    
    with st.chat_message("assistant", avatar="🤖"):
        with st.spinner("Думаю..."):
            try:
                response, thoughts = st.session_state.ai_brain.ask(prompt, mode=current_mode, is_pharmacy=is_pharmacy_mode)
            except TypeError:
                response, thoughts = st.session_state.ai_brain.ask(prompt, mode=current_mode)
                
            display_response = response.split("\n\n[AGENT_ID:")[0] if "[AGENT_ID:" in response else response
            
            if thoughts:
                with st.expander("🧠 Показать ход мыслей (Chain of Thought)"):
                    st.markdown(thoughts)
            
            st.markdown(display_response)
            
    st.session_state.messages.append({"role": "assistant", "content": response, "avatar": "🤖", "thoughts": thoughts})
    st.rerun()
