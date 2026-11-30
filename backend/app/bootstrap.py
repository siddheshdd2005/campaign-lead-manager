from .catalogue import seed
from .db import Base, SessionLocal, engine
from .inbox import backfill_inbox, ensure_inbox_schema


def initialize():
    Base.metadata.create_all(engine)
    ensure_inbox_schema(engine)
    with SessionLocal() as db:
        seed(db)
        backfill_inbox(db)


if __name__ == "__main__":
    initialize()
    print("Database initialized. Administrator credentials and webhook verification token are in local .env.")
