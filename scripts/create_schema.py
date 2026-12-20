from app.db import Base, engine
from app import models  # noqa: F401 — регистрация таблиц в Base.metadata

if __name__ == "__main__":
    Base.metadata.create_all(engine)
    print("Схема готова")
