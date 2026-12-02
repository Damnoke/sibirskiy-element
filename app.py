import streamlit as st
import brain_models
import PyPDF2
import sqlite3
import time
from brain_core import MasterAI

st.set_page_config(page_title="Сибирский Элемент v4.6", page_icon="💊", layout="wide")

if "ai_brain" not in st.session_state or st.session_state.get("version") != "4.6":
    st.session_state.ai_brain = MasterAI()
    st.session_state.version = "4.6"

if "messages" not in st.session_state: st.session_state.messages = []

with st.sidebar:
    st.title("🏢 Сибирский Элемент")
    st.caption("v4.6 Рефлексия")
    
    with st.expander("⚙️ Обучение (Архитектор)"):
        agent_names = [a.name for a in brain_models.ALL_AGENTS]
        selected_agent = st.selectbox("Отдел:", agent_names)
        text_input = st.text_area("Текст:", height=100)
        if st.button("Обучить"):
            if text_input.strip():
                agent = next(a for a in brain_models.ALL_AGENTS if a.name == selected_agent)
                st.success(agent.read_book(text_input))
                st.rerun()

    with st.expander("🚨 Жалобы"): st.info("Здесь будут жалобы")
    with st.expander("🧠 Блок обучения"): st.success("ИИ знает всё!")

st.title("💊 Аптечный помощник (v4.6)")
st.markdown("Спросите про препарат (например, 'Ибупрофен'). ИИ покажет свой ход мыслей.")

for i, msg in enumerate(st.session_state.messages):
    with st.chat_message(msg["role"], avatar=msg.get("avatar")):
        content = msg["content"]
        
        if msg["role"] == "assistant" and "[AGENT_ID:" in content:
            parts = content.split("\n\n[AGENT_ID:")
            text_part = parts[0]
            
            # ЕСЛИ ЕСТЬ МЫСЛИ - ПОКАЗЫВАЕМ ИХ В ВЫПАДАЮЩЕМ ОКНЕ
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
                if st.button("🚩", key=f"error_{i}"): st.toast("Жалоба зафиксирована!")
        else:
            st.markdown(content)

st.markdown("---")
mode_selection = st.radio("Режим:", ["🚀 Авто", "🌐 Поиск", "🧠 SibThink"], horizontal=True, label_visibility="collapsed")
current_mode = {"🚀 Авто": "normal", "🌐 Поиск": "search", "🧠 SibThink": "sibthink"}.get(mode_selection, "normal")

if prompt := st.chat_input("Введите запрос..."):
    with st.chat_message("user"): st.markdown(prompt)
    st.session_state.messages.append({"role": "user", "content": prompt})
    
    with st.chat_message("assistant", avatar="🤖"):
        with st.spinner("Думаю (10 вариантов)..."):
            response, thoughts = st.session_state.ai_brain.ask(prompt, mode=current_mode)
            display_response = response.split("\n\n[AGENT_ID:")[0] if "[AGENT_ID:" in response else response
            
            if thoughts:
                with st.expander("🧠 Показать ход мыслей (Chain of Thought)"):
                    st.markdown(thoughts)
            
            st.markdown(display_response)
            
    st.session_state.messages.append({"role": "assistant", "content": response, "avatar": "🤖", "thoughts": thoughts})
    st.rerun()
