"""Store management CRUD routes."""

from __future__ import annotations

import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser, get_current_user, require_roles, require_same_store_or_admin
from app.database import get_db
from app.models import Employee, EmploymentType, Role, Store
from app.schemas import (
    EmployeeCreate,
    EmployeeResponse,
    EmployeeUpdate,
    PaginatedResponse,
    StoreCreate,
    StoreResponse,
    StoreUpdate,
    TokenRequest,
    TokenResponse,
)
from app.auth import authenticate_employee, create_access_token, create_refresh_token, hash_password
from app.config import get_settings

router = APIRouter(prefix="/api/stores", tags=["stores"])
auth_router = APIRouter(prefix="/api/auth", tags=["auth"])


# ---------------------------------------------------------------------------
# Auth endpoints
# ---------------------------------------------------------------------------

@auth_router.post("/login", response_model=TokenResponse)
async def login(body: TokenRequest, db: AsyncSession = Depends(get_db)):
    """Authenticate with email/password and receive JWT tokens."""
    employee = await authenticate_employee(body.email, body.password, db)
    settings = get_settings()
    access_token = create_access_token(
        employee_id=employee.id,
        role=employee.role,
        store_id=employee.store_id,
    )
    return TokenResponse(
        access_token=access_token,
        expires_in=settings.jwt_access_token_expire_minutes * 60,
        role=employee.role,
        store_id=employee.store_id,
        employee_id=employee.id,
    )


# ---------------------------------------------------------------------------
# Store CRUD
# ---------------------------------------------------------------------------

@router.get("", response_model=List[StoreResponse])
async def list_stores(
    district: Optional[str] = Query(None),
    region: Optional[str] = Query(None),
    is_active: bool = Query(True),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """List stores, optionally filtered by district/region."""
    stmt = select(Store).where(Store.is_active == is_active)
    if district:
        stmt = stmt.where(Store.district == district)
    if region:
        stmt = stmt.where(Store.region == region)
    if not user.is_admin and user.role != Role.DISTRICT_MANAGER:
        stmt = stmt.where(Store.id == user.store_id)
    stmt = stmt.order_by(Store.store_number)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/{store_id}", response_model=StoreResponse)
async def get_store(
    store_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """Get a single store by ID."""
    require_same_store_or_admin(user, store_id)
    result = await db.execute(select(Store).where(Store.id == store_id))
    store = result.scalar_one_or_none()
    if not store:
        raise HTTPException(status_code=404, detail="Store not found")
    return store


@router.post("", response_model=StoreResponse, status_code=status.HTTP_201_CREATED)
async def create_store(
    body: StoreCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles([Role.ADMIN, Role.DISTRICT_MANAGER])),
):
    """Create a new store."""
    existing = await db.execute(select(Store).where(Store.store_number == body.store_number))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Store number already exists")
    store = Store(**body.model_dump())
    db.add(store)
    await db.flush()
    await db.refresh(store)
    return store


@router.patch("/{store_id}", response_model=StoreResponse)
async def update_store(
    store_id: uuid.UUID,
    body: StoreUpdate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles([Role.ADMIN, Role.DISTRICT_MANAGER, Role.STORE_MANAGER])),
):
    """Update store attributes."""
    require_same_store_or_admin(user, store_id)
    result = await db.execute(select(Store).where(Store.id == store_id))
    store = result.scalar_one_or_none()
    if not store:
        raise HTTPException(status_code=404, detail="Store not found")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(store, field, value)
    await db.flush()
    await db.refresh(store)
    return store


# ---------------------------------------------------------------------------
# Employee CRUD
# ---------------------------------------------------------------------------

@router.get("/{store_id}/employees", response_model=List[EmployeeResponse])
async def list_employees(
    store_id: uuid.UUID,
    role: Optional[Role] = Query(None),
    department: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """List employees for a store."""
    require_same_store_or_admin(user, store_id)
    stmt = select(Employee).where(Employee.store_id == store_id, Employee.is_active == True)
    if role:
        stmt = stmt.where(Employee.role == role)
    if department:
        stmt = stmt.where(Employee.department == department)
    stmt = stmt.order_by(Employee.last_name, Employee.first_name)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/{store_id}/employees", response_model=EmployeeResponse, status_code=status.HTTP_201_CREATED)
async def create_employee(
    store_id: uuid.UUID,
    body: EmployeeCreate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles([Role.ADMIN, Role.DISTRICT_MANAGER, Role.STORE_MANAGER])),
):
    """Create a new employee."""
    require_same_store_or_admin(user, store_id)
    store = await db.execute(select(Store).where(Store.id == store_id))
    if not store.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Store not found")

    data = body.model_dump(exclude={"password"})
    data["store_id"] = store_id
    data["hashed_password"] = hash_password(body.password)

    if body.employment_type == EmploymentType.PART_TIME and body.max_weekly_hours > 28:
        data["max_weekly_hours"] = 28

    employee = Employee(**data)
    db.add(employee)
    await db.flush()
    await db.refresh(employee)
    return employee


@router.patch("/{store_id}/employees/{employee_id}", response_model=EmployeeResponse)
async def update_employee(
    store_id: uuid.UUID,
    employee_id: uuid.UUID,
    body: EmployeeUpdate,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles([Role.ADMIN, Role.DISTRICT_MANAGER, Role.STORE_MANAGER])),
):
    """Update employee attributes."""
    require_same_store_or_admin(user, store_id)
    result = await db.execute(
        select(Employee).where(Employee.id == employee_id, Employee.store_id == store_id)
    )
    emp = result.scalar_one_or_none()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(emp, field, value)
    await db.flush()
    await db.refresh(emp)
    return emp
