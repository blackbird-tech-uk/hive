import uuid
from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from hive.db.session import get_db
from hive.modules.auth.dependencies import CurrentUser
from hive.modules.reservations.models import Reservation
from hive.modules.reservations.service import authorize, reserve, transition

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
