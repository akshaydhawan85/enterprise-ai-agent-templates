"""FastAPI application entry point for Quality Inspection AI Agent."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .auth import create_access_token, hash_password, verify_password
from .config import get_settings
from .database import close_db, get_db, init_db
from .models import User, UserRole
from .routes import audit, capa, inspections, spc, suppliers
from .schemas import TokenRequest, TokenResponse, UserCreate, UserOut
from .services.agent import chat as agent_chat
from .schemas import AgentChatRequest, AgentChatResponse

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield
    await close_db()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "AI-powered quality inspection platform for manufacturing. "
        "Automates defect detection, SPC analysis, CAPA management, "
        "and supplier quality scoring using AWS Bedrock Claude."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(inspections.router, prefix="/api")
app.include_router(spc.router, prefix="/api")
app.include_router(capa.router, prefix="/api")
app.include_router(suppliers.router, prefix="/api")
app.include_router(audit.router, prefix="/api")


# ---------- Health ----------

@app.get("/health")
async def health():
    return {"status": "healthy", "version": settings.app_version, "environment": settings.environment}


# ---------- Auth ----------

# Depends(get_db), not `async for db in get_db()`: returning from inside that loop
# abandoned the generator before its commit, so registrations were never saved.
@app.post("/api/auth/register", response_model=UserOut, status_code=201)
async def register(data: UserCreate, db: Annotated[AsyncSession, Depends(get_db)]):
    existing = await db.execute(select(User).where(User.username == data.username))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Username already exists")

    user = User(
        username=data.username,
        email=data.email,
        hashed_password=hash_password(data.password),
        full_name=data.full_name,
        role=data.role,
    )
    db.add(user)
    await db.flush()
    return user


@app.post("/api/auth/login", response_model=TokenResponse)
async def login(data: TokenRequest, db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.execute(select(User).where(User.username == data.username))
    user = result.scalar_one_or_none()
    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token({"sub": user.id, "role": user.role.value})
    return TokenResponse(access_token=token)


# ---------- Agent ----------

@app.post("/api/agent/chat", response_model=AgentChatResponse)
async def agent_chat_endpoint(data: AgentChatRequest):
    result = await agent_chat(
        message=data.message,
        conversation_id=data.conversation_id,
        context=data.context,
    )
    return AgentChatResponse(**result)


# ---------- Tools (direct access) ----------

@app.post("/api/tools/{tool_name}")
async def execute_tool_endpoint(tool_name: str, params: dict):
    from .tools.tool_registry import execute_tool
    try:
        result = execute_tool(tool_name, params)
        return {"success": True, "result": result}
    except ValueError as e:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        from fastapi import HTTPException
        raise HTTPException(status_code=500, detail=str(e))
