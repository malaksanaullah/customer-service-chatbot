import streamlit as st
import requests

st.set_page_config(page_title="SupportBot | Multi-Tenant", page_icon="💬", layout="centered")

BACKEND_URL = "http://localhost:8000"

# ---------- Base dark theme styling ----------
st.markdown("""
<style>
    .stApp { background-color: #0e1117; color: #e6e6e6; }
    .chat-bubble-user {
        background-color: #2b6cb0; color: white; padding: 10px 14px;
        border-radius: 14px 14px 2px 14px; margin: 6px 0; max-width: 80%; margin-left: auto;
    }
    .ticket-badge {
        background-color: #742a2a; color: #fed7d7; padding: 4px 10px;
        border-radius: 8px; font-size: 0.8em; display: inline-block; margin: 3px 3px 3px 0;
    }
    .ticket-badge-resolved {
        background-color: #22543d; color: #c6f6d5; padding: 4px 10px;
        border-radius: 8px; font-size: 0.8em; display: inline-block; margin: 3px 3px 3px 0;
    }
    .metric-card {
        background-color: #1a202c; padding: 16px; border-radius: 10px; text-align: center;
    }
</style>
""", unsafe_allow_html=True)


@st.cache_data(ttl=60)
def fetch_tenants():
    try:
        resp = requests.get(f"{BACKEND_URL}/tenants", timeout=5)
        resp.raise_for_status()
        return resp.json()
    except Exception:
        return []


def fetch_analytics(tenant_id):
    try:
        resp = requests.get(f"{BACKEND_URL}/analytics/{tenant_id}", timeout=5)
        resp.raise_for_status()
        return resp.json()
    except Exception:
        return None


def fetch_tickets(tenant_id):
    try:
        resp = requests.get(f"{BACKEND_URL}/tickets/{tenant_id}", timeout=5)
        resp.raise_for_status()
        return resp.json()
    except Exception:
        return []


def resolve_ticket(tenant_id, ticket_id):
    try:
        requests.post(f"{BACKEND_URL}/tickets/{tenant_id}/{ticket_id}/resolve", timeout=5)
    except Exception:
        pass


# ---------- Session state ----------
if "messages" not in st.session_state:
    st.session_state.messages = {}

tenants = fetch_tenants()

if not tenants:
    st.error("⚠️ Can't reach the backend, or no tenants are seeded yet.\n\n"
              "Run `python seed.py` in the backend folder, then start uvicorn.")
    st.stop()

tenant_by_name = {f"{t['brand_emoji']} {t['display_name']}": t for t in tenants}

# ---------- Sidebar ----------
with st.sidebar:
    st.title("⚙️ Settings")
    api_key = st.text_input("Anthropic API Key", type="password", help="Only used for this session, never stored.")
    st.markdown("---")
    st.subheader("🏢 Select Business")
    selected_label = st.selectbox("This bot is currently chatting as:", list(tenant_by_name.keys()))
    tenant = tenant_by_name[selected_label]
    tenant_id = tenant["tenant_id"]
    brand_color = tenant["brand_color"]

    st.markdown("---")
    view = st.radio("View", ["💬 Chat", "📊 Analytics"])

    st.markdown("---")
    if st.button("🗑️ Clear this business's conversation"):
        st.session_state.messages[tenant_id] = []
        st.rerun()

# Dynamic accent color per tenant
st.markdown(f"""
<style>
    .chat-bubble-bot {{
        background-color: #1e2530; color: #e6e6e6; padding: 10px 14px;
        border-radius: 14px 14px 14px 2px; margin: 6px 0; max-width: 80%;
        border-left: 3px solid {brand_color};
    }}
    .tenant-badge {{
        background-color: #2d3748; color: {brand_color}; padding: 4px 12px;
        border-radius: 8px; font-size: 0.9em; display: inline-block; margin-bottom: 10px; font-weight: 600;
    }}
</style>
""", unsafe_allow_html=True)

st.markdown("## 💬 SupportBot")
st.markdown(f"<span class='tenant-badge'>{tenant['brand_emoji']} Now serving: {tenant['display_name']}</span>",
            unsafe_allow_html=True)

if tenant_id not in st.session_state.messages:
    st.session_state.messages[tenant_id] = []

# ============================================================
# CHAT VIEW
# ============================================================
if view == "💬 Chat":
    st.caption("AI customer service assistant — order tracking, FAQs, and human escalation.")

    for msg in st.session_state.messages[tenant_id]:
        css_class = "chat-bubble-user" if msg["role"] == "user" else "chat-bubble-bot"
        st.markdown(f"<div class='{css_class}'>{msg['content']}</div>", unsafe_allow_html=True)

    user_input = st.chat_input(f"Message {tenant['display_name']}...")

    if user_input:
        if not api_key:
            st.error("Please enter your Anthropic API key in the sidebar first.")
        else:
            st.session_state.messages[tenant_id].append({"role": "user", "content": user_input})
            history_payload = [
                {"role": m["role"], "content": m["content"]}
                for m in st.session_state.messages[tenant_id][:-1]
            ]
            with st.spinner("Thinking..."):
                try:
                    resp = requests.post(
                        f"{BACKEND_URL}/chat",
                        json={
                            "tenant_id": tenant_id,
                            "message": user_input,
                            "history": history_payload,
                            "api_key": api_key,
                            "session_id": "streamlit-session"
                        },
                        timeout=30
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    reply = data["reply"]
                except requests.exceptions.ConnectionError:
                    reply = "⚠️ Can't reach the backend. Make sure uvicorn is running on localhost:8000."
                except Exception as e:
                    reply = f"⚠️ Something went wrong: {str(e)}"

            st.session_state.messages[tenant_id].append({"role": "assistant", "content": reply})
            st.rerun()

# ============================================================
# ANALYTICS VIEW
# ============================================================
else:
    st.caption(f"Performance dashboard for {tenant['display_name']}")

    analytics = fetch_analytics(tenant_id)
    if analytics:
        col1, col2, col3 = st.columns(3)
        col1.metric("Total Messages", analytics["total_messages"])
        col2.metric("Resolution Rate", f"{analytics['resolution_rate_pct']}%" if analytics["resolution_rate_pct"] is not None else "—")
        col3.metric("Escalations", analytics["total_escalations"])

        col4, col5 = st.columns(2)
        col4.metric("Open Tickets", analytics["open_tickets"])
        col5.metric("Resolved Tickets", analytics["resolved_tickets"])

        if analytics["top_topics"]:
            st.markdown("#### Top FAQ Topics Matched")
            for t in analytics["top_topics"]:
                st.write(f"**{t['topic']}** — {t['count']} matches")
        else:
            st.info("No FAQ matches logged yet — chat with the bot to generate data.")
    else:
        st.warning("Couldn't load analytics.")

    st.markdown("---")
    st.markdown("#### 🎫 Tickets")
    tickets = fetch_tickets(tenant_id)
    if not tickets:
        st.caption("No tickets yet for this business.")
    else:
        for t in tickets:
            badge_class = "ticket-badge-resolved" if t["status"] == "Resolved" else "ticket-badge"
            cols = st.columns([4, 1])
            with cols[0]:
                st.markdown(
                    f"<span class='{badge_class}'>{t['ticket_id']} · {t['status']}</span> — {t['message'][:80]}",
                    unsafe_allow_html=True
                )
            with cols[1]:
                if t["status"] == "Open":
                    if st.button("Resolve", key=t["ticket_id"]):
                        resolve_ticket(tenant_id, t["ticket_id"])
                        st.rerun()
