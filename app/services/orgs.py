import re
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import roles
from app.models.organization import Membership, Organization
from app.models.user import User


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug[:40] or "workspace"


def unique_slug(db: Session, name: str) -> str:
    base = slugify(name)
    slug = base
    while db.scalar(select(Organization.id).where(Organization.slug == slug)):
        slug = f"{base}-{secrets.token_hex(3)}"
    return slug


def create_org_with_owner(db: Session, user: User, name: str) -> Organization:
    """Adds the org and the owner membership to the session. Caller commits."""
    org = Organization(name=name, slug=unique_slug(db, name))
    db.add(org)
    db.flush()  # assigns org.id
    db.add(Membership(user_id=user.id, org_id=org.id, role=roles.OWNER))
    return org
