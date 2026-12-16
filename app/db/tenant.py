"""Tenant context for Row-Level Security.

Every request that touches tenant data calls set_tenant(). It stores the org id on the
session and sets the Postgres setting `app.current_org` *for the current transaction*
(set_config(..., true)). The after_begin hook repeats this at the start of every later
transaction on the same session (e.g. after db.commit()), so the context is never lost
mid-request. With no context set, RLS policies match no rows (fail closed).
"""
import uuid

from sqlalchemy import event, text
from sqlalchemy.orm import Session

_SET = text("SELECT set_config('app.current_org', :org, true)")


def set_tenant(db: Session, org_id: uuid.UUID) -> None:
    db.info["org_id"] = str(org_id)
    if db.get_bind().dialect.name == "postgresql":
        db.execute(_SET, {"org": str(org_id)})


@event.listens_for(Session, "after_begin")
def _apply_tenant(session, transaction, connection) -> None:
    org_id = session.info.get("org_id")
    if org_id and connection.dialect.name == "postgresql":
        connection.execute(_SET, {"org": org_id})
