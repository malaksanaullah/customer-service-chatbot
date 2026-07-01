"""
Core chatbot engine — multi-tenant, TF-IDF retrieval, logged conversations.

Upgrade from v1: FAQ retrieval now uses TF-IDF + cosine similarity instead of
raw keyword overlap. This is a real NLP technique — it weighs rare/distinctive
words more heavily than common ones, so "Can I send this back?" can match a
"return policy" FAQ even without exact word overlap on "return".

Flow:
1. Check for explicit "talk to a human" request -> escalate immediately.
2. Look for an order ID in the message -> look it up in *that tenant's* orders.
3. TF-IDF retrieve relevant FAQs from *that tenant's* knowledge base.
4. Call Claude with a system prompt grounded in the tenant's context + branding.
5. Log every turn to the conversations table (used by the analytics dashboard).
6. If Claude still can't help, auto-escalate.
"""

import re
from typing import Optional
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from data import get_tenant, get_faqs, get_order, create_ticket, log_message

MODEL = "claude-sonnet-4-6"

ORDER_ID_PATTERN = re.compile(r"\bORD\d{3,6}\b", re.IGNORECASE)

ESCALATION_TRIGGERS = [
    "talk to a human", "human agent", "real person", "speak to someone",
    "this isn't helping", "not helpful", "escalate", "manager", "complaint"
]

SIMILARITY_THRESHOLD = 0.12  # below this, we don't consider a FAQ a real match


def find_order_id(text: str):
    match = ORDER_ID_PATTERN.search(text)
    return match.group(0).upper() if match else None


def wants_human(user_message: str) -> bool:
    lowered = user_message.lower()
    return any(trigger in lowered for trigger in ESCALATION_TRIGGERS)


def retrieve_relevant_faqs(faqs: list, user_message: str, top_k: int = 3):
    """TF-IDF + cosine similarity retrieval over this tenant's FAQ corpus."""
    if not faqs:
        return []

    corpus = [f["question"] + " " + f["answer"] for f in faqs]
    vectorizer = TfidfVectorizer(stop_words="english")
    try:
        tfidf_matrix = vectorizer.fit_transform(corpus + [user_message])
    except ValueError:
        return []  # empty vocabulary (e.g. message was only stopwords)

    query_vec = tfidf_matrix[-1]
    doc_vecs = tfidf_matrix[:-1]
    similarities = cosine_similarity(query_vec, doc_vecs).flatten()

    ranked = sorted(zip(similarities, faqs), key=lambda x: x[0], reverse=True)
    return [(score, faq) for score, faq in ranked[:top_k] if score >= SIMILARITY_THRESHOLD]


def build_system_prompt(tenant_name: str, order_context: str, faq_context: str) -> str:
    return f"""You are a friendly, concise customer service assistant for {tenant_name}, an online store in Pakistan.

Rules:
- Only use the information provided below. Never invent order details, policies, or prices.
- Never mention or imply information from any other business — you only know about {tenant_name}.
- If the provided context doesn't answer the question, say you're not sure and offer to connect the customer with a human agent.
- Keep replies short (2-4 sentences), warm, and professional.
- Do not repeat the customer's question back to them.

ORDER CONTEXT:
{order_context or "No specific order was referenced or found."}

RELEVANT FAQ CONTEXT:
{faq_context or "No matching FAQ entries found."}
"""


def get_bot_response(client: Optional[object], tenant_id: str, user_message: str,
                      conversation_history: list, session_id: str = "default"):
    """
    Returns a dict: {"reply": str, "escalated": bool, "ticket": dict|None, "error": str|None}
    """
    tenant = get_tenant(tenant_id)
    if not tenant:
        return {"reply": "", "escalated": False, "ticket": None, "error": f"Unknown tenant '{tenant_id}'."}

    log_message(tenant_id, session_id, "user", user_message)

    # 1. Explicit escalation request
    if wants_human(user_message):
        ticket = create_ticket(tenant_id, user_message)
        reply = (f"No problem — I've created ticket {ticket['ticket_id']} and a human agent from "
                 f"{tenant['display_name']} will follow up with you shortly. Anything else I can note for them?")
        log_message(tenant_id, session_id, "assistant", reply, escalated=True)
        return {"reply": reply, "escalated": True, "ticket": ticket, "error": None}

    # 2. Order lookup (scoped to this tenant only)
    order_id = find_order_id(user_message)
    order_context = ""
    if order_id:
        order = get_order(tenant_id, order_id)
        if order:
            order_context = (
                f"Order {order_id}: status={order['status']}, items={order['items']}, "
                f"expected delivery={order['eta']}, tracking_id={order['tracking_id']}"
            )
        else:
            order_context = f"Order {order_id} was not found in {tenant['display_name']}'s system."

    # 3. TF-IDF FAQ retrieval (scoped to this tenant only)
    faqs = get_faqs(tenant_id)
    matches = retrieve_relevant_faqs(faqs, user_message)
    faq_context = "\n".join(f"- Q: {f['question']} A: {f['answer']}" for _, f in matches)
    top_topic = matches[0][1]["topic"] if matches else None

    # 4. Generate a local answer from the tenant context when the AI service is unavailable
    system_prompt = build_system_prompt(tenant["display_name"], order_context, faq_context)
    messages = conversation_history + [{"role": "user", "content": user_message}]

    if order_context:
        reply_text = (
            f"I found your order context: {order_context}. "
            f"If you need more help, I can also connect you with a human agent."
        )
    elif faq_context:
        best_faq = matches[0][1] if matches else None
        if best_faq:
            reply_text = best_faq["answer"]
        else:
            reply_text = (
                "I’m sorry, I couldn’t find a matching answer in the available support information. "
                "A human agent can help if you’d like."
            )
    elif client is not None:
        try:
            response = client.messages.create(
                model=MODEL,
                max_tokens=300,
                system=system_prompt,
                messages=messages
            )
            reply_text = "".join(block.text for block in response.content if getattr(block, "type", None) == "text")
        except Exception:
            reply_text = (
                "I’m sorry, I’m having trouble generating a response right now. "
                "A human agent can help if you’d like."
            )
    else:
        reply_text = (
            "I’m sorry, I couldn’t find a matching answer in the available support information. "
            "A human agent can help if you’d like."
        )

    # 5. Fallback escalation if the model itself couldn't help
    escalated = False
    ticket = None
    if not order_context and not faq_context and (
        "not sure" in reply_text.lower() or "human agent" in reply_text.lower()
    ):
        ticket = create_ticket(tenant_id, user_message)
        escalated = True
        reply_text += f" (Ticket {ticket['ticket_id']} created for follow-up.)"

    log_message(tenant_id, session_id, "assistant", reply_text, matched_topic=top_topic, escalated=escalated)

    return {"reply": reply_text, "escalated": escalated, "ticket": ticket, "error": None}
