
import os
import sqlite3
from datetime import date, datetime

import streamlit as st
from google import genai

# ==================================================
# CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="NexaAI - Intelligent Assistant",
    page_icon="🤖",
    layout="wide"
)

DB_FILE = "nexaai.db"
MODEL_NAME = "gemini-3.5-flash-lite"

# ==================================================
# DATABASE
# ==================================================

def get_connection():
    return sqlite3.connect(DB_FILE, check_same_thread=False)

def initialize_database():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task TEXT NOT NULL,
                due_date TEXT NOT NULL,
                status TEXT DEFAULT 'Pending'
            )
        """)
        conn.commit()

def add_task(task, due_date):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO tasks (task, due_date) VALUES (?, ?)",
            (task, str(due_date))
        )
        conn.commit()

def get_tasks():
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, task, due_date, status FROM tasks ORDER BY due_date"
        ).fetchall()

def complete_task(task_id):
    with get_connection() as conn:
        conn.execute(
            "UPDATE tasks SET status = 'Completed' WHERE id = ?",
            (task_id,)
        )
        conn.commit()

def delete_task(task_id):
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM tasks WHERE id = ?",
            (task_id,)
        )
        conn.commit()

initialize_database()

# ==================================================
# AI ENGINE
# ==================================================

def get_api_key():
    try:
        return st.secrets.get(
            "GEMINI_API_KEY",
            os.getenv("GEMINI_API_KEY", "")
        )
    except Exception:
        return os.getenv("GEMINI_API_KEY", "")

def ask_ai(question, history):
    api_key = get_api_key()

    if not api_key:
        return "Gemini API key is missing. Add GEMINI_API_KEY in Streamlit Secrets."

    try:
        client = genai.Client(api_key=api_key)

        conversation = "\n".join(
            f"{item['role']}: {item['content']}"
            for item in history[-12:]
        )

        prompt = f"""
You are NexaAI, an intelligent personal assistant.

Your purpose:
1. Help users manage everyday tasks.
2. Help with learning and productivity.
3. Create practical daily plans.
4. Give personalized recommendations.
5. Answer questions clearly and accurately.

Be friendly, intelligent and concise.
Never claim to have performed an action unless it was actually performed.

Conversation:
{conversation}

User's latest question:
{question}

