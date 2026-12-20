from fastapi import HTTPException
from sqlalchemy import func, select

from app.models import AccessRequest, History, numbers
from app.states import STATES


def get_item(db, id, lock=False):
    query = select(AccessRequest).where(AccessRequest.id == id)
    if lock:
        query = query.with_for_update()
    item = db.scalar(query)
    if item is None:
        raise HTTPException(404, "Заявка не найдена")
    return item


def record(db, item, action, old, role, actor, comment):
    db.add(
        History(
            request_id=item.id,
            action=action,
            from_status=old,
            to_status=item.status,
            actor_role=role,
            actor=actor,
            comment=comment,
        )
    )


def create(db, fields, role, actor):
    if role != "employee":
        raise HTTPException(403, "Создание доступно сотруднику")
    with db.begin():
        serial = db.scalar(select(numbers.next_value()))
        item = AccessRequest(number=f"REQ-{serial:06d}", **fields.model_dump())
        db.add(item)
        db.flush()  # Нужны UUID и начальный статус для истории.
        record(db, item, "create", None, role, actor, None)
    return item


def perform(db, id, action, data, role, actor):
    with db.begin():
        item = get_item(db, id, lock=True)
        old = item.status
        state = STATES[old]()
        state.execute(item, action, role, data)
        item.updated_at = db.scalar(select(func.clock_timestamp()))
        record(db, item, action, old, role, actor, data.comment)
    return item
