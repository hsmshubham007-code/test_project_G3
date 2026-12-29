import os
import streamlit as st
from dotenv import load_dotenv
from src.agent.loop import run_agent
from src.agent.model import GroqConfigurationError
load_dotenv()

st.set_page_config(
    page_title="Support Assistant",
    page_icon="💬",
    layout="wide",
)

st.title("💬 Support Assistant")
st.caption("Ask questions about orders, sales, or store policies.")

st.sidebar.header("Configuration")
st.sidebar.info("Uses the local SQLite database and policy documents.")
st.sidebar.caption(f"Model: {os.getenv('GROQ_MODEL', 'default')}")

if "last_result" not in st.session_state:
    st.session_state.last_result = None
if "last_error" not in st.session_state:
    st.session_state.last_error = None

with st.form("question_form"):
    question = st.text_area(
        "Your question",
        placeholder="Ask a question about orders, revenue, or store policies...",
        height=120,
    )
    submitted = st.form_submit_button(
        "Ask Assistant",
        type="primary",
        use_container_width=True,
    )

if submitted:
    st.session_state.last_result = None
    st.session_state.last_error = None

    if not question.strip():
        st.warning("Please enter a question first.")
    else:
        with st.spinner("Thinking..."):
            try:
                st.session_state.last_result = run_agent(question.strip())
            except GroqConfigurationError as exc:
                st.session_state.last_error = f"Configuration error: {exc}"
            except Exception as exc:
                st.session_state.last_error = str(exc)

if st.session_state.last_error:
    st.error(st.session_state.last_error)

result = st.session_state.last_result
if result:
    st.subheader("Answer")
    st.write(result.answer)

    tools = ", ".join(result.tools_used) if result.tools_used else "(none)"
    st.caption(
        f"Tools used: {tools} | Steps: {result.steps} | "
        f"Stop: {result.stop_reason} | Run log: {result.log_path}"
    )