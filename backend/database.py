# database.py — everything about CONNECTING to the database lives here.
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
import os

# the DB address. locally it's sqlite (a plain file, zero setup);
# in deployment we set DATABASE_URL env var to our Postgres url — same code works.
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./pocketchat.db")

# sqlite only: allows the file to be shared across requests. Postgres doesn't need it.
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args)

# SessionLocal is a factory — each request gets its own session (its own DB conversation)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base = the parent class every table model inherits from
Base = declarative_base()


def get_db():
    # FastAPI calls this per request: opens a session, hands it to the route, always closes it.
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
