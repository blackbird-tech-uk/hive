"""One-time release verification against Dev PostgreSQL and the authenticated HTTP API.

Only exact Dev Railway IDs and synthetic testing organizations are accepted. No
credentials are logged. The marker prevents rerunning on ordinary service wakes.
"""

import json
import os
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from sqlalchemy import select

from hive.modules.reservations.service import DEV_SCOPE

MARKER = "warehouse-pilot-v2-bulk-verified"


def main():
    if any(os.environ.get(k) != v for k, v in DEV_SCOPE.items()):
        print("Warehouse pilot seed/verification skipped outside isolated Dev HIVE.")
        return
    from hive.seed_demo_fleet import main as seed

    seed()
    from hive.bootstrap_alpha import Device, Organization, SessionLocal, User
    from hive.core.security import create_access_token
    from hive.modules.events.models import Event

    with SessionLocal() as db:
        if db.scalar(select(Event.id).where(Event.notes == MARKER).limit(1)):
            print("WAREHOUSE PILOT VERIFIED: existing release verification marker.")
            return
        user = db.scalar(select(User).where(User.username == "derek-dev"))
        token = create_access_token(str(user.id), expires_in_minutes=5)[0]
        orgs = {
            region: db.scalar(
                select(Organization).where(
                    Organization.slug == f"livebuzz-{region.lower()}-testing"
                )
            )
            for region in ("UK", "US")
        }
        devices = {
            region: {
                d.asset_id: str(d.id)
                for d in db.scalars(select(Device).where(Device.organization_id == orgs[region].id))
            }
            for region in orgs
        }
        real_before = {
            str(d.id): (d.status, d.condition, d.updated_at)
            for d in db.scalars(
                select(Device).where(~Device.serial_number.like("SYNTHETIC-TEST-%"))
            )
        }
        org_ids = {key: str(org.id) for key, org in orgs.items()}

    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "hive.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8099",
            "--no-access-log",
        ]
    )

    def request(method, path, body=None, expected=200, auth=True):
        headers = {"Content-Type": "application/json"}
        if auth:
            headers["Authorization"] = "Bearer " + token
        req = Request(
            "http://127.0.0.1:8099/api/v1" + path,
            data=None if body is None else json.dumps(body).encode(),
            headers=headers,
            method=method,
        )
        try:
            with urlopen(req, timeout=15) as response:
                code = response.status
                data = response.read()
        except HTTPError as exc:
            code = exc.code
            data = exc.read()
        if expected is not None and code != expected:
            raise RuntimeError(
                f"Pilot verification failed: {method} {path}: {code}, expected {expected}; "
                f"{data.decode()[:300]}"
            )
        return code, json.loads(data) if data else None

    try:
        for _ in range(60):
            try:
                request("GET", "/health")
                break
            except OSError:
                time.sleep(0.25)
        else:
            raise RuntimeError("Verification server did not start.")
        run = uuid.uuid4().hex[:8]
        uk = f"/organizations/{org_ids['UK']}"
        us = f"/organizations/{org_ids['US']}"

        def event(path, name, start, end):
            return request(
                "POST",
                path + "/events",
                dict(
                    name=f"SYNTHETIC QA {run} {name}",
                    venue="Synthetic warehouse",
                    start_date=str(start),
                    end_date=str(end),
                    status="planned",
                ),
                201,
            )[1]

        today = date.today()
        start = today + timedelta(days=30)
        end = start + timedelta(days=2)
        future = event(uk, "future", start, end)
        later = event(uk, "later", end + timedelta(days=1), end + timedelta(days=3))
        current = event(uk, "return inspection", today, today)
        us_event = event(us, "US future", start, end)
        path = uk + "/reservations"
        body = dict(
            device_id=devices["UK"]["TEST-UK-001"],
            event_id=future["id"],
            start_date=str(start),
            end_date=str(end),
        )
        _, record = request("POST", path, body, 201)
        assert record["assignment_id"] is None
        with SessionLocal() as db:
            assert db.get(Device, uuid.UUID(body["device_id"])).status.value == "available"
        request("POST", path, body, 409)
        request("POST", path, {**body, "device_id": devices["UK"]["TEST-UK-010"]}, 409)
        request("POST", path, {**body, "device_id": devices["US"]["TEST-US-001"]}, 404)
        request("POST", path, {**body, "event_id": us_event["id"]}, 404)
        request("GET", path, expected=401, auth=False)
        request("POST", us + "/reservations/" + record["id"] + "/cancel", expected=404)
        request("POST", path + "/" + record["id"] + "/dispatch", expected=409)
        _, adjacent = request(
            "POST",
            path,
            {
                **body,
                "event_id": later["id"],
                "start_date": later["start_date"],
                "end_date": later["end_date"],
            },
            201,
        )
        request("POST", path + "/" + adjacent["id"] + "/cancel")
        request("POST", path + "/" + record["id"] + "/cancel")
        bulk = {
            "event_id": future["id"],
            "start_date": str(start),
            "end_date": str(end),
            "device_ids": [devices["UK"]["TEST-UK-002"], devices["UK"]["TEST-UK-010"]],
        }
        request("POST", path + "/bulk", bulk, 409)
        bulk["device_ids"] = [devices["UK"]["TEST-UK-002"], devices["UK"]["TEST-UK-003"]]
        _, batch = request("POST", path + "/bulk", bulk, 201)
        assert len(batch) == 2 and all(row["assignment_id"] is None for row in batch)
        for row in batch:
            request("POST", path + "/" + row["id"] + "/cancel")
        # PostgreSQL device-row locks must make a simultaneous overlap atomic.
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: request("POST", path, body, expected=None), range(2)))
        assert sorted(code for code, _ in results) == [201, 409], results
        winner = next(row for code, row in results if code == 201)
        request("POST", path + "/" + winner["id"] + "/cancel")
        current_body = {
            **body,
            "event_id": current["id"],
            "start_date": str(today),
            "end_date": str(today),
        }
        _, record = request("POST", path, current_body, 201)
        url = path + "/" + record["id"]
        request("POST", url + "/pass", expected=409)
        _, dispatched = request("POST", url + "/dispatch")
        assert dispatched["assignment_id"]
        request("POST", url + "/dispatch", expected=409)
        request("POST", url + "/return")
        request(
            "PATCH", uk + "/devices/" + body["device_id"], {"status": "available"}, expected=409
        )

        request("POST", path, body, 409)
        request("POST", url + "/fail")
        request("POST", path, body, 409)
        request("POST", url + "/pass")
        _, record = request("POST", path, body, 201)
        request("POST", path + "/" + record["id"] + "/cancel")
        _, us_record = request(
            "POST",
            us + "/reservations",
            {**body, "device_id": devices["US"]["TEST-US-001"], "event_id": us_event["id"]},
            201,
        )
        request("POST", us + "/reservations/" + us_record["id"] + "/cancel")
        with SessionLocal() as db:
            real_after = {
                str(d.id): (d.status, d.condition, d.updated_at)
                for d in db.scalars(
                    select(Device).where(~Device.serial_number.like("SYNTHETIC-TEST-%"))
                )
            }
            assert real_before == real_after, "Non-synthetic devices changed."
            db.get(Event, uuid.UUID(current["id"])).notes = MARKER
            db.commit()
        print(
            "WAREHOUSE PILOT VERIFIED: future reservations; inclusive overlaps; "
            "concurrent overlap; "
            "damaged block; UK/US isolation; separate dispatch; return inspection fail/pass; "
            "availability restored; non-synthetic stock unchanged."
        )
    finally:
        process.terminate()
        process.wait(timeout=15)


if __name__ == "__main__":
    main()
