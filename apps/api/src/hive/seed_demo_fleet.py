"""Seed synthetic devices in the isolated Railway development service only."""
import os
from datetime import datetime, timezone

from sqlalchemy import select


def main() -> None:
    expected = {
        "RAILWAY_PROJECT_ID": "eb72e72c-cd96-49e0-ac9f-94ff1e15b131",
        "RAILWAY_ENVIRONMENT_ID": "ea400bbe-b851-468c-b43a-a1c80dc455b9",
        "RAILWAY_SERVICE_ID": "27bcb3c1-834c-4fe7-b3e2-44580b7cbff5",
        "ENVIRONMENT": "development",
    }
    if any(os.environ.get(key) != value for key, value in expected.items()):
        raise RuntimeError("Refusing to seed outside HIVE development.")
    from hive.bootstrap_alpha import (
        Device,
        MembershipStatus,
        Organization,
        OrganizationMembership,
        OrganizationStatus,
        SessionLocal,
        User,
        UserRole,
        assign_owner_role,
        seed_permissions,
        seed_roles,
    )
    from hive.modules.devices.models import DeviceCondition, DeviceStatus

    with SessionLocal() as db, db.begin():
        user = db.scalar(select(User).where(User.username == "derek-dev"))
        if not user or not user.is_active or user.role != UserRole.SYSTEM_ADMINISTRATOR:
            raise RuntimeError("Development administrator not found.")
        permissions = seed_permissions(db)
        for region in ("UK", "US"):
            slug = f"livebuzz-{region.lower()}-testing"
            name = f"LiveBuzz {region} Testing"
            org = db.scalar(select(Organization).where(Organization.slug == slug))
            if org is None:
                org = Organization(name=name, slug=slug, status=OrganizationStatus.ACTIVE)
                db.add(org)
                db.flush()
            elif org.name != name or org.status != OrganizationStatus.ACTIVE:
                raise RuntimeError("Unexpected test organization.")
            membership = db.scalar(select(OrganizationMembership).where(
                OrganizationMembership.organization_id == org.id,
                OrganizationMembership.user_id == user.id,
            ))
            if membership is None:
                db.add(OrganizationMembership(
                    organization_id=org.id, user_id=user.id,
                    status=MembershipStatus.ACTIVE, joined_at=datetime.now(timezone.utc),
                ))
                db.flush()
            elif membership.status != MembershipStatus.ACTIVE:
                raise RuntimeError("Inactive test membership.")
            roles = seed_roles(db, org, permissions)
            assign_owner_role(db, organization=org, user=user, owner_role=roles["owner"])
            for i in range(1, 11):
                asset = f"TEST-{region}-{i:03}"
                existing = db.scalar(select(Device).where(
                    Device.organization_id == org.id, Device.asset_id == asset,
                ))
                if existing:
                    if existing.serial_number != f"SYNTHETIC-{asset}":
                        raise RuntimeError("Unexpected asset collision.")
                    continue
                db.add(Device(
                    organization_id=org.id, asset_id=asset, hive_id=asset,
                    serial_number=f"SYNTHETIC-{asset}", manufacturer="Unitech",
                    model="EA660 (simulated)", android_version="13",
                    battery_level=100-i*8,
                    status=DeviceStatus.REPAIR if i == 10 else DeviceStatus.AVAILABLE,
                    condition=DeviceCondition.POOR if i == 10 else DeviceCondition.GOOD,
                    notes="SYNTHETIC TEST DEVICE - no physical scanner or credentials.",
                ))
    print("Development seed complete: 10 UK and 10 US synthetic assets.")


if __name__ == "__main__":
    main()
