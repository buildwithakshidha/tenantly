from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import OrgContext, get_current_user, get_org_context, require_roles
from app.core import roles
from app.db.session import get_db
from app.models.organization import Membership, Organization
from app.models.user import User
from app.schemas.org import MemberOut, OrgCreate, OrgOut, OrgUpdate
from app.services.orgs import create_org_with_owner

router = APIRouter(prefix="/orgs", tags=["organizations"])


def org_out(org: Organization, role: str) -> OrgOut:
    return OrgOut(id=org.id, name=org.name, slug=org.slug, role=role)


@router.get("", response_model=list[OrgOut])
def list_my_orgs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(Organization, Membership.role)
        .join(Membership, Membership.org_id == Organization.id)
        .where(Membership.user_id == user.id)
        .order_by(Organization.name)
    ).all()
    return [org_out(org, role) for org, role in rows]


@router.post("", response_model=OrgOut, status_code=status.HTTP_201_CREATED)
def create_org(
    body: OrgCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    org = create_org_with_owner(db, user, body.name)
    db.commit()
    return org_out(org, roles.OWNER)


@router.get("/{slug}", response_model=OrgOut)
def get_org(ctx: OrgContext = Depends(get_org_context)):
    return org_out(ctx.org, ctx.membership.role)


@router.patch("/{slug}", response_model=OrgOut)
def rename_org(
    body: OrgUpdate,
    ctx: OrgContext = Depends(require_roles(roles.OWNER, roles.ADMIN)),
    db: Session = Depends(get_db),
):
    ctx.org.name = body.name
    db.add(ctx.org)
    db.commit()
    return org_out(ctx.org, ctx.membership.role)


@router.get("/{slug}/members", response_model=list[MemberOut])
def list_members(ctx: OrgContext = Depends(get_org_context), db: Session = Depends(get_db)):
    rows = db.execute(
        select(User, Membership.role)
        .join(Membership, Membership.user_id == User.id)
        .where(Membership.org_id == ctx.org.id)
        .order_by(User.email)
    ).all()
    return [
        MemberOut(user_id=u.id, email=u.email, full_name=u.full_name, role=role)
        for u, role in rows
    ]
