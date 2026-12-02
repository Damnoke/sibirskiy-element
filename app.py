import streamlit as st
import brain_models
import PyPDF2
import sqlite3
import time
from brain_core import MasterAI

st.set_page_config(page_title="Сибирский Элемент v4.5.1", page_icon="💊", layout="wide")

if "ai_brain" not in st.session_state or st.session_state.get("version") != "4.5.1":
    st.session_state.ai_brain = MasterAI()
    st.session_state.version = "4.5.1"

if "messages" not in st.session_state: st.session_state.messages = []

with st.sidebar:
    st.title("🏢 Сибирский Элемент")
    st.caption("v4.5.1 Рефлексия + Таблицы")
    
    # 1. БЛОК ОБУЧЕНИЯ (Архитектор)
    with st.expander("⚙️ Обучение (Архитектор)", expanded=False):
        agent_names = [a.name for a in brain_models.ALL_AGENTS]
        selected_agent = st.selectbox("Отдел:", agent_names)
        text_input = st.text_area("Текст:", height=100)
        if st.button("Обучить текст"):
            if text_input.strip():
                agent = next(a for a in brain_models.ALL_AGENTS if a.name == selected_agent)
                st.success(agent.read_book(text_input))
                st.rerun()
                
        uploaded_file = st.file_uploader("Загрузите PDF/TXT", type=["pdf", "txt"])
        if uploaded_file is not None:
            if st.button("Обучить файл"):
                file_text = ""
                if uploaded_file.type == "application/pdf":
                    pdf_reader = PyPDF2.PdfReader(uploaded_file)
                    for page in pdf_reader.pages:
                        file_text += page.extract_text() + " "
                else:
                    file_text = uploaded_file.read().decode("utf-8")
                if file_text:
                    agent = next(a for a in brain_models.ALL_AGENTS if a.name == selected_agent)
                    st.success(agent.read_book(file_text))
                    st.rerun()

    # 2. БЛОК ЖАЛОБ
    with st.expander("🚨 Жалобы (Красные флажки)", expanded=False):
        conn = sqlite3.connect("agents_database.db")
        c = conn.cursor()
        c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='error_logs'")
        if c.fetchone():
            c.execute("SELECT query FROM error_logs ORDER BY id DESC LIMIT 5")
            errors = c.fetchall()
            if errors:
                for err in errors:
                    st.warning(f"Вопрос: {err[0]}")
            else:
                st.info("Жалоб пока нет.")
        else:
            st.info("Жалоб пока нет.")
        conn.close()

    # 3. БЛОК НЕИЗВЕСТНЫХ ВОПРОСОВ
    with st.expander("🧠 Блок обучения (Неизвестные)", expanded=False):
        conn = sqlite3.connect("agents_database.db")
        c = conn.cursor()
        c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='unanswered_questions'")
        if c.fetchone():
            c.execute("SELECT question FROM unanswered_questions ORDER BY id DESC LIMIT 5")
            unknowns = c.fetchall()
            if unknowns:
                for unk in unknowns:
                    st.info(f"Вопрос: {unk[0]}")
            else:
                st.success("Я знаю ответы на все вопросы!")
        else:
            st.success("Я знаю ответы на все вопросы!")
        conn.close()

st.title("💊 Аптечный помощник (v4.5.1)")
st.markdown("Спросите про препарат из Реестра (таблица) или задайте вопрос для генерации текста (появится ход мыслей).")

for i, msg in enumerate(st.session_state.messages):
    with st.chat_message(msg["role"], avatar=msg.get("avatar")):
        content = msg["content"]
        
        if msg["role"] == "assistant" and "[AGENT_ID:" in content:
            parts = content.split("\n\n[AGENT_ID:")
            text_part = parts[0]
            
            # ЕСЛИ ЕСТЬ МЫСЛИ - ПОКАЗЫВАЕМ ИХ
            if "thoughts" in msg and msg["thoughts"]:
                with st.expander("🧠 Показать ход мыслей (Chain of Thought)"):
                    st.markdown(msg["thoughts"])
            
            st.markdown(text_part)
            
            col1, col2, col3, _ = st.columns([1, 1, 1, 7])
            with col1:
                if st.button("👍", key=f"like_{i}"): st.toast("Спасибо!")
            with col2:
                if st.button("👎", key=f"dislike_{i}"): st.toast("Оценка снижена.")
            with col3:
                if st.button("🚩", key=f"error_{i}"): 
                    prev = st.session_state.messages[i-1]["content"] if i > 0 else ""
                    brain_models.log_error_to_db(prev, text_part)
                    st.toast("Жалоба зафиксирована!")
        else:
            st.markdown(content)

st.markdown("---")
mode_selection = st.radio("Режим:", ["🚀 Авто", "🌐 Поиск", "🧠 SibThink"], horizontal=True, label_visibility="collapsed")
current_mode = {"🚀 Авто": "normal", "🌐 Поиск": "search", "🧠 SibThink": "sibthink"}.get(mode_selection, "normal")

if prompt := st.chat_input("Введите запрос..."):
    with st.chat_message("user"): st.markdown(prompt)
    st.session_state.messages.append({"role": "user", "content": prompt})
    
    with st.chat_message("assistant", avatar="🤖"):
        with st.spinner("Думаю..."):
            response, thoughts = st.session_state.ai_brain.ask(prompt, mode=current_mode)
            display_response = response.split("\n\n[AGENT_ID:")[0] if "[AGENT_ID:" in response else response
            
            # Показываем мысли, если они есть
            if thoughts:
                with st.expander("🧠 Показать ход мыслей (Chain of Thought)"):
                    st.markdown(thoughts)
            
            st.markdown(display_response)
            
    st.session_state.messages.append({"role": "assistant", "content": response, "avatar": "🤖", "thoughts": thoughts})
    st.rerun()
