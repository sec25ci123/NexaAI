
import os
import re
import sqlite3
from datetime import date, datetime, timedelta

import streamlit as st
from google import genai

# =====================================================
# NEXAAI V3.1 - CONFIGURATION
# =====================================================

st.set_page_config(
    page_title="NexaAI | Intelligent Assistant",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

MODEL = "gemini-3.5-flash-lite"
DB = "nexaai.db"

# =====================================================
# DATABASE
# =====================================================

def db():
    return sqlite3.connect(DB, check_same_thread=False)


def initialize():
    with db() as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task TEXT NOT NULL,
            due_date TEXT NOT NULL,
            priority TEXT DEFAULT 'Medium',
            status TEXT DEFAULT 'Pending',
            created_at TEXT
        )
        """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            memory TEXT NOT NULL,
            created_at TEXT
        )
        """)
        conn.commit()


def add_task(name, due, priority="Medium"):
    with db() as conn:
        conn.execute(
            """INSERT INTO tasks
            (task, due_date, priority, created_at)
            VALUES (?, ?, ?, ?)""",
            (name, str(due), priority, datetime.now().isoformat())
        )
        conn.commit()


def get_tasks():
    with db() as conn:
        return conn.execute(
            """SELECT id, task, due_date, priority, status
            FROM tasks ORDER BY due_date ASC"""
        ).fetchall()


def update_task(task_id, status):
    with db() as conn:
        conn.execute(
            "UPDATE tasks SET status=? WHERE id=?",
            (status, task_id)
        )
        conn.commit()


def remove_task(task_id):
    with db() as conn:
        conn.execute(
            "DELETE FROM tasks WHERE id=?",
            (task_id,)
        )
        conn.commit()


def save_memory(value):
    with db() as conn:
        conn.execute(
            "INSERT INTO memories (memory, created_at) VALUES (?, ?)",
            (value, datetime.now().isoformat())
        )
        conn.commit()


def get_memories():
    with db() as conn:
        return conn.execute(
            "SELECT memory FROM memories ORDER BY id DESC LIMIT 15"
        ).fetchall()


initialize()

# =====================================================
# GEMINI AI ENGINE
# =====================================================

def get_key():
    try:
        return st.secrets["GEMINI_API_KEY"]
    except Exception:
        return os.getenv("GEMINI_API_KEY", "")


def ask_gemini(question, history):

    key = get_key()

    if not key:
        return (
            "Gemini API key is missing. "
            "Add GEMINI_API_KEY in Streamlit Secrets."
        )

    try:
        client = genai.Client(api_key=key)

        task_context = "\n".join(
            f"Task {t[0]}: {t[1]}, due {t[2]}, "
            f"priority {t[3]}, status {t[4]}"
            for t in get_tasks()
        )

        memory_context = "\n".join(
            item[0] for item in get_memories()
        )

        conversation = "\n".join(
            f"{m['role']}: {m['content']}"
            for m in history[-12:]
        )

        prompt = f"""
You are NexaAI, a helpful intelligent personal assistant.

Your capabilities:
- Answer questions.
- Explain concepts.
- Help users plan their day.
- Recommend productivity improvements.
- Help with education and technology.
- Assist with everyday activities.
- Help users manage their tasks.

Existing tasks:
{task_context}

User memories:
{memory_context}

Conversation:
{conversation}

Latest user message:
{question}

Instructions:
- Use clear, simple language.
- Be practical and friendly.
- Give structured answers.
- Remember the conversation context.
- Do not claim to perform actions that were not completed.
- Suggest useful next steps when appropriate.
"""

        response = client.models.generate_content(
            model=MODEL,
            contents=prompt
        )

        return response.text or "Please try again."

    except Exception as e:
        return f"AI connection error: {str(e)}"


# =====================================================
# AGENT ENGINE
# =====================================================

