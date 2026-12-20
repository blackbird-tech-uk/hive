"""Isolated synthetic warehouse pilot. Dates include both collection and return days."""

import os
from datetime import date, datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select

from hive.modules.assignments.models import Assignment, AssignmentStatus
from hive.modules.devices.models import Device, DeviceCondition, DeviceStatus
from hive.modules.devices.repository import DeviceRepository
from hive.modules.events.models import Event
from hive.modules.organizations.models import Organization
from hive.modules.reservations.models import Reservation

DEV_SCOPE = {
    "RAILWAY_PROJECT_ID": "eb72e72c-cd96-49e0-ac9f-94ff1e15b131",
    "RAILWAY_ENVIRONMENT_ID": "ea400bbe-b851-468c-b43a-a1c80dc455b9",
    "RAILWAY_SERVICE_ID": "27bcb3c1-834c-4fe7-b3e2-44580b7cbff5",
    "ENVIRONMENT": "development",
}
ACTIVE = ("reserved", "dispatched", "awaiting_inspection", "inspection_failed")


def guard():
    if any(os.environ.get(k) != v for k, v in DEV_SCOPE.items()):
        raise HTTPException(404, "Warehouse pilot is available only in Dev HIVE.")


def authorize(db, actor, organization_id, write=False):
    guard()
    org = db.get(Organization, organization_id)
    if not org or org.slug not in ("livebuzz-uk-testing", "livebuzz-us-testing"):
        raise HTTPException(403, "Synthetic testing organizations only.")
    if not DeviceRepository(db).user_has_permission(
        organization_id=organization_id,
        user_id=actor.id,
        permission_code="devices.update" if write else "devices.read",
    ):
        raise HTTPException(403, "Access denied.")
    return org


def synthetic(device, org):
    prefix = "TEST-UK-" if org.slug == "livebuzz-uk-testing" else "TEST-US-"
    return (
        device.organization_id == org.id
        and device.asset_id.startswith(prefix)
        and device.serial_number == f"SYNTHETIC-{device.asset_id}"
    )


def lock_device(db, device_id, org):
    device = db.scalar(select(Device).where(Device.id == device_id).with_for_update())
    if not device or not synthetic(device, org):
        raise HTTPException(404, "Synthetic scanner not found in this organization.")
    return device


def usable(db, device):
    if device.status != DeviceStatus.AVAILABLE or device.condition == DeviceCondition.POOR:
        raise HTTPException(409, "Scanner is unavailable or damaged.")
    if db.scalar(
        select(Reservation.id)
        .where(
            Reservation.device_id == device.id,
            Reservation.status.in_(("dispatched", "awaiting_inspection", "inspection_failed")),
        )
        .limit(1)
    ):
        raise HTTPException(409, "Scanner must complete return inspection.")


def reserve(db, org, payload, *, commit=True):
    device = lock_device(db, payload.device_id, org)
    event = db.scalar(select(Event).where(Event.id == payload.event_id).with_for_update())
    if not event or event.organization_id != org.id:
        raise HTTPException(404, "Event not found in this organization.")
    if payload.start_date < date.today() or payload.end_date < payload.start_date:
        raise HTTPException(422, "Use a current or future reservation window.")
    if payload.start_date > event.start_date or payload.end_date < event.end_date:
        raise HTTPException(422, "Reservation must cover the event dates.")
    usable(db, device)
    if db.scalar(
        select(Reservation.id)
        .where(
            Reservation.device_id == device.id,
            Reservation.status.in_(ACTIVE),
            Reservation.start_date <= payload.end_date,
            Reservation.end_date >= payload.start_date,
        )
        .limit(1)
    ):
        raise HTTPException(409, "Scanner already has an overlapping reservation.")
    record = Reservation(organization_id=org.id, **payload.model_dump())
    db.add(record)
    db.flush()
    if commit:
        db.commit()
        db.refresh(record)
    return record


def transition(db, org, reservation_id, action):
    # Every stock operation takes the same device lock, serializing competing requests.
    initial = db.get(Reservation, reservation_id)
    if not initial or initial.organization_id != org.id:
        raise HTTPException(404, "Reservation not found.")
    device = lock_device(db, initial.device_id, org)
    record = db.scalar(
        select(Reservation)
        .where(Reservation.id == reservation_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if action == "cancel" and record.status == "reserved":
        record.status = "cancelled"
    elif action == "dispatch" and record.status == "reserved":
        if not record.start_date <= date.today() <= record.end_date:
            raise HTTPException(409, "Dispatch is allowed only within the reservation window.")
        usable(db, device)
        assignment = Assignment(
            device_id=device.id,
            event_id=record.event_id,
            notes="Synthetic warehouse pilot dispatch",
        )
        db.add(assignment)
        db.flush()
        record.assignment_id = assignment.id
        record.status = "dispatched"
        device.status = DeviceStatus.ASSIGNED
    elif action == "return" and record.status == "dispatched":
        record.status = "awaiting_inspection"
        # Keep the physical stock unavailable until inspection passes.
        assignment = db.get(Assignment, record.assignment_id)
        assignment.returned_at = datetime.now(timezone.utc)
    elif action in ("pass", "fail") and record.status in (
        "awaiting_inspection",
        "inspection_failed",
    ):
        passed = action == "pass"
        record.status = "completed" if passed else "inspection_failed"
        device.status = DeviceStatus.AVAILABLE if passed else DeviceStatus.REPAIR
        device.condition = DeviceCondition.GOOD if passed else DeviceCondition.POOR
        assignment = db.get(Assignment, record.assignment_id)
        assignment.status = AssignmentStatus.RETURNED if passed else AssignmentStatus.REPAIR
    else:
        raise HTTPException(409, "Invalid warehouse transition.")
    db.commit()
    db.refresh(record)
    return record
