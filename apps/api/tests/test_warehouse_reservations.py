"""HTTP workflow tests use a disposable database and real authentication/RBAC."""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from hive.bootstrap_alpha import Organization, OrganizationStatus, User, UserRole
from hive.core.security import create_access_token
from hive.db.base import Base
from hive.db.session import get_db
from hive.main import create_application
from hive.modules.devices.models import Device, DeviceCondition, DeviceStatus
from hive.modules.events.models import Event
from hive.modules.organizations.models import MembershipStatus, OrganizationMembership
from hive.modules.rbac.seed import assign_owner_role, seed_permissions, seed_roles
from hive.modules.reservations.service import DEV_SCOPE


@compiles(JSONB, "sqlite")
def jsonb_sqlite(*args, **kwargs):
    return "JSON"


@pytest.fixture
def pilot(monkeypatch):
    for key, value in DEV_SCOPE.items():
        monkeypatch.setenv(key, value)
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory() as db:
        user = User(
            username="test-admin",
            display_name="Test",
            job_title="Test",
            role=UserRole.SYSTEM_ADMINISTRATOR,
            password_hash="unused",
            is_active=True,
        )
        stranger = User(
            username="no-access",
            display_name="Test",
            job_title="Test",
            role=UserRole.READ_ONLY,
            password_hash="unused",
            is_active=True,
        )
        db.add_all([user, stranger])
        db.flush()
        permissions = seed_permissions(db)
        data = {}
        for region in ("UK", "US"):
            org = Organization(
                name=f"LiveBuzz {region} Testing",
                slug=f"livebuzz-{region.lower()}-testing",
                status=OrganizationStatus.ACTIVE,
            )
            db.add(org)
            db.flush()
            db.add(
                OrganizationMembership(
                    organization_id=org.id, user_id=user.id, status=MembershipStatus.ACTIVE
                )
            )
            db.flush()
            roles = seed_roles(db, org, permissions)
            assign_owner_role(db, organization=org, user=user, owner_role=roles["owner"])
            devices = []
            for n in range(1, 4):
                asset = f"TEST-{region}-{n:03}"
                device = Device(
                    organization_id=org.id,
                    asset_id=asset,
                    hive_id=asset,
                    serial_number=f"SYNTHETIC-{asset}",
                    status=DeviceStatus.REPAIR if n == 3 else DeviceStatus.AVAILABLE,
                    condition=DeviceCondition.POOR if n == 3 else DeviceCondition.GOOD,
                )
                db.add(device)
                devices.append(device)
            event = Event(
                organization_id=org.id,
                name="Pilot",
                venue="Test",
                start_date=date.today(),
                end_date=date.today(),
            )
            future = Event(
                organization_id=org.id,
                name="Future",
                venue="Test",
                start_date=date.today() + timedelta(days=10),
                end_date=date.today() + timedelta(days=12),
            )
            db.add_all([event, future])
            db.flush()
            data[region] = (org, devices, event, future)
        db.commit()
        token = create_access_token(str(user.id))[0]
        stranger_token = create_access_token(str(stranger.id))[0]

    def sessions():
        with factory() as db:
            yield db

    app = create_application()
    app.dependency_overrides[get_db] = sessions
    with TestClient(app) as client:
        client.headers["Authorization"] = f"Bearer {token}"
        yield client, data, factory, stranger_token
    engine.dispose()


def test_future_reservations_and_tenant_isolation(pilot):
    client, data, factory, stranger_token = pilot
    org, devices, event, future = data["UK"]
    us, us_devices, us_event, _ = data["US"]
    path = f"/api/v1/organizations/{org.id}/reservations"
    body = dict(
        device_id=str(devices[0].id),
        event_id=str(future.id),
        start_date=str(future.start_date),
        end_date=str(future.end_date),
    )
    response = client.post(path, json=body)
    assert response.status_code == 201, response.text
    record = response.json()
    assert record["assignment_id"] is None
    with factory() as db:
        assert db.get(Device, devices[0].id).status == DeviceStatus.AVAILABLE
    assert client.post(path, json=body).status_code == 409
    assert client.post(path, json={**body, "device_id": str(devices[2].id)}).status_code == 409
    assert client.post(path, json={**body, "device_id": str(us_devices[0].id)}).status_code == 404
    assert client.post(path, json={**body, "event_id": str(us_event.id)}).status_code == 404
    assert client.post(path + f"/{record['id']}/dispatch").status_code == 409
    assert client.get(f"/api/v1/organizations/{us.id}/reservations").json() == []
    assert (
        client.get(path, headers={"Authorization": f"Bearer {stranger_token}"}).status_code == 403
    )
    assert (
        client.post(
            path,
            json={**body, "start_date": str(future.end_date), "end_date": str(future.start_date)},
        ).status_code
        == 422
    )
    assert client.post(path + f"/{record['id']}/cancel").status_code == 200
    assert client.post(path, json=body).status_code == 201


