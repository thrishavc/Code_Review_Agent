import os
import streamlit as st
from dotenv import load_dotenv
from groq import Groq
from hindsight_client import Hindsight

# 1. Load API keys
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
HINDSIGHT_API_KEY = os.getenv("HINDSIGHT_API_KEY", "").strip()
HINDSIGHT_BASE_URL = os.getenv("HINDSIGHT_BASE_URL", "https://api.hindsight.ai").strip()

st.set_page_config(page_title="CodeSense AI | Stateful Code Reviewer", layout="wide")

if not GROQ_API_KEY or not HINDSIGHT_API_KEY:
    st.error("Missing API keys! Add GROQ_API_KEY and HINDSIGHT_API_KEY to your .env file.")
    st.stop()

# 2. Initialize Clients
groq_client = Groq(api_key=GROQ_API_KEY)
hindsight_client = Hindsight(
    base_url=HINDSIGHT_BASE_URL,
    api_key=HINDSIGHT_API_KEY,
)

BANK_ID = "engineering-code-review-bank"

@st.cache_data(ttl=300)
def get_available_groq_models():
    """Fetch chat models actually enabled on this Groq API key."""
    try:
        models = groq_client.models.list().data
        # Filter out audio/whisper/guard models
        chat_models = [
            m.id for m in models
            if not any(x in m.id.lower() for x in ["whisper", "tts", "guard", "safeguard", "embed"])
        ]
        return sorted(chat_models) if chat_models else ["openai/gpt-oss-120b"]
    except Exception:
        return ["openai/gpt-oss-120b"]

# 3. Pre-loaded Realistic Sample PRs for your Demo
SAMPLE_PRS = {
    "Custom Input": "",
    "PR #101: User Auth Endpoint": """def login_user(username, password, db):
    print("Attempting login for:", username)
    query = f"SELECT * FROM users WHERE username = '{username}' AND password = '{password}'"
    user = db.execute(query).fetchone()
    if user:
        return {"status": "ok", "user_id": user[0]}
    return None""",
    "PR #102: Payment Processing": """def process_payment(user_id, amount):
    print(f"Charging {user_id} amount {amount}")
    if amount <= 0:
        return False
    # Call external gateway
    res = gateway.charge(user_id, amount)
    return res""",
}

# 4. Helper Functions for Hindsight & Groq
def recall_team_standards(code_snippet: str):
    """Fetch learned team coding standards from Hindsight."""
    try:
        query = f"Team coding standards, architectural rules, and past code review feedback relevant to: {code_snippet[:400]}"
        response = hindsight_client.recall(bank_id=BANK_ID, query=query)
        items = getattr(response, "results", response) or []
        return [getattr(m, "text", str(m)) for m in items]
    except Exception as e:
        st.sidebar.warning(f"Recall error: {e}")
        return []

def retain_team_rule(rule_text: str):
    """Save a new coding standard or feedback into Hindsight."""
    try:
        hindsight_client.retain(bank_id=BANK_ID, content=rule_text)
        return True
    except Exception as e:
        st.error(f"Retain error: {e}")
        return False

def reflect_team_patterns():
    """Synthesize recurring team conventions using Hindsight reflect."""
    try:
        res = hindsight_client.reflect(
            bank_id=BANK_ID,
            query="Summarize our engineering team's core coding standards and recurring code review rules."
        )
        return getattr(res, "text", str(res))
    except Exception as e:
        return f"Reflect error: {e}"

def run_code_review(code_snippet: str, recalled_memories: list, use_memory: bool, model_name: str):
    """Call Groq LLM for a structured code review."""
    memory_context = (
        "\n".join([f"- {m}" for m in recalled_memories])
        if (use_memory and recalled_memories)
        else "No team-specific rules recalled."
    )

    system_prompt = f"""You are a Senior Staff Engineer performing a Pull Request code review.
Apply the following team-specific standards recalled from past reviews (if any):
{memory_context}

Return your review in this exact structured Markdown format:
### 1. Severity Summary
(High / Medium / Low — 1 line)

### 2. Team Standard Violations (From Memory)
(Explicitly cite any violated team rules from the recalled memory above. If none apply, write 'None'.)

### 3. General Bugs & Security Issues
(Bullet points of general code issues)

### 4. Suggested Fix
(Clean, refactored code block)"""

    try:
        completion = groq_client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Review this code:\n```python\n{code_snippet}\n```"},
            ],
            temperature=0.2,
        )
        return completion.choices[0].message.content
    except Exception as e:
        return f"Groq API Error: {e}"

# 5. UI Layout
st.title("CodeSense AI — Stateful Code Review Agent")
st.caption("Powered by Hindsight Agent Memory & Groq")

# Sidebar: Hindsight Memory Inspector
with st.sidebar:
    st.header("Hindsight Memory Inspector")
    use_memory = st.toggle(
        "Enable Hindsight Memory",
        value=True,
        help="Toggle OFF to show generic stateless review vs ON for memory-powered review.",
    )
    available_models = get_available_groq_models()
    selected_model = st.selectbox("Groq Model:", available_models)

    st.divider()
    st.subheader("Teach the Agent a Team Rule")
    new_rule = st.text_area(
        "Add a coding standard or review correction:",
        placeholder="e.g., Never use print() in production code; always use Python's logging module. All functions must have type hints.",
    )
    if st.button("Save to Hindsight (Retain)", use_container_width=True):
        if new_rule.strip():
            with st.spinner("Retaining rule in Hindsight..."):
                if retain_team_rule(f"Team Engineering Standard: {new_rule.strip()}"):
                    st.success("Rule retained in Hindsight!")
        else:
            st.warning("Enter a rule first.")

    st.divider()
    if st.button("Reflect on Team Standards", use_container_width=True):
        with st.spinner("Reflecting across memory bank..."):
            st.session_state["reflection"] = reflect_team_patterns()
    if "reflection" in st.session_state:
        st.info(st.session_state["reflection"])

# Main Split Screen
col1, col2 = st.columns([1, 1])

with col1:
    st.subheader("1. Pull Request Code")
    selected_pr = st.selectbox("Load a sample PR:", list(SAMPLE_PRS.keys()), index=1)
    code_input = st.text_area("Code to review:", value=SAMPLE_PRS[selected_pr], height=280)
    review_btn = st.button("Run Code Review", type="primary", use_container_width=True)

with col2:
    st.subheader("2. Agent Review & Recalled Context")
    if review_btn and code_input.strip():
        recalled = []
        if use_memory:
            with st.spinner("Recalling team standards from Hindsight..."):
                recalled = recall_team_standards(code_input)

        with st.expander(f"Recalled Memories ({len(recalled)})", expanded=True):
            if recalled:
                for mem in recalled:
                    st.markdown(f"- {mem}")
            else:
                st.caption("No memories recalled (either memory is toggled OFF or bank is empty).")

        with st.spinner(f"Reviewing code with {selected_model}..."):
            review_output = run_code_review(code_input, recalled, use_memory, selected_model)
        st.markdown(review_output)