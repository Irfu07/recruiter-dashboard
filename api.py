"""Shortlist • Task 03. Local synthetic recruitment API."""
import csv
import json
import sqlite3
from contextlib import asynccontextmanager, closing
from datetime import datetime
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

ROOT = Path(__file__).resolve().parent
Status = Literal["open", "pending", "closed"]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")
    application_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$", examples=["DEMO-001"])
    role: Literal["owner", "agent", "requester"]
    status: Status
    submitted_date: str = Field(min_length=1, examples=["2026-04-10"])
    reviewer_role: Literal["viewer", "recruiter"]


class Create(Record):
    status: Literal["open"]

    @field_validator("submitted_date")
    @classmethod
    def iso_date(cls, value):
        if len(value) < 10 or value[4] != "-" or value[7] != "-" or (len(value)>10 and value[10]!="T"):
            raise ValueError("Use YYYY-MM-DD or an ISO timestamp with T")
        datetime.fromisoformat(value)
        return value


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid")
    actor: Literal["candidate", "viewer", "recruiter"]
    expected_status: Status
    status: Status


def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


def prepare(path):
    source = ROOT / "input"
    working = ROOT / "working.csv"
    if working.read_bytes() != (source/"practice-data.csv").read_bytes():
        raise ValueError("Working copy differs from original")
    with working.open(newline="") as stream, (source/"data-dictionary.csv").open() as dictionary:
        reader = csv.DictReader(stream)
        if reader.fieldnames != [r["field"] for r in csv.DictReader(dictionary)] or reader.fieldnames != list(Record.model_fields):
            raise ValueError("Field mismatch")
        rows = list(reader)
    if len(rows)!=24 or rows != json.loads((source/"mock-input.json").read_text()):
        raise ValueError("Expected 24 matching synthetic records")
    data = [tuple(Record(**r).model_dump().values()) for r in rows]
    with closing(connect(path)) as db, db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='application'").fetchone():
            db.executescript("BEGIN;\n"+(ROOT/"schema.sql").read_text())
            db.executemany("INSERT INTO application VALUES(?,?,?,?,?)", data)


def lookup(db, key):
    row = db.execute("SELECT * FROM application WHERE application_id=?", (key,)).fetchone()
    if not row:
        raise HTTPException(404, "Unknown application")
    return dict(row)


def make_app(path):
    @asynccontextmanager
    async def lifespan(app):
        prepare(path)
        yield

    app = FastAPI(title="Shortlist | Application API", version="3.0", lifespan=lifespan,
                  description="Synthetic sandbox. Choose POST to create, GET to list or PATCH to change status.")

    @app.get("/", include_in_schema=False)
    def home():
        return FileResponse(ROOT/"index.html")

    @app.get("/applications", response_model=list[Record])
    def applications(status: Status | None = None):
        with closing(connect(path)) as db:
            return [dict(r) for r in db.execute(
                "SELECT * FROM application WHERE ? IS NULL OR status=? ORDER BY application_id",
                (status,status))]

    @app.post("/applications", status_code=201, response_model=Record)
    def create(item: Create):
        with closing(connect(path)) as db, db:
            try:
                db.execute("INSERT INTO application VALUES(?,?,?,?,?)",tuple(item.model_dump().values()))
            except sqlite3.IntegrityError as exc:
                raise HTTPException(409,"Duplicate application ID") from exc
            return lookup(db,item.application_id)

    @app.get("/applications/{application_id}/status")
    def get_status(application_id: str):
        with closing(connect(path)) as db:
            return {"application_id":application_id,"status":lookup(db,application_id)["status"]}

    @app.patch("/applications/{application_id}/status", response_model=Record)
    def update(application_id: str, change: Change):
        with closing(connect(path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            current = lookup(db,application_id)
            if change.actor=="viewer" or (change.actor=="recruiter" and current["reviewer_role"]!="recruiter"):
                raise HTTPException(403,"Actor cannot modify this record")
            if current["status"]!=change.expected_status:
                raise HTTPException(409,"Stale status. Refresh and retry")
            rule = db.execute("SELECT action FROM permission WHERE source=? AND actor=? AND target=?",
                              (change.expected_status,change.actor,change.status)).fetchone()
            if not rule:
                raise HTTPException(409,"Transition denied")
            db.execute("INSERT INTO history(application_id,source,actor,action) VALUES(?,?,?,?)",
                       (application_id,change.expected_status,change.actor,rule["action"]))
            return lookup(db,application_id)

    return app


app = make_app(ROOT/"local.sqlite")
if __name__=="__main__":
    import uvicorn
    uvicorn.run(app,host="127.0.0.1",port=8000)
