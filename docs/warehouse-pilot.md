# Dev warehouse pilot

Review UI: https://hive-dev-api-development.up.railway.app/warehouse

Use `LiveBuzz UK Testing` or `LiveBuzz US Testing`. Each has TEST-001–010
scanners; 010 is damaged. No hardware credentials are issued.

Create an event under Events, then reserve a scanner under Warehouse. The
inclusive collection/return window must cover the event. A reservation does
not create an assignment or change physical stock status. Dispatch is a
separate action allowed within that window. Receive return holds the scanner
until Inspection passed; Inspection failed holds it in repair. Cancel releases
an undispatched booking. Existing reservations must be cancelled before event
dates can change.

The API rejects cross-organization events/assets, overlapping windows,
unavailable/damaged stock, early dispatch, invalid transitions, and generic
status/identity edits of pilot stock. Device-row locks serialize reservations
and warehouse transitions. This is a synthetic development pilot only; no
production rollout or real-device workflow is enabled.

## Validation

- API: `pytest apps/api/tests -q` (10 tests).
- Web: `npm test -- --run` and `npm run build` in apps/web.
- Dev startup: guarded seed followed by authenticated HTTP lifecycle checks
  against PostgreSQL, including two simultaneous overlapping requests (one
  success, one conflict). No dependency overrides or test authentication bypass.
- Successful live verification writes a versioned marker on a synthetic QA
  event and logs `WAREHOUSE PILOT VERIFIED`. Later wakes skip that release check.
- QA creates only synthetic events/reservations, leaves completed/cancelled
  history, and checks that non-synthetic device state did not change.

The UI is bundled into the Dev API for review because the connected Vercel
account did not expose the existing HIVE project. To rebuild the checked-in
bundle, run in apps/web:

```sh
VITE_API_BASE_URL=https://hive-dev-api-development.up.railway.app/api/v1 npm run build -- --outDir ../api/pilot-web --emptyOutDir
```

Only `feature/scanner-provisioning` deploys this change to the isolated Railway
HIVE Development project. Production remains on `main`.
