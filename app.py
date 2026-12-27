"""23 · app.py — entry point: Streamlit chat UI, the full secure pipeline.

Access: Google login + an employee allow-list when [auth] secrets exist (see
security/access.py). Without them the app only runs if ALLOW_OPEN_MODE=true.

Run with:  streamlit run app.py
"""

import logging
import os
import uuid

import streamlit as st


def _export_secrets() -> None:
    """Hosts such as Streamlit Community Cloud provide settings as secrets, not
    a .env file. Copy the top-level text values into the environment BEFORE
    hr_assistant.config reads it. Real environment variables win."""
    try:
        for key, value in st.secrets.items():
            if isinstance(value, str):
                os.environ.setdefault(key, value)
    except FileNotFoundError:
        # Streamlit raises this for a missing file AND for one it can't parse.
        # Only a missing file is fine: a broken one must not look like "no login".
        if any(os.path.exists(path) for path in st.get_option("secrets.files")):
            st.error("The secrets file can't be read, so the app is closed. Check its TOML syntax.")
            st.stop()


_export_secrets()

from hr_assistant.agent.semantic_cache import SemanticCache
from hr_assistant.logging_config import configure_logging
from hr_assistant.pipeline import (
    INPUT_BLOCKED_MESSAGE,
    OUTPUT_BLOCKED_MESSAGE,
    ask,
    build_hr_assistant,
)
from hr_assistant.tracing import check_langsmith_tracing

# Guardrail / cache telemetry (INPUT GUARDRAIL:, CACHE HIT, ...) goes
# through logging -> the server console, not the chat UI.
configure_logging()
check_langsmith_tracing()  # logs once whether this run is traced

st.set_page_config(page_title="HR Policy Assistant", page_icon="🤖")
st.title("🤖 HR Policy Assistant")
st.caption("Ask me anything about company HR policy — leave, WFH, notice period, and more.")

from hr_assistant import config
from hr_assistant.security.access import Access, decide_access


def _require_access() -> None:
    """Stop the script here unless this visitor may use the assistant."""
    try:
        auth_configured = bool(st.secrets.get("auth"))
    except FileNotFoundError:
        auth_configured = False

    access = decide_access(
        auth_configured=auth_configured,
        user=st.user.to_dict() if auth_configured else {},
        allowed_emails=config.ALLOWED_EMPLOYEE_EMAILS,
        allow_open_mode=config.ALLOW_OPEN_MODE,
    )
    if access is Access.OPEN:
        st.sidebar.warning("Open local mode — Google login is not configured.")
        return
    if access is Access.MISCONFIGURED:
        st.error(
            "Login is not configured, so the app is closed. Add the [auth] secrets, "
            "or set ALLOW_OPEN_MODE=true for local development."
        )
        st.stop()
    if access is Access.LOGIN:
        st.info("Please log in with your company Google account.")
        st.button("Log in with Google", on_click=st.login, args=("google",))
        st.stop()
    if access is Access.DENIED:
        st.error(f"'{st.user.get('email')}' isn't on the approved employee list.")
        st.button("Log out", on_click=st.logout)
        st.stop()
    st.sidebar.caption(f"Logged in as {st.user.get('email')}")
    st.sidebar.button("Log out", on_click=st.logout)


_require_access()

st.sidebar.caption(f"🛡️ Safety guardrail: {config.GUARDRAIL_PROVIDER}")


@st.cache_resource(show_spinner="Setting up the assistant (only happens once)...")
def get_agent():
    agent, _shared_cache = build_hr_assistant()  # the guarded, clean-collection stack
    return agent


@st.cache_resource(max_entries=200, show_spinner=False)
def get_cache(owner: str) -> SemanticCache:
    """One answer cache per user, so nobody is served another person's answer."""
    return SemanticCache()


agent = get_agent()

if "thread_id" not in st.session_state:
    # One thread_id per browser session — keeps this conversation's memory
    # separate from any other visitor's, and separate from a page refresh
    # if you want a clean slate (see the "New conversation" button below).
    st.session_state.thread_id = str(uuid.uuid4())

if "messages" not in st.session_state:
    st.session_state.messages = []

# The logged-in email, or this browser session when running without login.
if "cache_owner" not in st.session_state:
    st.session_state.cache_owner = st.session_state.thread_id
owner = (st.user.get("is_logged_in") and st.user.get("email")) or st.session_state.cache_owner

if st.sidebar.button("New conversation"):
    st.session_state.thread_id = str(uuid.uuid4())
    st.session_state.messages = []
    st.rerun()

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

question = st.chat_input("Ask a question about HR policy...")

if question:
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                answer = ask(agent, get_cache(owner), question, thread_id=st.session_state.thread_id)
            except Exception:
                # Details go to the server log only, never to the browser.
                logging.getLogger(__name__).exception("Could not answer a question")
                st.error("Something went wrong. Please try again, or start a new conversation.")
                st.stop()
        if answer in (INPUT_BLOCKED_MESSAGE, OUTPUT_BLOCKED_MESSAGE):
            st.warning(answer)
        else:
            st.markdown(answer)

    # Keep the visible transcript in step with the agent's own memory:
    #  - input block  -> ask() kept the prompt out of memory entirely; keep
    #    it out of the transcript too (just the ephemeral warning above).
    #  - output block -> ask() recorded [question, blocked notice] in memory;
    #    mirror that here.
    #  - normal answer / cache hit -> recorded in memory; mirror it here.
    if answer != INPUT_BLOCKED_MESSAGE:
        st.session_state.messages.append({"role": "user", "content": question})
        st.session_state.messages.append({"role": "assistant", "content": answer})
