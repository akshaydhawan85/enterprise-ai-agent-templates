"""Customer profile management routes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import PermissionChecker, get_current_user, require_any_role
from app.database import get_db
from app.models import (
    AuditAction,
    Customer,
    Interaction,
    Prediction,
    PredictionType,
    Segment,
    SegmentMembership,
    Transaction,
    User,
)
from app.schemas import (
    CustomerCreate,
    CustomerProfileResponse,
    CustomerResponse,
    CustomerUpdate,
    PaginatedResponse,
    TransactionCreate,
    TransactionResponse,
)
from app.services.audit_service import AuditService

router = APIRouter(prefix="/customers", tags=["customers"])


@router.get("", response_model=PaginatedResponse)
async def list_customers(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str = Query(None),
    is_active: bool = Query(None),
    city: str = Query(None),
    state: str = Query(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any_role),
):
    """List customers with filtering and pagination."""
    stmt = select(Customer)

    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(
            (Customer.email.ilike(pattern))
            | (Customer.first_name.ilike(pattern))
            | (Customer.last_name.ilike(pattern))
        )
    if is_active is not None:
        stmt = stmt.where(Customer.is_active == is_active)
    if city:
        stmt = stmt.where(Customer.city == city)
    if state:
        stmt = stmt.where(Customer.state == state)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    count_result = await db.execute(count_stmt)
    total = count_result.scalar() or 0

    offset = (page - 1) * page_size
    stmt = stmt.order_by(Customer.created_at.desc()).offset(offset).limit(page_size)

    result = await db.execute(stmt)
    customers = result.scalars().all()

    return PaginatedResponse(
        items=[CustomerResponse.model_validate(c) for c in customers],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, (total + page_size - 1) // page_size),
    )


@router.get("/{customer_id}", response_model=CustomerResponse)
async def get_customer(
    customer_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any_role),
):
    """Get a single customer by ID."""
    result = await db.execute(select(Customer).where(Customer.id == customer_id))
    customer = result.scalar_one_or_none()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    return CustomerResponse.model_validate(customer)


@router.post("", response_model=CustomerResponse, status_code=201)
async def create_customer(
    body: CustomerCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(PermissionChecker("customers", "write")),
):
    """Create a new customer."""
    customer = Customer(
        email=body.email,
        first_name=body.first_name,
        last_name=body.last_name,
        phone=body.phone,
        gender=body.gender,
        date_of_birth=body.date_of_birth,
        city=body.city,
        state=body.state,
        country=body.country,
        postal_code=body.postal_code,
        acquisition_channel=body.acquisition_channel,
        acquisition_date=body.acquisition_date or datetime.now(timezone.utc),
        external_id=body.external_id,
        metadata_=body.metadata_ or {},
    )
    db.add(customer)
    await db.flush()

    audit = AuditService(db)
    await audit.log(
        action=AuditAction.create,
        resource_type="customer",
        resource_id=str(customer.id),
        user_id=str(user.id),
    )
    return CustomerResponse.model_validate(customer)


@router.patch("/{customer_id}", response_model=CustomerResponse)
async def update_customer(
    customer_id: uuid.UUID,
    body: CustomerUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(PermissionChecker("customers", "write")),
):
    """Update customer fields."""
    result = await db.execute(select(Customer).where(Customer.id == customer_id))
    customer = result.scalar_one_or_none()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    update_data = body.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(customer, key, value)

    await db.flush()

    audit = AuditService(db)
    await audit.log(
        action=AuditAction.update,
        resource_type="customer",
        resource_id=str(customer.id),
        user_id=str(user.id),
        details={"updated_fields": list(update_data.keys())},
    )
    return CustomerResponse.model_validate(customer)


@router.delete("/{customer_id}", status_code=204)
async def delete_customer(
    customer_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(PermissionChecker("customers", "delete")),
):
    """Soft-delete a customer."""
    result = await db.execute(select(Customer).where(Customer.id == customer_id))
    customer = result.scalar_one_or_none()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    customer.is_active = False
    await db.flush()

    audit = AuditService(db)
    await audit.log(
        action=AuditAction.delete,
        resource_type="customer",
        resource_id=str(customer.id),
        user_id=str(user.id),
    )


@router.get("/{customer_id}/profile")
async def get_customer_profile(
    customer_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any_role),
):
    """Get comprehensive 360 customer profile."""
    from app.tools.profile_customer import handle_profile_customer

    profile = await handle_profile_customer(db=db, customer_id=str(customer_id))
    if "error" in profile:
        raise HTTPException(status_code=404, detail=profile["error"])
    return profile


@router.get("/{customer_id}/transactions", response_model=PaginatedResponse)
async def list_customer_transactions(
    customer_id: uuid.UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any_role),
):
    """List transactions for a customer."""
    stmt = (
        select(Transaction)
        .where(Transaction.customer_id == customer_id)
        .order_by(Transaction.transaction_date.desc())
    )

    count_stmt = select(func.count()).select_from(stmt.subquery())
    count_result = await db.execute(count_stmt)
    total = count_result.scalar() or 0

    offset = (page - 1) * page_size
    result = await db.execute(stmt.offset(offset).limit(page_size))
    txns = result.scalars().all()

    return PaginatedResponse(
        items=[TransactionResponse.model_validate(t) for t in txns],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, (total + page_size - 1) // page_size),
    )


@router.post("/{customer_id}/transactions", response_model=TransactionResponse, status_code=201)
async def create_transaction(
    customer_id: uuid.UUID,
    body: TransactionCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(PermissionChecker("customers", "write")),
):
    """Record a new transaction for a customer."""
    result = await db.execute(select(Customer).where(Customer.id == customer_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Customer not found")

    transaction = Transaction(
        customer_id=customer_id,
        transaction_date=body.transaction_date,
        amount=body.amount,
        currency=body.currency,
        items_count=body.items_count,
        category=body.category,
        subcategory=body.subcategory,
        channel=body.channel,
        store_id=body.store_id,
        discount_amount=body.discount_amount,
        is_return=body.is_return,
    )
    db.add(transaction)
    await db.flush()
    return TransactionResponse.model_validate(transaction)
