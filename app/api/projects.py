import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, get_org_context, require_roles
from app.core import roles
from app.db.session import get_db
from app.models.project import Project
from app.schemas.project import ProjectCreate, ProjectOut

router = APIRouter(prefix="/orgs/{slug}/projects", tags=["projects"])

# Defense in depth: every query filters by org_id in Python AND Postgres RLS enforces it
# again in the database, so a missing filter here can never leak another tenant's rows.


def _get_project(db: Session, ctx: OrgContext, project_id: uuid.UUID) -> Project:
    project = db.scalar(
        select(Project).where(Project.id == project_id, Project.org_id == ctx.org.id)
    )
    if project is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found")
    return project


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    body: ProjectCreate, ctx: OrgContext = Depends(get_org_context), db: Session = Depends(get_db)
):
    project = Project(org_id=ctx.org.id, name=body.name, created_by=ctx.membership.user_id)
    db.add(project)
    db.flush()
    out = ProjectOut.model_validate(project)
    db.commit()
    return out


@router.get("", response_model=list[ProjectOut])
def list_projects(ctx: OrgContext = Depends(get_org_context), db: Session = Depends(get_db)):
    return db.scalars(
        select(Project).where(Project.org_id == ctx.org.id).order_by(Project.created_at)
    ).all()


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(
    project_id: uuid.UUID, ctx: OrgContext = Depends(get_org_context), db: Session = Depends(get_db)
):
    return _get_project(db, ctx, project_id)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: uuid.UUID,
    ctx: OrgContext = Depends(require_roles(roles.OWNER, roles.ADMIN)),
    db: Session = Depends(get_db),
):
    db.delete(_get_project(db, ctx, project_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
