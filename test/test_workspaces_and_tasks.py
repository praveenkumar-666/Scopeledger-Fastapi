def test_unauthenticated_task_list_returns_401(client):
    res = client.get("/workspaces/1/tasks/")
    assert res.status_code == 401


def test_cross_workspace_task_access_returns_404(client, owner_headers, ws_a_id, ws_b_id):
    task_payload = {
        "task": "Secret WS A task",
        "due_time": "2026-12-31T18:00:00Z",
    }
    created = client.post(
        f"/workspaces/{ws_a_id}/tasks/",
        json=task_payload,
        headers=owner_headers,
    )
    assert created.status_code == 201, created.json()
    task_id = created.json()["id"]

    leak = client.get(
    f"/workspaces/{ws_b_id}/tasks/{task_id}",
    params={"task_id": task_id},
    headers=owner_headers,
)
    assert leak.status_code == 404, leak.json()

def test_rbac_matrix_viewer_editor_owner(client, ws_id, viewer_headers, editor_headers, owner_headers):
    assert client.get(f"/workspaces/{ws_id}/tasks/", headers=viewer_headers).status_code == 200
    assert client.post(
        f"/workspaces/{ws_id}/tasks/",
        json={"task": "Blocked", "due_time": "2026-12-31T18:00:00Z"},
        headers=viewer_headers,
    ).status_code == 403
    assert client.get(f"/workspaces/{ws_id}/audit-logs/", headers=viewer_headers).status_code == 403

    task_payload = {
        "task": "Editor task",
        "due_time": "2026-12-31T18:00:00Z",
    }
    created = client.post(
        f"/workspaces/{ws_id}/tasks/",
        json=task_payload,
        headers=editor_headers,
    )
    assert created.status_code == 201, created.json()
    assert client.get(f"/workspaces/{ws_id}/audit-logs/", headers=editor_headers).status_code == 403

    logs = client.get(f"/workspaces/{ws_id}/audit-logs/", headers=owner_headers)
    assert logs.status_code == 200
    assert logs.json()["total"] >= 1


def test_duplicate_membership_returns_409(client, ws_id, owner_headers, member_user_id):
    payload = {"user_id": member_user_id, "role": "viewer"}
    first = client.post(f"/workspaces/{ws_id}/members", json=payload, headers=owner_headers)
    assert first.status_code in (200, 201)

    duplicate = client.post(f"/workspaces/{ws_id}/members", json=payload, headers=owner_headers)
    assert duplicate.status_code == 409


def test_audit_log_survives_task_deletion(client, ws_id, owner_headers):
    task_payload = {
        "task": "Temporary task",
        "due_time": "2026-12-31T18:00:00Z",
    }
    created = client.post(
        f"/workspaces/{ws_id}/tasks/",
        json=task_payload,
        headers=owner_headers,
    )
    assert created.status_code == 201, created.json()
    task_id = created.json()["id"]

    deleted = client.delete(
    f"/workspaces/{ws_id}/tasks/{task_id}",
    params={"task_id": task_id},
    headers=owner_headers,
)
    assert deleted.status_code in (200, 204), deleted.json()

    logs = client.get(
        f"/workspaces/{ws_id}/audit-logs/?entity_type=task&action=deleted",
        headers=owner_headers,
    )
    assert logs.status_code == 200
    assert any(entry["entity_id"] == task_id for entry in logs.json()["items"])