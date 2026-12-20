import uuid
from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from hive.db.session import get_db
from hive.modules.auth.dependencies import CurrentUser
from hive.modules.reservations.models import Reservation
from hive.modules.reservations.service import authorize, lock_device, reserve, transition

router = APIRouter(prefix="/organizations/{organization_id}/reservations", tags=["Warehouse pilot"])


class ReservationCreate(BaseModel):
    device_id: uuid.UUID
    event_id: uuid.UUID
    start_date: date
    end_date: date


class ReservationResponse(ReservationCreate):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    organization_id: uuid.UUID
    status: str
    assignment_id: uuid.UUID | None


@router.get("", response_model=list[ReservationResponse])
def list_reservations(
    organization_id: uuid.UUID, actor: CurrentUser, db: Session = Depends(get_db)
):
    authorize(db, actor, organization_id)
    return db.scalars(
        select(Reservation)
        .where(Reservation.organization_id == organization_id)
        .order_by(Reservation.start_date)
    ).all()


@router.post("", response_model=ReservationResponse, status_code=201)
def create_reservation(
    organization_id: uuid.UUID,
    payload: ReservationCreate,
    actor: CurrentUser,
    db: Session = Depends(get_db),
):
    org = authorize(db, actor, organization_id, write=True)
    return reserve(db, org, payload)


class BulkReservationCreate(BaseModel):
    device_ids: list[uuid.UUID] = Field(min_length=1, max_length=100)
    event_id: uuid.UUID
    start_date: date
    end_date: date


@router.post("/bulk", response_model=list[ReservationResponse], status_code=201)
def create_bulk_reservation(
    organization_id: uuid.UUID,
    payload: BulkReservationCreate,
    actor: CurrentUser,
    db: Session = Depends(get_db),
):
    from fastapi import HTTPException

    org = authorize(db, actor, organization_id, write=True)
    if len(set(payload.device_ids)) != len(payload.device_ids):
        raise HTTPException(422, "Select each scanner only once.")
    try:
        # Acquire every device before the event lock used by reserve.
        for device_id in sorted(payload.device_ids):
            lock_device(db, device_id, org)
        # Stable lock order prevents competing batches deadlocking.
        records = [
            reserve(
                db,
                org,
                ReservationCreate(
                    device_id=device_id,
                    event_id=payload.event_id,
                    start_date=payload.start_date,
                    end_date=payload.end_date,
                ),
                commit=False,
            )
            for device_id in sorted(payload.device_ids)
        ]
        db.commit()
        return records
    except Exception:
        db.rollback()
        raise


@router.post("/{reservation_id}/{action}", response_model=ReservationResponse)
def change_reservation(
    organization_id: uuid.UUID,
    reservation_id: uuid.UUID,
    action: str,
    actor: CurrentUser,
    db: Session = Depends(get_db),
):
    org = authorize(db, actor, organization_id, write=True)
    return transition(db, org, reservation_id, action)
