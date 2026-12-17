"""Research project management endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_researcher
from ..database import get_db
from ..models import ResearchProject, User
from ..schemas import ProjectCreate, ProjectListResponse, ProjectResponse, ProjectUpdate
from ..services.audit_service import AuditService

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    body: ProjectCreate,
    user: User = Depends(require_researcher),
    db: AsyncSession = Depends(get_db),
):
    """Create a new research project."""
    project = ResearchProject(
        name=body.name,
        description=body.description,
        industry=body.industry,
        market=body.market,
        target_company=body.target_company,
        owner_id=user.id,
    )
    db.add(project)
    await db.flush()
    await db.refresh(project)

    audit = AuditService(db)
    await audit.log("create_project", "project", project.id, user.id)

    return project


@router.get("", response_model=ProjectListResponse)
async def list_projects(
    skip: int = 0,
    limit: int = 50,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List research projects owned by the current user."""
    query = (
        select(ResearchProject)
        .where(ResearchProject.owner_id == user.id)
        .order_by(ResearchProject.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    result = await db.execute(query)
    projects = list(result.scalars().all())

    count_result = await db.execute(
        select(func.count(ResearchProject.id)).where(ResearchProject.owner_id == user.id)
    )
    total = count_result.scalar() or 0

    return ProjectListResponse(items=projects, total=total)


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a single research project by ID."""
    result = await db.execute(
        select(ResearchProject)
        .where(ResearchProject.id == project_id)
        .where(ResearchProject.owner_id == user.id)
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


@router.patch("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: str,
    body: ProjectUpdate,
    user: User = Depends(require_researcher),
    db: AsyncSession = Depends(get_db),
):
    """Update a research project."""
    result = await db.execute(
        select(ResearchProject)
        .where(ResearchProject.id == project_id)
        .where(ResearchProject.owner_id == user.id)
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    update_data = body.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(project, field, value)

    await db.flush()
    await db.refresh(project)

    audit = AuditService(db)
    await audit.log("update_project", "project", project.id, user.id)

    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: str,
    user: User = Depends(require_researcher),
    db: AsyncSession = Depends(get_db),
):
    """Delete a research project."""
    result = await db.execute(
        select(ResearchProject)
        .where(ResearchProject.id == project_id)
        .where(ResearchProject.owner_id == user.id)
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    await db.delete(project)

    audit = AuditService(db)
    await audit.log("delete_project", "project", project_id, user.id)
