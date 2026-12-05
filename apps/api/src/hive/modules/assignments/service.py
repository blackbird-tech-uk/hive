from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from hive.modules.assignments.models import Assignment
from hive.modules.assignments.repository import AssignmentRepository
from hive.modules.assignments.schemas import AssignmentCreate
from hive.modules.devices.models import Device, DeviceStatus
from hive.modules.devices.repository import DeviceRepository
from hive.modules.events.repository import EventRepository
from hive.modules.users.models import User


class AssignmentService:
    def __init__(self, db: Session):
        self.db = db

        self.assignment_repository = AssignmentRepository(db)
        self.device_repository = DeviceRepository(db)
        self.event_repository = EventRepository(db)

    def list(self, actor: User) -> list[Assignment]:
        records = self.assignment_repository.list()
        return [
            record for record in records
            if self._can_read(record.device_id, actor)
        ]

    def _can_read(self, device_id, actor: User) -> bool:
        device = self.db.get(Device, device_id)
        return device is not None and self.device_repository.user_has_permission(
            organization_id=device.organization_id,
            user_id=actor.id,
            permission_code="devices.read",
        )

    def create(self, payload: AssignmentCreate, actor: User) -> Assignment:
        device = self.db.scalar(
            select(Device).where(Device.id == payload.device_id).with_for_update()
        )

        if device is None or not self.device_repository.user_has_permission(
            organization_id=device.organization_id,
            user_id=actor.id,
            permission_code="devices.update",
        ):
            raise ValueError("Device not found or access denied.")

        event = self.event_repository.get_by_id(payload.event_id)

        if event is None or event.organization_id != device.organization_id:
            raise ValueError("Event not found in device organization.")

        if device.status != DeviceStatus.AVAILABLE:
            raise ValueError("Device is not available.")

        assignment = Assignment(
            device_id=payload.device_id,
            event_id=payload.event_id,
            assigned_to_name=payload.assigned_to_name,
            assigned_location=payload.assigned_location,
            notes=payload.notes,
        )

        device.status = DeviceStatus.ASSIGNED

        self.db.add(assignment)
        self.db.commit()
        self.db.refresh(assignment)

        return assignment