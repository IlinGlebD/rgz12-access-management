import json
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

HOST = "http://127.0.0.1:8000"
BASE = "/api/v1/access-requests"


def call(path, expected, body=None, role="employee"):
    headers = {"Content-Type": "application/json", "X-Role": role, "X-Actor": "Demo"}
    data = json.dumps(body).encode() if body is not None else None
    with urlopen(
        Request(HOST + path, data=data, headers=headers), timeout=5
    ) as response:
        if response.status != expected:
            raise RuntimeError(f"HTTP {response.status}, ожидался {expected}")
        result = json.load(response)
    print(
        expected,
        path,
        result.get("status") if isinstance(result, dict) else len(result),
    )
    return result


def smoke():
    for _ in range(60):
        try:
            if call("/health", 200) == {"status": "ok", "db": "ok"}:
                break
        except (URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(2)
    else:
        raise RuntimeError("Нет успешного ответа /health")
    item = call(
        BASE,
        201,
        {
            "employee_name": "Анна",
            "system_name": "CRM",
            "access_level": "read",
            "justification": "Сверка отчёта",
            "access_days": 14,
        },
    )
    if item["status"] != "draft":
        raise RuntimeError("Ожидался черновик")
    url = BASE + "/" + item["id"]
    result = call(url + "/actions/submit", 200, {})
    if result["status"] != "manager_review" or result["id"] != item["id"]:
        raise RuntimeError("Ошибка отправки")
    return url


if __name__ == "__main__":
    smoke()
