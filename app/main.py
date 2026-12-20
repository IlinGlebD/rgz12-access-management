from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteError

from app import schemas, service
from app.db import get_db
from app.models import AccessRequest, History
from app.states import STATES

app = FastAPI(
    title="Управление доступом к ИС",
    version="1.0",
    responses={n: {"model": schemas.Error} for n in (403, 404, 409, 422, 503)},
)
BASE = "/api/v1/access-requests"
DB = Annotated[Session, Depends(get_db)]
Role = Annotated[schemas.Role, Header(alias="X-Role")]
Actor = Annotated[str, Header(alias="X-Actor", pattern=r"\S", max_length=100)]


def error(status, detail):
    codes = {
        403: "forbidden",
        404: "not_found",
        405: "method_not_allowed",
        409: "invalid_action",
        422: "invalid_data",
        503: "db_unavailable",
    }
    return JSONResponse(
        status_code=status,
        content={"error": codes.get(status, "server_error"), "detail": detail},
    )


@app.exception_handler(StarletteError)
def http_error(request, exc):
    return error(exc.status_code, str(exc.detail))


@app.exception_handler(RequestValidationError)
def validation_error(request, exc):
    first = exc.errors()[0]
    field = ".".join(str(part) for part in first["loc"])
    return error(422, f"{field} — {first['msg']}")


@app.exception_handler(SQLAlchemyError)
def database_error(request, exc):
    return error(503, "Ошибка обращения к базе данных")


@app.exception_handler(Exception)
def server_error(request, exc):
    return error(500, "Внутренняя ошибка сервера")


@app.get("/health", response_model=schemas.Health)
def health(db: DB):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "db": "ok"}


@app.post(BASE, status_code=201, response_model=schemas.RequestOut)
def create(fields: schemas.Fields, role: Role, actor: Actor, db: DB):
    return service.create(db, fields, role, actor.strip())


@app.get(BASE + "/{id}", response_model=schemas.RequestOut)
def get_request(id: UUID, db: DB):
    return service.get_item(db, id)


@app.get(BASE, response_model=schemas.Page)
def get_list(
    db: DB,
    status: list[schemas.Status] | None = Query(None),
    created_from: AwareDatetime | None = None,
    created_to: AwareDatetime | None = None,
    system_name: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    if created_from and created_to and created_from > created_to:
        raise HTTPException(422, "Начало периода позже конца")
    query = select(AccessRequest)
    if status:
        query = query.where(AccessRequest.status.in_(status))
    if created_from:
        query = query.where(AccessRequest.created_at >= created_from)
    if created_to:
        query = query.where(AccessRequest.created_at <= created_to)
    if system_name:
        query = query.where(AccessRequest.system_name == system_name)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    query = query.order_by(AccessRequest.created_at.desc(), AccessRequest.id.desc())
    items = db.scalars(query.limit(limit).offset(offset)).all()
    return {"items": items, "total": total}


@app.get(BASE + "/{id}/actions", response_model=list[str])
def actions(id: UUID, role: Role, db: DB):
    item = service.get_item(db, id)
    state = STATES[item.status]()
    return [action for action, allowed in state.actions.items() if allowed == role]


@app.post(BASE + "/{id}/actions/{action}", response_model=schemas.RequestOut)
def perform(
    id: UUID, action: str, data: schemas.Action, role: Role, actor: Actor, db: DB
):
    return service.perform(db, id, action, data, role, actor.strip())


@app.get(BASE + "/{id}/history", response_model=list[schemas.HistoryOut])
def history(id: UUID, db: DB):
    service.get_item(db, id)
    query = select(History).where(History.request_id == id).order_by(History.id)
    return db.scalars(query).all()
