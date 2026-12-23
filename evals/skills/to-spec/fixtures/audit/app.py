from fastapi import FastAPI
from db import connect

app = FastAPI()


@app.post("/events", status_code=200)
def add_event(detail: str):
    with connect() as db:
        db.execute("INSERT INTO events(detail) VALUES (?)", (detail,))
    return {"ok": True}