def execute_agent(message):

    text = message.strip()
    lower = text.lower()

    # ADD TASK

    add_match = re.match(
        r"^(?:add|create|remember|schedule)\s+"
        r"(?:a\s+)?task\s*[:\-]?\s*(.+)$",
        text,
        re.I
    )

    if add_match:

        task_name = add_match.group(1).strip()
        due = date.today()

        if "tomorrow" in task_name.lower():

            due = date.today() + timedelta(days=1)

            task_name = re.sub(
                r"\btomorrow\b",
                "",
                task_name,
                flags=re.I
            ).strip()

        elif "today" in task_name.lower():

            task_name = re.sub(
                r"\btoday\b",
                "",
                task_name,
                flags=re.I
            ).strip()

        if not task_name:
            return "Please provide a task name."

        add_task(task_name, due)

        return (
            f"✅ Task created successfully!\n\n"
            f"**Task:** {task_name}\n\n"
            f"**Due:** {due}"
        )

    # SHOW TASKS

    if any(x in lower for x in [
        "show my tasks",
        "list my tasks",
        "view tasks",
        "what are my tasks",
        "my tasks"
    ]):

        tasks = get_tasks()

        if not tasks:
            return "You don't have any tasks yet."

        result = ["### Your tasks"]

        for t in tasks:
            result.append(
                f"- **#{t[0]} {t[1]}** | "
                f"{t[2]} | {t[3]} | {t[4]}"
            )

        return "\n".join(result)

    # COMPLETE TASK

    done_match = re.search(
        r"(?:complete|finish|done)\s+"
        r"(?:task\s*)?#?(\d+)",
        lower
    )

    if done_match:

        task_id = int(done_match.group(1))
        tasks = get_tasks()

        if any(t[0] == task_id for t in tasks):

            update_task(task_id, "Completed")

            return f"✅ Task #{task_id} completed!"

        return "I couldn't find that task ID."

    # DELETE TASK

    delete_match = re.search(
        r"(?:delete|remove)\s+"
        r"(?:task\s*)?#?(\d+)",
        lower
    )

    if delete_match:

        task_id = int(delete_match.group(1))
        tasks = get_tasks()

        if any(t[0] == task_id for t in tasks):

            remove_task(task_id)

            return f"🗑️ Task #{task_id} deleted."

        return "I couldn't find that task ID."

    # SAVE MEMORY

    memory_match = re.match(
        r"^(?:remember that|remember|save this preference)\s+(.+)$",
        text,
        re.I
    )

    if memory_match:

        value = memory_match.group(1).strip()

        if value:

            save_memory(value)

            return (
                f"🧠 Saved to NexaAI memory: **{value}**"
            )

    # GENERAL AI RESPONSE

    return ask_gemini(
        message,
        st.session_state.messages[:-1]
    )


# =====================================================
# INTERFACE DESIGN
# =====================================================

st.markdown("""
<style>

.stApp {
    background: linear-gradient(
        140deg,
        #071321,
        #102b46
    );
    color: white;
}

.main-title {
    color: #50d8ff;
    font-size: 40px;
    font-weight: 800;
}

.sub-title {
    color: #b6c9dd;
    font-size: 16px;
}

[data-testid="stMetric"] {
    background: #17344f;
    padding: 15px;
    border-radius: 12px;
}

.stButton button {
    border-radius: 9px;
    font-weight: 600;
}

[data-testid="stChatInput"] {
    border-radius: 14px;
}

</style>
""", unsafe_allow_html=True)


# =====================================================
# SESSION STATE
# =====================================================

if "messages" not in st.session_state:
    st.session_state.messages = []

if "planner" not in st.session_state:
    st.session_state.planner = {
        "Morning": "",
        "Afternoon": "",
        "Evening": ""
    }


# =====================================================
# SIDEBAR
# =====================================================

st.sidebar.title("🤖 NexaAI")

st.sidebar.caption(
    "Your Intelligent Daily Life Assistant"
)

page = st.sidebar.radio(
    "MENU",
    [
        "Dashboard",
        "AI Assistant",
        "My Tasks",
        "Daily Planner",
        "Recommendations",
        "Memory",
        "About"
    ]
)

st.sidebar.divider()

st.sidebar.caption("Powered by Gemini AI")


# =====================================================
# HEADER
# =====================================================

st.markdown(
    '<div class="main-title">NexaAI 🤖</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="sub-title">'
    'Think Smarter. Work Faster. Live Better.'
    '</div>',
    unsafe_allow_html=True
)

st.divider()


# =====================================================
# DASHBOARD
# =====================================================

if page == "Dashboard":

    tasks = get_tasks()

    pending = sum(
        t[4] == "Pending" for t in tasks
    )

    completed = sum(
        t[4] == "Completed" for t in tasks
    )

    st.subheader("Welcome to NexaAI!")

    a, b, c = st.columns(3)

    a.metric("Total Tasks", len(tasks))
    b.metric("Pending", pending)
    c.metric("Completed", completed)

    st.subheader("Today's overview")

    today_tasks = [
        t for t in tasks
        if t[2] == str(date.today())
        and t[4] == "Pending"
    ]

    if today_tasks:

        for t in today_tasks:
            st.write(f"📌 **{t[1]}**")

    else:
        st.info("No pending tasks due today.")

    st.subheader("Quick actions")

    x, y = st.columns(2)

    with x:

        if st.button(
            "💬 Open AI Assistant",
            use_container_width=True
        ):

            st.session_state.quick_page = "AI Assistant"
            st.rerun()

    with y:

        if st.button(
            "➕ Add a Task",
            use_container_width=True
        ):

            st.session_state.quick_page = "My Tasks"
            st.rerun()


# =====================================================
# AI ASSISTANT - MOBILE FRIENDLY CHAT
# =====================================================

