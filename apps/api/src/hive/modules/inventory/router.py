from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from hive.db.session import get_db
from hive.modules.auth.dependencies import CurrentUser
from hive.modules.device_agent.dependencies import CurrentDevice
from hive.modules.devices.service import (
    DeviceNotFoundError,
    DevicePermissionDeniedError,
    DeviceService,
)
from hive.modules.inventory.schemas import (
    InstalledApplicationInventoryResponse,
    InstalledApplicationInventoryUpload,
    InstalledApplicationResponse,
)
from hive.modules.inventory.service import InstalledApplicationService

router = APIRouter(
    tags=["Installed Applications"],
)

DatabaseSession = Annotated[
    Session,
    Depends(get_db),
]


@router.post(
    "/device-agent/apps",
    response_model=InstalledApplicationInventoryResponse,
    status_code=status.HTTP_200_OK,
)
def upload_installed_applications(
    payload: InstalledApplicationInventoryUpload,
    db: DatabaseSession,
    current_device: CurrentDevice,
) -> InstalledApplicationInventoryResponse:
    """Replace inventory for the authenticated device."""

    return InstalledApplicationService(
        db
    ).replace_inventory(
        device=current_device,
        payload=payload,
    )


@router.get(
    "/organizations/{organization_id}/devices/{device_id}/apps",
    response_model=list[InstalledApplicationResponse],
)
def list_installed_applications(
    organization_id: UUID,
    device_id: UUID,
    db: DatabaseSession,
    current_user: CurrentUser,
) -> list[InstalledApplicationResponse]:
    """Return installed applications for one managed device."""

    device_service = DeviceService(db)

    try:
        device_service.get_device(
            organization_id=organization_id,
            device_id=device_id,
            actor=current_user,
        )
    except DevicePermissionDeniedError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except DeviceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return InstalledApplicationService(
        db
    ).list_inventory(
        organization_id=organization_id,
        device_id=device_id,
    )


class ApprovedAppVersionInput(BaseModel):
    minimum_version_code: int = Field(strict=True, gt=0, le=9007199254740991)
    version_name: str | None = Field(default=None, max_length=100)


APPROVED_PACKAGES = frozenset({
    "com.blackbird.hiveagent",
    "com.android.chrome",
    "com.livebuzz.newsmartscan",
    "com.livebuzz.liveScan",
    "com.livebuzz.entranceScan",
    "io.github.visnkmr.nokeyboard",
    "com.unitech.stagego2",
})


@router.get("/organizations/{organization_id}/approved-apps")
def list_approved_apps(
    organization_id: UUID,
    db: DatabaseSession,
    current_user: CurrentUser,
) -> list[dict]:
    try:
        DeviceService(db)._require_permission(
            organization_id=organization_id,
            actor=current_user,
            permission_code="devices.read",
        )
    except DevicePermissionDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    rows = db.execute(text(
        "SELECT package_name, minimum_version_code, version_name, "
        "approved_by_user_id, approved_at FROM approved_app_versions "
        "WHERE organization_id = :org ORDER BY package_name"
    ), {"org": organization_id}).mappings()
    return [dict(row) for row in rows]


@router.put("/organizations/{organization_id}/approved-apps/{package_name}")
def approve_app_version(
    organization_id: UUID,
    package_name: str,
    payload: ApprovedAppVersionInput,
    db: DatabaseSession,
    current_user: CurrentUser,
) -> dict:
    try:
        DeviceService(db)._require_permission(
            organization_id=organization_id,
            actor=current_user,
            permission_code="devices.update",
        )
    except DevicePermissionDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if package_name not in APPROVED_PACKAGES:
        raise HTTPException(status_code=400, detail="Package is not in the scanner profile.")
    row = db.execute(text(
        "INSERT INTO approved_app_versions "
        "(organization_id, package_name, minimum_version_code, version_name, approved_by_user_id) "
        "VALUES (:org, :package, :version, :name, :actor) "
        "ON CONFLICT (organization_id, package_name) DO UPDATE SET "
        "minimum_version_code = EXCLUDED.minimum_version_code, "
        "version_name = EXCLUDED.version_name, "
        "approved_by_user_id = EXCLUDED.approved_by_user_id, approved_at = now() "
        "WHERE approved_app_versions.minimum_version_code <= EXCLUDED.minimum_version_code "
        "RETURNING package_name, minimum_version_code, version_name, approved_by_user_id, approved_at"
    ), {
        "org": organization_id, "package": package_name,
        "version": payload.minimum_version_code, "name": payload.version_name,
        "actor": current_user.id,
    }).mappings().one_or_none()
    if row is None:
        db.rollback()
        raise HTTPException(status_code=409, detail="Cannot lower an approved minimum version.")
    result = dict(row)
    db.commit()
    return result


@router.get("/device-agent/provisioning")
def get_device_provisioning(
    db: DatabaseSession,
    current_device: CurrentDevice,
) -> list[dict]:
    """Return the required profile for the authenticated device's organization."""
    rows = db.execute(
        text(
            "SELECT package_name, minimum_version_code, version_name "
            "FROM approved_app_versions WHERE organization_id = :org"
        ),
        {"org": current_device.organization_id},
    ).mappings()
    approved = {row["package_name"]: dict(row) for row in rows}
    return [
        approved.get(package, {
            "package_name": package,
            "minimum_version_code": None,
            "version_name": None,
        })
        for package in sorted(APPROVED_PACKAGES)
    ]
