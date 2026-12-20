from itertools import product

import pytest
from fastapi import HTTPException

from app.models import AccessRequest
from app.schemas import Action
from app.states import STATES


@pytest.mark.parametrize("first", ["owner", "security"])
@pytest.mark.parametrize("a,b", list(product(["approved", "rejected"], repeat=2)))
def test_two_votes(first, a, b):
    item = AccessRequest(status="parallel_review")
    second = "security" if first == "owner" else "owner"
    state = STATES[item.status]()
    state.execute(item, first + "_review", first, Action(decision=a))
    assert item.status == "parallel_review"
    with pytest.raises(HTTPException) as error:
        state.execute(item, first + "_review", first, Action(decision=b))
    assert error.value.status_code == 422
    state.execute(item, second + "_review", second, Action(decision=b))
    assert item.status == ("approved" if a == b == "approved" else "rejected")


def test_final_states():
    for status in ("granted", "expired", "cancelled", "rejected"):
        assert STATES[status]().actions == {}


def test_admin_limit():
    item = AccessRequest(status="draft", access_level="admin", access_days=31)
    state = STATES[item.status]()
    with pytest.raises(HTTPException) as error:
        state.execute(item, "submit", "employee", Action())
    assert error.value.status_code == 422 and item.status == "draft"
    assert item.access_days == 31
    item.access_days = 30
    state.execute(item, "submit", "employee", Action())
    assert item.status == "manager_review"
