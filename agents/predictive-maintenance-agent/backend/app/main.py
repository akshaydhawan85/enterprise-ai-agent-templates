"""FastAPI application entry point."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .auth import create_access_token, hash_password
from .config import get_settings
from .database import async_session_factory, init_db
from .models import User, UserRole
from .routes.assets import router as assets_router
from .routes.audit import router as audit_router
from .routes.predictions import router as predictions_router
from .routes.telemetry import router as telemetry_router
from .routes.work_orders import parts_router, router as work_orders_router

settings = get_settings()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle."""
    logging.basicConfig(level=settings.log_level)
    logger.info("Starting %s in %s mode", settings.app_name, settings.environment)

    await init_db()

    # Seed a default admin user for development
    if settings.environment == "development":
        async with async_session_factory() as session:
            from sqlalchemy import select

            existing = await session.execute(select(User).where(User.email == "admin@plant.local"))
            if not existing.scalars().first():
                admin = User(
                    email="admin@plant.local",
                    hashed_password=hash_password("admin123"),
                    full_name="Plant Admin",
                    role=UserRole.ADMIN,
                )
                session.add(admin)

                engineer = User(
                    email="engineer@plant.local",
                    hashed_password=hash_password("engineer123"),
                    full_name="Maintenance Engineer",
                    role=UserRole.MAINTENANCE_ENGINEER,
                )
                session.add(engineer)

                technician = User(
                    email="tech@plant.local",
                    hashed_password=hash_password("tech123"),
                    full_name="Field Technician",
                    role=UserRole.TECHNICIAN,
                )
                session.add(technician)

                await session.commit()
                logger.info("Seeded default users")

    yield
    logger.info("Shutting down %s", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description=(
        "Predictive Maintenance AI Agent API — predict equipment failures, "
        "schedule maintenance, manage work orders, and optimise spare parts."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Routes ---
app.include_router(assets_router, prefix="/api")
app.include_router(telemetry_router, prefix="/api")
app.include_router(predictions_router, prefix="/api")
app.include_router(work_orders_router, prefix="/api")
app.include_router(parts_router, prefix="/api")
app.include_router(audit_router, prefix="/api")


@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": settings.app_name}


@app.post("/api/auth/login")
async def login(body: dict):
    """Simple login endpoint."""
    from sqlalchemy import select

    email = body.get("email", "")
    password = body.get("password", "")

    async with async_session_factory() as session:
        stmt = select(User).where(User.email == email)
        result = await session.execute(stmt)
        user = result.scalars().first()

        if not user or not user.is_active:
            from fastapi import HTTPException

            raise HTTPException(status_code=401, detail="Invalid credentials")

        from .auth import verify_password

        if not verify_password(password, user.hashed_password):
            from fastapi import HTTPException

            raise HTTPException(status_code=401, detail="Invalid credentials")

        token = create_access_token(user.id, user.email, user.role)
        return {"access_token": token, "token_type": "bearer", "role": user.role.value, "user_id": user.id}
