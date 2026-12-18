"""Run with python app.py. Use a single worker on localhost."""
import json
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from examples import seed
from qualify import Message, ROOT, normalize
from store import Store, read
from workflow import run_flow, review

load_dotenv(ROOT/'.env')
LIVE = bool(os.getenv('GEMINI_API_KEY'))
db = Store(os.getenv('DATABASE_URL') or ROOT/'pilot.db')


@asynccontextmanager
async def start(app):
    if os.getenv('SEED_DEMO', '1') == '1' and not db.leads():
        seed(db)
    yield


app = FastAPI(title='LeadPilot', lifespan=start)


@app.get('/api/inbox')
def inbox():
    reports = []
    for mode in ('offline','live'):
        path = ROOT/'evaluation'/(mode+'.json')
        if path.exists():
            reports.append(json.loads(path.read_text(encoding='utf8')))
    return dict(leads=db.leads(), live=LIVE, reports=reports, pending=len(db.pending()))


def submit(msg, linked=None):
    try:
        return run_flow(db, msg, live=LIVE, linked=linked)
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from None


@app.post('/api/hooks/{source}')
def hook(source: str, payload: dict):
    try:
        msg = normalize(source, payload)
    except (KeyError, ValueError, TypeError, AttributeError):
        raise HTTPException(422, 'Check the source, name, message and contact format.') from None
    return submit(msg)


class Reply(BaseModel):
    body: str = Field(min_length=1, max_length=3000)
    event_id: str = Field(min_length=1, max_length=100)


@app.post('/api/leads/{uid}/reply')
def reply(uid: str, r: Reply):
    with db.transaction() as sql:
        lead = read(sql, 'leads', uid)
    if not lead:
        raise HTTPException(404, 'Unknown lead')
    if not r.body.strip():
        raise HTTPException(422, 'Enter a message')
    msg = Message(event_id=r.event_id, source=lead['source'], name=lead['name'], body=r.body,
                  email=lead['email'], phone=lead['phone'], handle=lead['handle'])
    return submit(msg, linked=uid)


@app.post('/api/leads/{uid}/review/{action}')
def decide(uid: str, action: str):
    try:
        return review(db, uid, action)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None


@app.post('/api/retry')
def retry():
    for key, payload in db.pending():
        info = json.loads(payload)
        submit(Message(**info['msg']), info['linked'])
        db.pending(key)
    return {'pending': len(db.pending())}


app.mount('/', StaticFiles(directory=ROOT/'web', html=True), name='ui')

if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host='127.0.0.1', port=8000, access_log=False)
