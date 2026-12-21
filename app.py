
import streamlit as st
import sqlite3
import os
from datetime import datetime, date
from google import genai

# ---------------- CONFIGURATION ----------------
st.set_page_config(
    page_title="NexaAI",
    page_icon="🤖",
    layout="wide"
)

st.markdown("""
<style>
.stApp {
    background: linear-gradient(135deg, #081426, #142b45);
    color: white;
}
.main-title {
    font-size: 42px;
    font-weight: bold;
    color: #55d6ff;
}
.subtitle {
    color: #b5c8dc;
    font-size: 16px;
}
</style>
""", unsafe_allow_html=True)

# ---------------- DATABASE ----------------
conn = sqlite3.connect("nexaai.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task TEXT NOT NULL,
    due_date TEXT,
    status TEXT DEFAULT 'Pending'
)
""")
conn.commit()

# ---------------- SESSION ----------------
if "messages" not in st.session_state:
    st.session_state.messages = []

if "user_name" not in st.session_state:
    st.session_state.user_name = "Friend"

# ---------------- AI ENGINE ----------------
def ask_ai(question, history):
    api_key = st.secrets.get("GEMINI_API_KEY", os.getenv("GEMINI_API_KEY", ""))

    if not api_key:
        return (
            "I'm NexaAI! My AI connection is not configured yet. "
            "Add your Gemini API key in Streamlit Secrets to enable AI responses."
        )

    try:
        client = genai.Client(api_key=api_key)
        context = "\n".join(
            f"{m['role']}: {m['content']}" for m in history[-10:]
        )
        prompt = f"""
You are NexaAI, a helpful intelligent daily-life assistant.
Be friendly, practical and concise.
Help with planning, productivity, learning and everyday tasks.

Conversation:
{context}

User: {question}
NexaAI:
"""
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt
        )
        return response.text or "I couldn't generate a response. Try again."
    except Exception as e:
        return f"AI connection error: {str(e)}"

# ---------------- SIDEBAR ----------------
st.sidebar.title("🤖 NexaAI")
st.sidebar.caption("Think Smarter. Work Faster. Live Better.")

page = st.sidebar.radio(
    "Navigate",
    ["AI Assistant", "My Tasks", "Daily Planner", "Recommendations", "About"]
)

st.sidebar.divider()
st.sidebar.write("Your personal productivity partner.")
st.sidebar.caption("NexaAI v1.0")

# ---------------- HEADER ----------------
st.markdown('<div class="main-title">NexaAI 🤖</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="subtitle">Your Intelligent Daily Life Assistant</div>',
    unsafe_allow_html=True
)
st.divider()

# ---------------- AI CHAT ----------------
if page == "AI Assistant":
    st.subheader("💬 Chat with NexaAI")
    st.write("Ask me anything about your daily life, learning or productivity.")

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    question = st.chat_input("How can I help you today?")

    if question:
        st.session_state.messages.append({
            "role": "user",
            "content": question
        })

        with st.chat_message("user"):
            st.markdown(question)

        with st.chat_message("assistant"):
            with st.spinner("NexaAI is thinking..."):
                answer = ask_ai(question, st.session_state.messages)
                st.markdown(answer)

        st.session_state.messages.append({
            "role": "assistant",
            "content": answer
        })

    if st.button("Clear conversation"):
        st.session_state.messages = []
        st.rerun()

# ---------------- TASK MANAGER ----------------
elif page == "My Tasks":
    st.subheader("✅ Task Manager")

    with st.form("task_form", clear_on_submit=True):
        task = st.text_input("Enter your task")
        due = st.date_input("Due date", value=date.today())
        add = st.form_submit_button("Add Task")

        if add:
            if task.strip():
                cursor.execute(
                    "INSERT INTO tasks (task, due_date) VALUES (?, ?)",
                    (task.strip(), str(due))
                )
                conn.commit()
                st.success("Task added!")
                st.rerun()
            else:
                st.warning("Please enter a task.")

    st.divider()
    st.write("### Your Tasks")

    cursor.execute("SELECT id, task, due_date, status FROM tasks ORDER BY id DESC")
    tasks = cursor.fetchall()

    if not tasks:
        st.info("No tasks yet. Add your first task!")
    else:
        for task_id, task_name, due_date, status in tasks:
            col1, col2, col3 = st.columns([4, 2, 1])
            with col1:
                st.write(f"**{task_name}**")
            with col2:
                st.caption(f"Due: {due_date}")
            with col3:
                if status == "Pending":
                    if st.button("Done", key=f"done_{task_id}"):
                        cursor.execute(
                            "UPDATE tasks SET status='Completed' WHERE id=?",
                            (task_id,)
                        )
                        conn.commit()
                        st.rerun()
                else:
                    st.success("Completed")

# ---------------- DAILY PLANNER ----------------
elif page == "Daily Planner":
    st.subheader("📅 Daily Planner")

    today = date.today()
    st.info(f"Today's date: {today.strftime('%d %B %Y')}")

    st.write("### Plan your day")

    morning = st.text_area("🌅 Morning priorities")
    afternoon = st.text_area("☀️ Afternoon priorities")
    evening = st.text_area("🌙 Evening priorities")

    if st.button("Generate my daily plan"):
        st.markdown("### Your Daily Plan")
        st.write("**Morning:**", morning or "No priority added")
        st.write("**Afternoon:**", afternoon or "No priority added")
        st.write("**Evening:**", evening or "No priority added")
        st.success("Your daily plan is ready!")

# ---------------- RECOMMENDATIONS ----------------
elif page == "Recommendations":
    st.subheader("💡 Personalized Recommendations")

    goal = st.selectbox(
        "What is your current goal?",
        ["Improve productivity", "Learn programming",
         "Prepare for interviews", "Improve fitness",
         "Manage my time"]
    )

    if st.button("Get Recommendations"):
        suggestions = {
            "Improve productivity": [
                "Choose three important tasks each morning.",
                "Use 25-minute focused work sessions.",
                "Review your progress every evening."
            ],
            "Learn programming": [
                "Practice coding for 45 minutes daily.",
                "Build one small project each week.",
                "Revise concepts using active recall."
            ],
            "Prepare for interviews": [
                "Practice aptitude daily.",
                "Solve two coding problems per day.",
                "Conduct one mock interview each week."
            ],
            "Improve fitness": [
                "Follow a consistent exercise routine.",
                "Track your daily steps.",
                "Maintain a regular sleep schedule."
            ],
            "Manage my time": [
                "Create a realistic daily timetable.",
                "Prioritize urgent and important tasks.",
                "Reduce distractions during focus time."
            ]
        }

        for item in suggestions[goal]:
            st.success("💡 " + item)

# ---------------- ABOUT ----------------
elif page == "About":
    st.subheader("About NexaAI")
    st.write("""
    NexaAI is an intelligent daily-life assistant designed
    to make everyday activities easier.

    **Core features**
    - AI-powered natural language conversations
    - Task management
    - Daily planning
    - Personalized recommendations
    - Persistent task storage using SQLite

    **Technology**
    - Python
    - Streamlit
    - Google Gemini API
    - SQLite

    **Tagline:** Think Smarter. Work Faster. Live Better.
    """)

st.divider()
st.caption("NexaAI | AI, Agentic Intelligence & Cognitive Systems")
