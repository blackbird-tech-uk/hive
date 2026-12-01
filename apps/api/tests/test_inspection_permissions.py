from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from hive.modules.inspections.router import require_device


@pytest.mark.parametrize(
    ("permissions", "write", "expected"),
    [
        (set(), False, 403),
        ({"devices.read"}, False, None),
        ({"devices.read"}, True, 403),
        ({"devices.update"}, True, 403),
        ({"devices.read", "devices.update"}, True, None),
    ],
)
def test_inspection_permissions(monkeypatch, permissions, write, expected):
    organization_id, device_id = uuid4(), uuid4()
    actor = Mock(id=uuid4())
    repository = Mock()
    repository.user_has_permission.side_effect = (
        lambda **kwargs: kwargs["permission_code"] in permissions
    )
    repository.get_by_id.return_value = Mock()
    monkeypatch.setattr(
        "hive.modules.devices.service.DeviceRepository",
        lambda db: repository,
    )
    if expected:
        with pytest.raises(HTTPException) as exc:
            require_device(Mock(), organization_id, device_id, actor, write)
        assert exc.value.status_code == expected
    else:
        require_device(Mock(), organization_id, device_id, actor, write)
    for call in repository.user_has_permission.call_args_list:
        assert call.kwargs["organization_id"] == organization_id
        assert call.kwargs["user_id"] == actor.id


@pytest.mark.parametrize("write", [False, True])
def test_inspection_rejects_device_outside_organization(monkeypatch, write):
    organization_id, device_id = uuid4(), uuid4()
    repository = Mock()
    repository.user_has_permission.return_value = True
    repository.get_by_id.return_value = None
    monkeypatch.setattr(
        "hive.modules.devices.service.DeviceRepository",
        lambda db: repository,
    )
    with pytest.raises(HTTPException) as exc:
        require_device(Mock(), organization_id, device_id, Mock(id=uuid4()), write)
    assert exc.value.status_code == 404
    repository.get_by_id.assert_called_once_with(
        organization_id=organization_id, device_id=device_id
    )