Respond as NexaAI.
"""

        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=prompt
        )

        return response.text or "I couldn't generate a response. Please try again."

    except Exception as error:
        return f"AI connection error: {str(error)}"

# ==================================================
# DESIGN
# ==================================================

st.markdown("""
<style>
.stApp {
    background: linear-gradient(135deg, #071426, #122c48);
    color: #ffffff;
}
.main-title {
    font-size: 42px;
    font-weight: 800;
    color: #52d9ff;
}
.subtitle {
    font-size: 16px;
    color: #b5c8dc;
}
div.stButton > button {
    border-radius: 10px;
}
</style>
""", unsafe_allow_html=True)

# ==================================================
# SIDEBAR
# ==================================================

st.sidebar.markdown("# 🤖 NexaAI")
st.sidebar.caption("Think Smarter. Work Faster. Live Better.")

page = st.sidebar.radio(
    "Navigation",
    [
        "Dashboard",
        "AI Assistant",
        "My Tasks",
        "Daily Planner",
        "Recommendations",
        "About"
    ]
)

st.sidebar.divider()
st.sidebar.caption("NexaAI Version 2.0")

# ==================================================
# HEADER
# ==================================================

st.markdown(
    '<div class="main-title">NexaAI 🤖</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="subtitle">Your Intelligent Daily Life Assistant</div>',
    unsafe_allow_html=True
)

st.divider()

# ==================================================
# DASHBOARD
# ==================================================

if page == "Dashboard":

    tasks = get_tasks()
    pending = sum(1 for t in tasks if t[3] == "Pending")
    completed = sum(1 for t in tasks if t[3] == "Completed")

    st.subheader("Welcome to NexaAI!")

    st.write(
        "Your AI-powered companion for productivity, "
        "planning and everyday decisions."
    )

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Tasks", len(tasks))
    col2.metric("Pending Tasks", pending)
    col3.metric("Completed Tasks", completed)

    st.subheader("What would you like to do?")

    col1, col2 = st.columns(2)

    with col1:
        st.info("💬 AI Assistant\n\nAsk questions and get intelligent responses.")

        st.info("📅 Daily Planner\n\nOrganize your day effectively.")

    with col2:
        st.info("✅ Task Manager\n\nCreate and track your tasks.")

        st.info("💡 Recommendations\n\nGet productivity suggestions.")

# ==================================================
# AI ASSISTANT
# ==================================================

elif page == "AI Assistant":

    st.subheader("💬 Chat with NexaAI")

    st.caption("Powered by Google Gemini")

    if "messages" not in st.session_state:
        st.session_state.messages = []

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    question = st.chat_input("Ask NexaAI anything...")

    if question:

        st.session_state.messages.append({
            "role": "user",
            "content": question
        })

        with st.chat_message("user"):
            st.markdown(question)

        with st.chat_message("assistant"):

            with st.spinner("NexaAI is thinking..."):

                answer = ask_ai(
                    question,
                    st.session_state.messages
                )

                st.markdown(answer)

        st.session_state.messages.append({
            "role": "assistant",
            "content": answer
        })

    if st.button("Clear Chat"):
        st.session_state.messages = []
        st.rerun()

# ==================================================
# TASK MANAGER
# ==================================================

elif page == "My Tasks":

    st.subheader("✅ Smart Task Manager")

    with st.form("add_task_form", clear_on_submit=True):

        task_name = st.text_input("Enter your task")

        due_date = st.date_input(
            "Due date",
            value=date.today()
        )

        submitted = st.form_submit_button("Add Task")

        if submitted:

            if task_name.strip():

                add_task(task_name.strip(), due_date)

                st.success("Task added successfully!")

                st.rerun()

            else:
                st.warning("Please enter a task.")

    st.divider()

    st.write("### Your Tasks")

    tasks = get_tasks()

    if not tasks:
        st.info("No tasks yet. Add your first task!")

    for task_id, task_name, due_date, status in tasks:

        with st.container(border=True):

            col1, col2, col3 = st.columns([4, 2, 2])

            with col1:
                st.write(f"**{task_name}**")
                st.caption(f"Due: {due_date}")

            with col2:

                if status == "Completed":
                    st.success("Completed")
                else:
                    st.warning("Pending")

            with col3:

                if status == "Pending":

                    if st.button("Mark Done", key=f"done_{task_id}"):

                        complete_task(task_id)
                        st.rerun()

                if st.button("Delete", key=f"delete_{task_id}"):

                    delete_task(task_id)
                    st.rerun()

# ==================================================
# DAILY PLANNER
# ==================================================

elif page == "Daily Planner":

    st.subheader("📅 Your Daily Planner")

    st.write(f"Today: {date.today().strftime('%d %B %Y')}")

    morning = st.text_area("🌅 Morning priorities")

    afternoon = st.text_area("☀️ Afternoon priorities")

    evening = st.text_area("🌙 Evening priorities")

    if st.button("Create Daily Plan"):

        st.markdown("### Your Schedule")

        st.write("**Morning:**", morning or "No tasks added")

        st.write("**Afternoon:**", afternoon or "No tasks added")

        st.write("**Evening:**", evening or "No tasks added")

        st.success("Your daily plan is ready!")

    st.divider()

    st.write("### Today's Task Overview")

    today_tasks = [
        t for t in get_tasks()
        if t[2] == str(date.today())
    ]

    for task in today_tasks:
        st.write(f"- {task[1]} — {task[3]}")

# ==================================================
# RECOMMENDATIONS
# ==================================================

elif page == "Recommendations":

    st.subheader("💡 Personalized Recommendations")

    goal = st.selectbox(
        "Select your goal",
        [
            "Improve productivity",
            "Learn programming",
            "Prepare for interviews",
            "Improve fitness",
            "Manage time",
            "Improve study habits"
        ]
    )

    if st.button("Generate Recommendations"):

        prompt = (
            f"Give five practical and personalized recommendations "
            f"for someone whose goal is: {goal}. "
            f"Use simple English and actionable steps."
        )

        with st.spinner("Preparing recommendations..."):

            result = ask_ai(prompt, [])

        st.markdown(result)

# ==================================================
# ABOUT
# ==================================================

elif page == "About":

    st.subheader("About NexaAI")

    st.write("""
    NexaAI is an AI-powered daily-life assistant.

    ### Core Features

    - Natural language AI conversations
    - Smart task management
    - Daily planning
    - Personalized recommendations
    - Persistent task storage

    ### Technology Stack

    - Python
    - Streamlit
    - Google Gemini API
    - SQLite

    ### Hackathon Theme

    AI, Agentic Intelligence & Cognitive Systems

    **Tagline:** Think Smarter. Work Faster. Live Better.
    """)

# ==================================================
# FOOTER
# ==================================================

st.divider()

st.caption(
    "NexaAI | Your Intelligent Daily Life Assistant | Built with Python and AI"
)
