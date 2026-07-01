# SupportBot — Multi-Tenant AI Customer Service Chatbot

Project 1 of 20 (NLP series) — full-stack, multi-tenant, LLM-powered customer service platform.

## What it does
- **Multi-tenant**: one bot instance serves 5 separate branded businesses (TechMart, StyleHub, Home Essentials, FreshMart, BookNook), each with its own FAQ knowledge base, orders, tickets, and brand color — fully isolated from each other
- **TF-IDF retrieval**: FAQ matching uses real NLP (TF-IDF + cosine similarity), not keyword overlap — it correctly matches paraphrased questions (e.g. "can I send this back?" → "return policy" FAQ)
- **Persistent storage**: SQLite database, not in-memory — data survives restarts
- **Order lookup**: grounded answers from a per-tenant mock order database
- **Human escalation**: auto-creates support tickets when the bot can't help or the user asks for a human
- **Analytics dashboard**: resolution rate, escalation count, top FAQ topics matched, open/resolved tickets — per business
- **Ticket management**: mark tickets resolved from the UI

Sample order IDs:
- TechMart: `ORD1001`, `ORD1002`
- StyleHub: `ORD2001`, `ORD2002`
- Home Essentials: `ORD3001`
- FreshMart: `ORD4001`
- BookNook: `ORD5001`

## Architecture
```
customer-service-chatbot/
├── backend/
│   ├── main.py          # FastAPI app: /chat /orders /tickets /analytics /tenants
│   ├── chatbot.py         # TF-IDF retrieval, escalation logic, conversation logging
│   ├── data.py             # Data access layer (SQLite queries)
│   ├── database.py        # SQLite schema + connection handling
│   ├── seed.py              # Populates the DB with 5 branded tenants
│   └── requirements.txt
├── frontend/
│   ├── app.py               # Streamlit UI: chat + analytics dashboard, per-tenant branding
│   └── requirements.txt
└── README.md
```

## How it works (the "AI" part)
This is retrieval-grounded and tenant-isolated:
1. User picks a business in the sidebar (sets `tenant_id`).
2. Backend checks for an order ID pattern (e.g. `ORD1001`) and looks it up in *that tenant's* order DB only.
3. Backend runs TF-IDF vectorization over *that tenant's* FAQ corpus + the user's message, then ranks FAQs by cosine similarity — words that are distinctive to a topic (like "warranty" or "exchange") get weighted more heavily than common words, so it generalizes better than simple keyword matching.
4. Order + FAQ context get injected into a system prompt that also tells Claude which business it's speaking for, so it never leaks another tenant's info.
5. Every message is logged to a `conversations` table, which powers the analytics dashboard (resolution rate, top topics, escalation count).
6. If nothing relevant is found, or the user explicitly asks for a human, a ticket is created in that tenant's queue.

## Setup

### 1. Backend
```bash
cd backend
pip install -r requirements.txt
python seed.py          # populates the database — run once, or anytime for a reset
uvicorn main:app --reload --port 8000
```

### 2. Frontend (new terminal)
```bash
cd frontend
pip install -r requirements.txt
streamlit run app.py
```

### 3. Use it
- Open the Streamlit URL (usually `http://localhost:8501`)
- Paste your Anthropic API key in the sidebar
- Pick a business from the dropdown
- Chat, then switch to the **📊 Analytics** view to see resolution rate, top topics, and manage tickets

## What makes this a stronger portfolio piece than v1
- Real persistence (SQLite) instead of data that resets on restart
- Actual NLP technique (TF-IDF/cosine similarity) instead of naive keyword matching — defensible in a viva/interview
- Multi-tenancy is a genuine SaaS architecture pattern, not just a toy feature
- Analytics dashboard gives it a "product," not just a "script" feel
- Clean separation of concerns: database / data access / business logic / API / UI

## Ideas to extend further
- Swap TF-IDF for sentence embeddings (e.g. `sentence-transformers`) for even better semantic matching
- Add real authentication (API keys per tenant) instead of a dropdown
- Move Claude API key handling server-side with proper secrets management
- Deploy backend on Render/Railway, frontend on Streamlit Cloud
- Add a proper admin view that aggregates analytics across all tenants at once

## Note on API key
The key is entered by the user in the sidebar and only kept in the Streamlit session — never stored or logged. For a public deployment, move key handling server-side.
