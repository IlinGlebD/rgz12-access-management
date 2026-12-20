from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

BASE = "/api/v1/access-requests"
FIELDS = {
    "employee_name": "Анна",
    "system_name": "CRM",
    "access_level": "read",
    "justification": "Сверка отчёта",
    "access_days": 14,
}


def headers(role):
    return {"X-Role": role, "X-Actor": "Demo"}


def create(client, **changes):
    result = client.post(BASE, headers=headers("employee"), json=FIELDS | changes)
    assert result.status_code == 201, result.text
    return BASE + "/" + result.json()["id"]


def act(client, url, action, role, code=200, **body):
    result = client.post(url + "/actions/" + action, headers=headers(role), json=body)
    assert result.status_code == code, result.text
    if code != 200:
        assert set(result.json()) == {"error", "detail"}
    return result.json()


def parallel(client):
    url = create(client)
    assert act(client, url, "submit", "employee")["status"] == "manager_review"
    assert act(client, url, "approve", "manager")["status"] == "parallel_review"
    return url


def test_health(client):
    result = client.get("/health")
    assert result.status_code == 200
    assert result.json() == {"status": "ok", "db": "ok"}


def test_create(client):
    url = create(client)
    item = client.get(url).json()
    assert item["status"] == "draft"
    assert item["number"] == "REQ-000001"
    assert item["owner_decision"] is None
    assert client.get(url + "/actions", headers=headers("employee")).json() == [
        "edit",
        "submit",
        "cancel",
    ]
    assert client.get(url + "/actions", headers=headers("manager")).json() == []
    (event,) = client.get(url + "/history").json()
    assert event["action"] == "create" and event["from_status"] is None
    assert event["actor_role"] == "employee" and event["actor"] == "Demo"


@pytest.mark.parametrize("first,second", [("owner", "security"), ("security", "owner")])
@pytest.mark.parametrize(
    "a,b",
    [
        ("approved", "approved"),
        ("rejected", "approved"),
        ("approved", "rejected"),
        ("rejected", "rejected"),
    ],
)
def test_reviews(client, first, second, a, b):
    url = parallel(client)
    one = act(client, url, first + "_review", first, decision=a)
    assert one["status"] == "parallel_review"
    assert one[first + "_decision"] == a and one[second + "_decision"] is None
    act(client, url, first + "_review", first, 422, decision=b)
    assert client.get(url).json() == one
    two = act(client, url, second + "_review", second, decision=b)
    events = client.get(url + "/history").json()
    assert [e["action"] for e in events] == [
        "create",
        "submit",
        "approve",
        first + "_review",
        second + "_review",
    ]
    assert events[3]["from_status"] == events[3]["to_status"] == "parallel_review"
    if a == b == "approved":
        assert two["status"] == "approved"
        assert act(client, url, "grant", "system")["status"] == "granted"
    else:
        assert two["status"] == "rejected"
    act(client, url, "grant", "system", 409)


def test_concurrent(client):
    url = parallel(client)

    def vote(role):
        return act(client, url, role + "_review", role, decision="approved")["status"]

    with ThreadPoolExecutor(2) as pool:
        assert set(pool.map(vote, ["owner", "security"])) == {
            "parallel_review",
            "approved",
        }
    item = client.get(url).json()
    assert item["owner_decision"] == item["security_decision"] == "approved"
    assert len(client.get(url + "/history").json()) == 5


def test_revision(client):
    url = create(client)
    act(client, url, "submit", "employee")
    act(client, url, "revise", "manager", 422)
    assert (
        act(client, url, "revise", "manager", comment="Уточнить срок")["status"]
        == "revision"
    )
    act(client, url, "submit", "employee", 409)
    changed = act(client, url, "edit", "employee", fields=FIELDS | {"access_days": 7})
    assert changed["status"] == "draft" and changed["access_days"] == 7
    assert act(client, url, "submit", "employee")["status"] == "manager_review"
    assert client.get(url + "/history").json()[2]["comment"] == "Уточнить срок"


def test_errors(client):
    url = create(client, access_level="admin", access_days=31)
    before = client.get(url).json()
    assert "submit" in client.get(url + "/actions", headers=headers("employee")).json()
    act(client, url, "submit", "manager", 403)
    act(client, url, "approve", "manager", 409)
    act(client, url, "edit", "employee", 422, status="granted")
    act(client, url, "submit", "employee", 422)
    act(client, url, "submit", "employee", 422, fields=FIELDS)
    assert client.get(url).json() == before
    assert len(client.get(url + "/history").json()) == 1
    act(
        client,
        url,
        "edit",
        "employee",
        fields=FIELDS | {"access_days": 30, "access_level": "admin"},
    )
    act(client, url, "submit", "employee")


def test_validation(client):
    for change in [
        {"access_days": 0},
        {"status": "granted"},
        {"system_name": "  "},
        {"access_level": "bad"},
    ]:
        result = client.post(BASE, headers=headers("employee"), json=FIELDS | change)
        assert result.status_code == 422 and set(result.json()) == {"error", "detail"}
    assert client.post(BASE, json=FIELDS).status_code == 422
    assert client.post(BASE, headers=headers("manager"), json=FIELDS).status_code == 403
    assert client.get(BASE).json()["total"] == 0


def test_missing(client):
    url = BASE + "/" + str(uuid4())
    for path in [url, url + "/history", url + "/actions"]:
        result = client.get(path, headers=headers("employee"))
        assert result.status_code == 404 and result.json()["error"] == "not_found"
    act(client, url, "submit", "employee", 404)


@pytest.mark.parametrize(
    "action,role,end",
    [
        ("cancel", "employee", "cancelled"),
        ("expire", "system", "expired"),
        ("reject", "manager", "rejected"),
    ],
)
def test_end(client, action, role, end):
    url = create(client)
    if action != "cancel":
        act(client, url, "submit", "employee")
    assert act(client, url, action, role)["status"] == end
    assert client.get(url + "/actions", headers=headers(role)).json() == []
    act(client, url, action, role, 409)


def test_cancel_revision(client):
    url = create(client)
    act(client, url, "submit", "employee")
    act(client, url, "revise", "manager", comment="Сменить уровень")
    act(client, url, "cancel", "employee")
    assert client.get(url).json()["status"] == "cancelled"


def test_list(client):
    first = client.get(create(client)).json()
    second = act(client, create(client), "submit", "employee")
    create(client, system_name="ERP")
    params = {
        "status": ["draft", "manager_review"],
        "system_name": "CRM",
        "limit": 1,
        "created_from": first["created_at"],
        "created_to": second["created_at"],
    }
    assert client.get(BASE, params=params).json() == {"total": 2, "items": [second]}
    assert client.get(BASE, params=params | {"offset": 1}).json() == {
        "total": 2,
        "items": [first],
    }
    assert client.get(BASE + "?status=manager_review").json()["total"] == 1
    assert client.get(BASE + "?limit=101").status_code == 422
    assert client.get(BASE + "?offset=-1").status_code == 422
