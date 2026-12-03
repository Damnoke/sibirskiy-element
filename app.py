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

# Инициализация всех таблиц базы данных (чтобы не было ошибок при первом запуске)
def init_analytics_db():
    conn = sqlite3.connect("agents_database.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS feedback_logs 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, query TEXT, response TEXT, rating INTEGER, timestamp TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS unanswered_questions 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, question TEXT, timestamp TEXT)''')
    conn.commit()
    conn.close()

init_analytics_db()

# --- БОКОВАЯ ПАНЕЛЬ ---
with st.sidebar:
    st.title("🏢 Сибирский Элемент")
    st.caption("v5.0 Промышленный MedTech")
    
    # ВЫБОР РЕЖИМА (Боевой / Разработка)
    app_mode = st.radio("Режим работы:", ["🏥 Боевой режим (Аптека)", "💻 Режим Разработки"])
    is_pharmacy_mode = app_mode.startswith("🏥")
    
    st.divider()
    
    # АДМИНКА (Защита паролем)
    admin_pass = st.text_input("Пароль Архитектора:", type="password")
    if admin_pass == st.secrets.get("ADMIN_PASSWORD", "1234"):
        st.success("👑 Доступ разрешён, Архитектор!")
        
        # ЕДИНАЯ ПОЧТА АРХИТЕКТОРА И АНАЛИТИКА
        with st.expander("📬 Почта Архитектора", expanded=False):
            conn = sqlite3.connect("agents_database.db")
            c = conn.cursor()
            
            # Аналитика точности (Accuracy)
            c.execute("SELECT count(*) FROM feedback_logs WHERE rating = 1")
            likes = c.fetchone()[0]
            c.execute("SELECT count(*) FROM feedback_logs WHERE rating <= -1")
            dislikes = c.fetchone()[0]
            total = likes + dislikes
            accuracy = (likes / total * 100) if total > 0 else 100.0
            
            col_m1, col_m2 = st.columns(2)
            col_m1.metric("Точность (Accuracy)", f"{accuracy:.1f}%")
            col_m2.metric("Всего оценок", f"{total}")
            
            tab_unk, tab_dis, tab_like = st.tabs(["❓ Неизвестные", "👎 Дизлайки/Жалобы", "👍 Лайки"])
            
            with tab_unk:
                c.execute("SELECT question FROM unanswered_questions ORDER BY id DESC LIMIT 10")
                unknowns = c.fetchall()
                if not unknowns:
                    st.caption("Неизвестных вопросов пока нет.")
                for unk in unknowns:
                    st.info(f"Вопрос: {unk[0]}")
                if st.button("Очистить неизвестные", key="clear_unk"): 
                    c.execute("DELETE FROM unanswered_questions")
                    conn.commit()
                    st.rerun()
                    
            with tab_dis:
                c.execute("SELECT query, response, rating FROM feedback_logs WHERE rating <= -1 ORDER BY id DESC LIMIT 10")
                bads = c.fetchall()
                if not bads:
                    st.caption("Жалоб и дизлайков пока нет.")
                for d in bads:
                    tag = "🚩 ЖАЛОБА" if d[2] == -2 else "👎 Дизлайк"
                    st.warning(f"**{tag}**\n\n**Вопрос:** {d[0]}\n\n**Ответ:** {d[1][:80]}...")
                if st.button("Очистить дизлайки", key="clear_dis"):
                    c.execute("DELETE FROM feedback_logs WHERE rating <= -1")
                    conn.commit()
                    st.rerun()
                    
            with tab_like:
                c.execute("SELECT query, response FROM feedback_logs WHERE rating = 1 ORDER BY id DESC LIMIT 10")
                goods = c.fetchall()
                if not goods:
                    st.caption("Лайков пока нет.")
                for l in goods:
                    st.success(f"**Вопрос:** {l[0]}\n\n**Ответ:** {l[1][:80]}...")
                if st.button("Очистить лайки", key="clear_like"):
                    c.execute("DELETE FROM feedback_logs WHERE rating = 1")
                    conn.commit()
                    st.rerun()
                    
            conn.close()

        # ОБУЧЕНИЕ (Текст + PDF/TXT)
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
                    file_text = ""
                    if uploaded_file.name.endswith(".pdf"):
                        pdf_reader = PyPDF2.PdfReader(uploaded_file)
                        for page in pdf_reader.pages:
                            extracted = page.extract_text()
                            if extracted:
                                file_text += extracted + "\n"
                    else:
                        file_text = uploaded_file.read().decode("utf-8", errors="ignore")
                    
                    if file_text.strip():
                        st.success(agent.read_book(file_text))
                        st.rerun()
                    else:
                        st.warning("Не удалось извлечь текст из файла.")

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
            
            # Кнопки оценки (Лайк / Дизлайк / Жалоба) с записью в SQLite
            col1, col2, col3, _ = st.columns([1, 1, 1, 7])
            with col1:
                if st.button("👍", key=f"like_{i}"):
                    prev_q = st.session_state.messages[i-1]["content"] if i > 0 else ""
                    conn = sqlite3.connect("agents_database.db")
                    conn.execute("INSERT INTO feedback_logs (query, response, rating, timestamp) VALUES (?, ?, ?, ?)", 
                                 (prev_q, text_part, 1, time.strftime("%Y-%m-%d %H:%M:%S")))
                    conn.commit()
                    conn.close()
                    st.toast("👍 Лайк сохранён в Почту Архитектора!")
            with col2:
                if st.button("👎", key=f"dislike_{i}"):
                    prev_q = st.session_state.messages[i-1]["content"] if i > 0 else ""
                    conn = sqlite3.connect("agents_database.db")
                    conn.execute("INSERT INTO feedback_logs (query, response, rating, timestamp) VALUES (?, ?, ?, ?)", 
                                 (prev_q, text_part, -1, time.strftime("%Y-%m-%d %H:%M:%S")))
                    conn.commit()
                    conn.close()
                    st.toast("👎 Дизлайк сохранён на переделку!")
            with col3:
                if st.button("🚩", key=f"error_{i}"): 
                    prev_q = st.session_state.messages[i-1]["content"] if i > 0 else ""
                    conn = sqlite3.connect("agents_database.db")
                    conn.execute("INSERT INTO feedback_logs (query, response, rating, timestamp) VALUES (?, ?, ?, ?)", 
                                 (prev_q, text_part, -2, time.strftime("%Y-%m-%d %H:%M:%S")))
                    conn.commit()
                    conn.close()
                    st.toast("🚩 Жалоба отправлена Архитектору!")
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
            # Безопасный вызов: сработает и с новым, и со старым brain_core.py
            try:
                response, thoughts = st.session_state.ai_brain.ask(prompt, mode=current_mode, is_pharmacy=is_pharmacy_mode)
            except TypeError:
                response, thoughts = st.session_state.ai_brain.ask(prompt, mode=current_mode)
                
            display_response = response.split("\n\n[AGENT_ID:")[0] if "[AGENT_ID:" in response else response
            
            if thoughts:
                with st.expander("🧠 Показать ход мыслей (Chain of Thought)"):
                    st.markdown(thoughts)
            
            st.markdown(display_response)
            
