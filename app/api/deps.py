from dataclasses import dataclass

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.tenant import set_tenant
from app.db.session import get_db
from app.models.organization import Membership, Organization
from app.models.user import User

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    if creds is None:
        raise unauthorized
    user_id = decode_access_token(creds.credentials)
    if user_id is None:
        raise unauthorized
    user = db.get(User, user_id)
    if user is None:
        raise unauthorized
    return user


@dataclass
class OrgContext:
    """The tenant for this request plus the caller's membership in it."""

    org: Organization
    membership: Membership


def get_org_context(
    slug: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrgContext:
    row = db.execute(
        select(Organization, Membership)
        .join(Membership, Membership.org_id == Organization.id)
        .where(Organization.slug == slug, Membership.user_id == user.id)
    ).first()
    if row is None:
        # 404 (not 403) so outsiders cannot learn which orgs exist
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Organization not found")
    set_tenant(db, row[0].id)  # from here on, RLS limits every query to this org
    return OrgContext(org=row[0], membership=row[1])


def require_roles(*allowed: str):
    def checker(ctx: OrgContext = Depends(get_org_context)) -> OrgContext:
        if ctx.membership.role not in allowed:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient permissions")
        return ctx

    return checker
