"""Reusable parameterized SQLAlchemy repositories for TRINETRA v3.0."""

from __future__ import annotations

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from shield_rca.v3.database.models.schema import (
    V3AuditEvent,
    V3DatasetRef,
    V3DefensiveIntervention,
    V3Endpoint,
    V3Incident,
    V3RecoveryOutcome,
)


class V3IncidentRepository:
    def __init__(self, session: Session):
        self.session = session

    def add(self, inc: V3Incident) -> V3Incident:
        self.session.add(inc)
        self.session.flush()
        return inc

    def list_paginated(self, *, page: int = 1, page_size: int = 25, status: str = "") -> list[V3Incident]:
        stmt = select(V3Incident).order_by(desc(V3Incident.created_at))
        if status:
            stmt = stmt.where(V3Incident.status == status)
        stmt = stmt.limit(max(1, min(page_size, 100))).offset((max(1, page) - 1) * max(1, min(page_size, 100)))
        return list(self.session.scalars(stmt).all())


class V3EndpointRepository:
    def __init__(self, session: Session):
        self.session = session

    def upsert(self, ep: V3Endpoint) -> V3Endpoint:
        merged = self.session.merge(ep)
        self.session.flush()
        return merged


class V3InterventionRepository:
    def __init__(self, session: Session):
        self.session = session

    def add_intervention(self, item: V3DefensiveIntervention) -> V3DefensiveIntervention:
        self.session.add(item)
        self.session.flush()
        return item

    def add_recovery(self, item: V3RecoveryOutcome) -> V3RecoveryOutcome:
        self.session.add(item)
        self.session.flush()
        return item


class V3DatasetRefRepository:
    def __init__(self, session: Session):
        self.session = session

    def upsert(self, ref: V3DatasetRef) -> V3DatasetRef:
        merged = self.session.merge(ref)
        self.session.flush()
        return merged


class V3AuditRepository:
    def __init__(self, session: Session):
        self.session = session

    def add(self, evt: V3AuditEvent) -> V3AuditEvent:
        self.session.add(evt)
        self.session.flush()
        return evt
