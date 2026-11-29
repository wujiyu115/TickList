# -*- coding: utf-8 -*-
"""笔记文件夹访问密码测试"""

UNLOCK_HEADER = "X-Note-Unlock"


def _create_folder(client, headers, name="Locked", **kwargs):
    payload = {"name": name}
    payload.update(kwargs)
    resp = client.post("/api/note-folders", json=payload, headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


def _create_note(client, headers, folder_id=None, title="Note"):
    resp = client.post(
        "/api/notes",
        json={"title": title, "content": "secret content", "folder_id": folder_id},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _unlock(client, headers, folder_id, password):
    return client.post(
        f"/api/note-folders/{folder_id}/unlock",
        json={"password": password},
        headers=headers,
    )


# ========== 设置 / 取消密码 ==========

def test_create_folder_with_password_hides_hash(app_client, auth_headers):
    folder = _create_folder(app_client, auth_headers, password="1234")

    assert folder["is_locked"] is True
    assert "password_hash" not in folder

    listed = app_client.get("/api/note-folders", headers=auth_headers).json()["folders"]
    matched = [f for f in listed if f["id"] == folder["id"]][0]
    assert matched["is_locked"] is True
    assert "password_hash" not in matched


def test_create_folder_with_short_password_rejected(app_client, auth_headers):
    resp = app_client.post(
        "/api/note-folders", json={"name": "Bad", "password": "12"}, headers=auth_headers
    )
    assert resp.status_code == 400


def test_set_and_clear_password(app_client, auth_headers):
    folder = _create_folder(app_client, auth_headers)
    assert folder["is_locked"] is False

    updated = app_client.put(
        f"/api/note-folders/{folder['id']}", json={"password": "abcd"}, headers=auth_headers
    ).json()
    assert updated["is_locked"] is True

    cleared = app_client.put(
        f"/api/note-folders/{folder['id']}", json={"clear_password": True}, headers=auth_headers
    ).json()
    assert cleared["is_locked"] is False


# ========== 解锁 ==========

def test_unlock_returns_token(app_client, auth_headers):
    folder = _create_folder(app_client, auth_headers, password="pass1234")

    resp = _unlock(app_client, auth_headers, folder["id"], "pass1234")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["folder_id"] == folder["id"]
    assert body["unlock_token"]


def test_unlock_with_wrong_password(app_client, auth_headers):
    folder = _create_folder(app_client, auth_headers, password="pass1234")

    resp = _unlock(app_client, auth_headers, folder["id"], "wrong")
    assert resp.status_code == 403


def test_unlock_folder_without_password(app_client, auth_headers):
    folder = _create_folder(app_client, auth_headers)

    resp = _unlock(app_client, auth_headers, folder["id"], "whatever")
    assert resp.status_code == 400


# ========== 笔记可见性 ==========

def test_locked_folder_notes_hidden_until_unlock(app_client, auth_headers):
    folder = _create_folder(app_client, auth_headers, password="pass1234")
    note = _create_note(app_client, auth_headers, folder["id"], title="Secret")
    open_note = _create_note(app_client, auth_headers, None, title="Public")

    locked_list = app_client.get("/api/notes", headers=auth_headers).json()
    ids = [n["id"] for n in locked_list["notes"]]
    assert note["id"] not in ids
    assert open_note["id"] in ids
    assert locked_list["total"] == len(ids)

    detail = app_client.get(f"/api/notes/{note['id']}", headers=auth_headers)
    assert detail.status_code == 403
    assert detail.json()["code"] == "note_folder_locked"
    assert detail.json()["folder_id"] == folder["id"]

    token = _unlock(app_client, auth_headers, folder["id"], "pass1234").json()["unlock_token"]

    unlocked_list = app_client.get(
        "/api/notes", headers={**auth_headers, UNLOCK_HEADER: token}
    ).json()
    unlocked_ids = [n["id"] for n in unlocked_list["notes"]]
    assert note["id"] in unlocked_ids

    unlocked_detail = app_client.get(
        f"/api/notes/{note['id']}", headers={**auth_headers, UNLOCK_HEADER: token}
    )
    assert unlocked_detail.status_code == 200
    assert unlocked_detail.json()["content"] == "secret content"


def test_forged_unlock_token_rejected(app_client, auth_headers):
    folder = _create_folder(app_client, auth_headers, password="pass1234")
    note = _create_note(app_client, auth_headers, folder["id"], title="Secret")

    detail = app_client.get(
        f"/api/notes/{note['id']}", headers={**auth_headers, UNLOCK_HEADER: "forged-token"}
    )
    assert detail.status_code == 403


def test_child_folder_inherits_lock(app_client, auth_headers):
    parent = _create_folder(app_client, auth_headers, name="Parent", password="pass1234")
    child = _create_folder(app_client, auth_headers, name="Child", parent_id=parent["id"])
    assert child["is_locked"] is False  # 自身没设密码

    note = _create_note(app_client, auth_headers, child["id"], title="Child Secret")

    detail = app_client.get(f"/api/notes/{note['id']}", headers=auth_headers)
    assert detail.status_code == 403
    assert detail.json()["folder_id"] == parent["id"]

    token = _unlock(app_client, auth_headers, parent["id"], "pass1234").json()["unlock_token"]
    unlocked = app_client.get(
        f"/api/notes/{note['id']}", headers={**auth_headers, UNLOCK_HEADER: token}
    )
    assert unlocked.status_code == 200


def test_removing_password_restores_visibility(app_client, auth_headers):
    folder = _create_folder(app_client, auth_headers, password="pass1234")
    note = _create_note(app_client, auth_headers, folder["id"], title="Secret")

    assert app_client.get(f"/api/notes/{note['id']}", headers=auth_headers).status_code == 403

    app_client.put(
        f"/api/note-folders/{folder['id']}", json={"clear_password": True}, headers=auth_headers
    )

    assert app_client.get(f"/api/notes/{note['id']}", headers=auth_headers).status_code == 200

def test_password_change_invalidates_previous_token(app_client, auth_headers):
    folder = _create_folder(app_client, auth_headers, password="pass1234")
    note = _create_note(app_client, auth_headers, folder["id"], title="Secret")

    old_token = _unlock(app_client, auth_headers, folder["id"], "pass1234").json()["unlock_token"]
    assert app_client.get(
        f"/api/notes/{note['id']}", headers={**auth_headers, UNLOCK_HEADER: old_token}
    ).status_code == 200

    # 修改密码后，之前签发的令牌立即失效
    app_client.put(
        f"/api/note-folders/{folder['id']}", json={"password": "newpass5678"}, headers=auth_headers
    )
    assert app_client.get(
        f"/api/notes/{note['id']}", headers={**auth_headers, UNLOCK_HEADER: old_token}
    ).status_code == 403

    new_token = _unlock(app_client, auth_headers, folder["id"], "newpass5678").json()["unlock_token"]
    assert app_client.get(
        f"/api/notes/{note['id']}", headers={**auth_headers, UNLOCK_HEADER: new_token}
    ).status_code == 200