def test_return_inspection_lifecycle(pilot):
    client, data, factory, _ = pilot
    org, devices, event, future = data["UK"]
    path = f"/api/v1/organizations/{org.id}/reservations"
    body = dict(
        device_id=str(devices[0].id),
        event_id=str(event.id),
        start_date=str(event.start_date),
        end_date=str(event.end_date),
    )
    record = client.post(path, json=body).json()
    url = path + "/" + record["id"]
    assert client.post(url + "/pass").status_code == 409
    assert client.post(url + "/dispatch").json()["assignment_id"]
    assert client.post(url + "/dispatch").status_code == 409
    assert client.post(url + "/cancel").status_code == 409
    assert client.post(url + "/return").json()["status"] == "awaiting_inspection"
    assert (
        client.patch(
            f"/api/v1/organizations/{org.id}/devices/{devices[0].id}", json={"status": "available"}
        ).status_code
        == 409
    )

    future_body = {
        **body,
        "event_id": str(future.id),
        "start_date": str(future.start_date),
        "end_date": str(future.end_date),
    }
    assert client.post(path, json=future_body).status_code == 409
    assert client.post(url + "/fail").json()["status"] == "inspection_failed"
    assert client.post(path, json=future_body).status_code == 409
    assert client.post(url + "/pass").json()["status"] == "completed"
    with factory() as db:
        assert db.get(Device, devices[0].id).status == DeviceStatus.AVAILABLE
    assert client.post(path, json=future_body).status_code == 201


def test_scope_guard(pilot, monkeypatch):
    client, data, _, _ = pilot
    org, *_ = data["UK"]
    monkeypatch.setenv("ENVIRONMENT", "production")
    assert client.get(f"/api/v1/organizations/{org.id}/reservations").status_code == 404


def test_dummy_seed_is_idempotent_and_guarded(pilot, monkeypatch):
    from sqlalchemy import func, select

    from hive import bootstrap_alpha
    from hive.seed_demo_fleet import main as seed

    _, _, factory, _ = pilot
    with factory() as db:
        user = db.scalar(select(User).where(User.username == "test-admin"))
        user.username = "derek-dev"
        db.commit()
    monkeypatch.setattr(bootstrap_alpha, "SessionLocal", factory)
    seed()
    seed()
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(Device)) == 20
    monkeypatch.setenv("RAILWAY_PROJECT_ID", "production")
    with pytest.raises(RuntimeError, match="Refusing"):
        seed()


def test_bulk_is_atomic(pilot):
    client, data, factory, _ = pilot
    org, devices, event, future = data["UK"]
    path = f"/api/v1/organizations/{org.id}/reservations"
    body = dict(
        event_id=str(future.id), start_date=str(future.start_date), end_date=str(future.end_date)
    )
    assert (
        client.post(
            path + "/bulk", json={**body, "device_ids": [str(devices[0].id), str(devices[2].id)]}
        ).status_code
        == 409
    )
    assert client.get(path).json() == []
    assert (
        client.post(
            path + "/bulk", json={**body, "device_ids": [str(devices[0].id)] * 2}
        ).status_code
        == 422
    )
    response = client.post(
        path + "/bulk", json={**body, "device_ids": [str(d.id) for d in devices[:2]]}
    )
    assert response.status_code == 201, response.text
    assert len(response.json()) == 2
    assert all(r["assignment_id"] is None for r in response.json())
    assert (
        client.post(path + "/bulk", json={**body, "device_ids": [str(devices[0].id)]}).status_code
        == 409
    )
