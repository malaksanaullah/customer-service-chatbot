from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import anthropic

from chatbot import get_bot_response
from data import get_tenant, list_tenants, get_order, get_tickets, resolve_ticket, get_analytics
from database import init_db

app = FastAPI(title="Multi-Tenant Customer Service Chatbot API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    init_db()


class Message(BaseModel):
    role: str  # "user" or "assistant"
    content: str


class ChatRequest(BaseModel):
    tenant_id: str
    message: str
    history: List[Message] = []
    api_key: str
    session_id: str = "default"


class ChatResponse(BaseModel):
    reply: str
    escalated: bool
    ticket_id: Optional[str] = None


@app.get("/")
def root():
    return {"status": "ok", "service": "multi-tenant-customer-service-chatbot"}


@app.get("/tenants")
def get_tenants():
    """List all businesses this bot instance currently serves, with branding."""
    tenants = list_tenants()
    if not tenants:
        raise HTTPException(
            status_code=500,
            detail="No tenants found. Run 'python seed.py' once to populate the database."
        )
    return tenants


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    if not req.api_key:
        raise HTTPException(status_code=400, detail="Missing Anthropic API key.")

    tenant = get_tenant(req.tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail=f"Unknown tenant '{req.tenant_id}'.")

    history = [{"role": m.role, "content": m.content} for m in req.history]

    try:
        client = anthropic.Anthropic(api_key=req.api_key)
    except Exception:
        client = None

    try:
        result = get_bot_response(client, req.tenant_id, req.message, history, req.session_id)
    except Exception:
        fallback_reply = (
            "I’m currently unable to reach the AI service, so I can’t answer right now. "
            "Please try again in a moment or ask for a human agent."
        )
        return ChatResponse(reply=fallback_reply, escalated=True, ticket_id=None)

    if result.get("error"):
        raise HTTPException(status_code=404, detail=result["error"])

    return ChatResponse(
        reply=result["reply"],
        escalated=result["escalated"],
        ticket_id=result["ticket"]["ticket_id"] if result["ticket"] else None
    )


@app.get("/orders/{tenant_id}/{order_id}")
def get_order_endpoint(tenant_id: str, order_id: str):
    tenant = get_tenant(tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail=f"Unknown tenant '{tenant_id}'.")
    order = get_order(tenant_id, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@app.get("/tickets/{tenant_id}")
def get_tickets_endpoint(tenant_id: str):
    tenant = get_tenant(tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail=f"Unknown tenant '{tenant_id}'.")
    return get_tickets(tenant_id)


@app.post("/tickets/{tenant_id}/{ticket_id}/resolve")
def resolve_ticket_endpoint(tenant_id: str, ticket_id: str):
    tenant = get_tenant(tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail=f"Unknown tenant '{tenant_id}'.")
    ok = resolve_ticket(tenant_id, ticket_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return {"status": "resolved", "ticket_id": ticket_id}


@app.get("/analytics/{tenant_id}")
def get_analytics_endpoint(tenant_id: str):
    tenant = get_tenant(tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail=f"Unknown tenant '{tenant_id}'.")
    return get_analytics(tenant_id)
