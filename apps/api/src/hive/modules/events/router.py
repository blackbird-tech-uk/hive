from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from hive.db.session import get_db
from hive.modules.auth.dependencies import CurrentUser
from hive.modules.devices.repository import DeviceRepository
from hive.modules.events.models import Event
from hive.modules.events.schemas import (
    EventCreate,
    EventResponse,
    EventUpdate,
)
from hive.modules.events.service import EventNotFoundError, EventService

router = APIRouter(
    prefix="/organizations/{organization_id}/events",
    tags=["Events"],
)


@router.post(
    "",
    response_model=EventResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_event(
    payload: EventCreate,
    organization_id: uuid.UUID,
    actor: CurrentUser,
    db: Session = Depends(get_db),
):
    service = EventService(db)
    if not DeviceRepository(db).user_has_permission(
        organization_id=organization_id, user_id=actor.id, permission_code="devices.update",
    ):
        raise HTTPException(status_code=403, detail="Access denied.")
    return service.create_event(payload, organization_id)


@router.get(
    "",
    response_model=list[EventResponse],
)
def list_events(
    organization_id: uuid.UUID,
    actor: CurrentUser,
    db: Session = Depends(get_db),
):
    if not DeviceRepository(db).user_has_permission(
        organization_id=organization_id, user_id=actor.id, permission_code="devices.read",
    ):
        raise HTTPException(status_code=403, detail="Access denied.")
    return db.scalars(select(Event).where(Event.organization_id == organization_id).order_by(Event.start_date)).all()


@router.get(
    "/{event_id}",
    response_model=EventResponse,
)
def get_event(
    event_id: uuid.UUID,
    organization_id: uuid.UUID,
    actor: CurrentUser,
    db: Session = Depends(get_db),
):
    service = EventService(db)

    if not DeviceRepository(db).user_has_permission(
        organization_id=organization_id, user_id=actor.id, permission_code="devices.read",
    ):
        raise HTTPException(status_code=403, detail="Access denied.")
    try:
        return service.get_event(event_id, organization_id)
    except EventNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found.",
        ) from exc


@router.patch(
    "/{event_id}",
    response_model=EventResponse,
)
def update_event(
    event_id: uuid.UUID,
    payload: EventUpdate,
    organization_id: uuid.UUID,
    actor: CurrentUser,
    db: Session = Depends(get_db),
):
    service = EventService(db)

    if not DeviceRepository(db).user_has_permission(
        organization_id=organization_id, user_id=actor.id, permission_code="devices.update",
    ):
        raise HTTPException(status_code=403, detail="Access denied.")
    try:
        return service.update_event(event_id, payload, organization_id)
    except EventNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc