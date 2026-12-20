from fastapi import HTTPException


class State:
    actions = {}

    def execute(self, item, action, role, data):
        if action not in self.actions:
            raise HTTPException(409, "Действие недоступно в текущем состоянии")
        if self.actions[action] != role:
            raise HTTPException(403, "У роли нет права на это действие")
        if action != "edit" and data.fields is not None:
            raise HTTPException(422, "Поля можно менять только через edit")
        if (
            action not in ("owner_review", "security_review")
            and data.decision is not None
        ):
            raise HTTPException(422, "Решение допустимо только при проверке")
        self.apply(item, action, data)


def edit(item, fields):
    if fields is None:
        raise HTTPException(422, "Для исправления передайте fields")
    item.employee_name = fields.employee_name
    item.system_name = fields.system_name
    item.access_level = fields.access_level
    item.justification = fields.justification
    item.access_days = fields.access_days
    item.status = "draft"


class Draft(State):
    actions = {"edit": "employee", "submit": "employee", "cancel": "employee"}

    def apply(self, item, action, data):
        if action == "edit":
            edit(item, data.fields)
        elif action == "cancel":
            item.status = "cancelled"
        else:
            if item.access_level == "admin" and item.access_days > 30:
                raise HTTPException(422, "Для admin допустимо не более 30 дней")
            item.status = "manager_review"


class ManagerReview(State):
    actions = {
        "approve": "manager",
        "reject": "manager",
        "revise": "manager",
        "expire": "system",
    }

    def apply(self, item, action, data):
        if action == "approve":
            item.status = "parallel_review"
        elif action == "reject":
            item.status = "rejected"
        elif action == "expire":
            item.status = "expired"
        else:
            if not data.comment:
                raise HTTPException(422, "Укажите причину доработки")
            item.status = "revision"


class Revision(State):
    actions = {"edit": "employee", "cancel": "employee"}

    def apply(self, item, action, data):
        if action == "edit":
            edit(item, data.fields)
        else:
            item.status = "cancelled"


class ParallelReview(State):
    actions = {"owner_review": "owner", "security_review": "security"}

    def apply(self, item, action, data):
        if not data.decision:
            raise HTTPException(422, "Передайте decision")
        if action == "owner_review":
            if item.owner_decision:
                raise HTTPException(422, "Владелец уже ответил")
            item.owner_decision = data.decision
        else:
            if item.security_decision:
                raise HTTPException(422, "Служба ИБ уже ответила")
            item.security_decision = data.decision

        # Даже после отказа ждём второй ответ.
        if item.owner_decision and item.security_decision:
            if item.owner_decision == item.security_decision == "approved":
                item.status = "approved"
            else:
                item.status = "rejected"


class Approved(State):
    actions = {"grant": "system"}

    def apply(self, item, action, data):
        item.status = "granted"


class Granted(State):
    actions = {}


class Rejected(State):
    actions = {}


class Expired(State):
    actions = {}


class Cancelled(State):
    actions = {}


# Справочник классов. Сами правила находятся внутри состояний.
STATES = {
    "draft": Draft,
    "manager_review": ManagerReview,
    "revision": Revision,
    "parallel_review": ParallelReview,
    "approved": Approved,
    "granted": Granted,
    "rejected": Rejected,
    "expired": Expired,
    "cancelled": Cancelled,
}