elif page == "AI Assistant":

    st.subheader("💬 Talk to NexaAI")

    st.caption(
        "Ask questions, request help or manage your tasks."
    )

    # CHAT HISTORY

    for message in st.session_state.messages:

        with st.chat_message(message["role"]):

            st.markdown(message["content"])

    # NATIVE CHAT INPUT

    user_input = st.chat_input(
        "Message NexaAI..."
    )

    if user_input:

        # Store user message

        st.session_state.messages.append({
            "role": "user",
            "content": user_input
        })

        # Show user message

        with st.chat_message("user"):

            st.markdown(user_input)

        # Generate assistant response

        with st.chat_message("assistant"):

            with st.spinner("NexaAI is thinking..."):

                answer = execute_agent(user_input)

                st.markdown(answer)

        # Store assistant response

        st.session_state.messages.append({
            "role": "assistant",
            "content": answer
        })

    st.divider()

    st.write("### Try these commands")

    examples = [
        "Add task: Study Python tomorrow",
        "Show my tasks",
        "Complete task 1",
        "Remember that I prefer simple English"
    ]

    for example in examples:
        st.code(example)

    if st.button(
        "🗑️ Clear conversation",
        use_container_width=True
    ):

        st.session_state.messages = []
        st.rerun()


# =====================================================
# TASK MANAGER
# =====================================================

elif page == "My Tasks":

    st.subheader("✅ Smart Task Manager")

    with st.form(
        "task_form",
        clear_on_submit=True
    ):

        name = st.text_input("Task name")

        due = st.date_input(
            "Due date",
            value=date.today()
        )

        priority = st.selectbox(
            "Priority",
            ["High", "Medium", "Low"]
        )

        submit = st.form_submit_button(
            "Create Task"
        )

        if submit:

            if name.strip():

                add_task(
                    name.strip(),
                    due,
                    priority
                )

                st.success("Task saved!")
                st.rerun()

            else:

                st.warning("Enter a task name.")

    st.divider()

    st.write("### All Tasks")

    for t in get_tasks():

        with st.container(border=True):

            st.markdown(
                f"**#{t[0]} — {t[1]}**"
            )

            st.caption(
                f"Due: {t[2]} | "
                f"Priority: {t[3]} | "
                f"Status: {t[4]}"
            )

            c1, c2 = st.columns(2)

            with c1:

                if t[4] == "Pending":

                    if st.button(
                        "Complete",
                        key=f"complete_{t[0]}"
                    ):

                        update_task(t[0], "Completed")
                        st.rerun()

            with c2:

                if st.button(
                    "Delete",
                    key=f"delete_{t[0]}"
                ):

                    remove_task(t[0])
                    st.rerun()


# =====================================================
# DAILY PLANNER
# =====================================================

elif page == "Daily Planner":

    st.subheader("📅 Smart Daily Planner")

    st.write(
        date.today().strftime("%A, %d %B %Y")
    )

    for period in [
        "Morning",
        "Afternoon",
        "Evening"
    ]:

        st.session_state.planner[period] = st.text_area(
            f"{period} priorities",
            value=st.session_state.planner[period],
            key=f"planner_{period}"
        )

    if st.button("Generate My Plan"):

        st.markdown("### Your Daily Schedule")

        for period, content in st.session_state.planner.items():

            st.markdown(f"**{period}**")

            st.write(
                content or "No activities planned."
            )

        st.success("Daily plan generated!")

    st.caption(
        "Planner entries are currently stored for this session."
    )


# =====================================================
# RECOMMENDATIONS
# =====================================================

elif page == "Recommendations":

    st.subheader("💡 AI Recommendations")

    goal = st.selectbox(
        "Choose your goal",
        [
            "Improve productivity",
            "Learn Python",
            "Prepare for interviews",
            "Improve study habits",
            "Manage time",
            "Improve fitness"
        ]
    )

    if st.button("Get AI Recommendations"):

        with st.spinner(
            "Generating personalized suggestions..."
        ):

            answer = ask_gemini(
                f"Give me five practical recommendations "
                f"for this goal: {goal}.",
                []
            )

        st.markdown(answer)


# =====================================================
# MEMORY
# =====================================================

elif page == "Memory":

    st.subheader("🧠 NexaAI Memory")

    st.write(
        "Information you explicitly ask NexaAI to remember."
    )

    memories = get_memories()

    if memories:

        for memory in memories:
            st.info(memory[0])

    else:

        st.info("No memories saved yet.")

    st.caption(
        "Example: Remember that I prefer simple English."
    )


# =====================================================
# ABOUT
# =====================================================

elif page == "About":

    st.subheader("About NexaAI")

    st.write("""
    NexaAI is an intelligent personal assistant built
    around AI, natural language processing and agentic
    task execution.

    **Features**

    - Gemini-powered AI conversations
    - Natural language task commands
    - Task management with SQLite
    - Conversation history
    - User memory
    - Daily planner
    - AI recommendations

    **Technology**

    - Python
    - Streamlit
    - Google Gemini API
    - SQLite

    **Hackathon Theme**

    AI, Agentic Intelligence & Cognitive Systems
    """)


# =====================================================
# FOOTER
# =====================================================

st.divider()

st.caption(
    "NexaAI V3.1 | Built with Python + Gemini AI"
)
