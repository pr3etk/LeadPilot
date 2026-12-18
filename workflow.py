import hashlib
import json
import re
import time
import uuid
from datetime import datetime, timedelta, timezone

from qualify import EMAIL, PHONE, FACTS, Message, extract, first
from policy import move, plan, score, POLICY
from store import LOCK, put, read


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def redact(text):
    return re.sub(EMAIL + '|' + PHONE + r'|@[\w.]+', '[masked]', text)


def identity(msg):
    # Use explicit identifiers or literal contact details. Never match on a display name.
    email = (msg.email or first(EMAIL, msg.body) or '').lower()
    phone = re.sub(r'\D', '', msg.phone or first(PHONE, msg.body) or '')
    if len(phone) == 12 and phone.startswith('91'):
        phone = phone[2:]
    handle = msg.handle.strip('@').lower() if msg.source == 'Instagram' else ''
    return dict(email=email, phone=phone, handle=handle)


def emit(text):
    """Replaceable simulator. Appending to the CRM transcript is the only delivery."""
    return text


def send(text):
    for attempt in range(3):
        try:
            return emit(text), attempt
        except (OSError, TimeoutError):
            time.sleep(.03 * (2 ** attempt))
    return None, 3


def initialize(msg, now):
    return dict(id=uuid.uuid4().hex, name=msg.name, company=msg.company, status='New', owner='Pilot',
                created=now, updated=now, fields={}, history=[], messages=[], sent=0, sources=[],
                email='', phone='', handle='', slots=[], meeting=None, issue=None)


def run_flow(db, msg, live=False, version='v2', now=None, linked=None):
    now = now or time.time()
    key = digest(msg.source + '/' + msg.event_id)
    with LOCK:
        for attempt in range(3):
            try:
                with db.transaction() as sql:
                    seen = read(sql, 'events', key)
                    if seen:
                        return dict(lead=read(sql, 'leads', seen), replay=True, usage=[0,0], calls=0)
                break
            except Exception:
                if attempt == 2:
                    db.pending(key, json.dumps(dict(msg=msg.model_dump(), linked=linked)))
                    raise RuntimeError('CRM unavailable. Input queued locally.') from None
                time.sleep(.05 * (2 ** attempt))
        ids = identity(msg)
        fields, model, errors, usage = extract(msg.body, version, live)
        for retry in range(3):
            try:
                with db.transaction() as sql:
                    aliases = [digest(k + ':' + v) for k, v in ids.items() if v]
                    matches = {x for a in aliases if (x := read(sql, 'aliases', a))}
                    if linked:
                        matches.add(linked)
                    conflict = len(matches) > 1
                    lead = read(sql, 'leads', next(iter(matches))) if len(matches) == 1 else initialize(msg, now)
                    if not lead:
                        raise ValueError('Unknown lead')
                    if not conflict and (not matches or fields.risk in ('none','stop')):
                        for a in aliases:
                            put(sql, 'aliases', a, lead['id'])
                    previous = lead['status']
                    path = [previous]
                    if previous != 'Opted out':
                        move(lead, 'Qualifying', path)
                    lead['updated'] = now
                    lead['source'] = msg.source
                    if msg.source not in lead['sources']:
                        lead['sources'].append(msg.source)
                    lead['messages'].append(dict(side='in', text=msg.body, at=now, source=msg.source))
                    fault = ('Conflicting identifiers. Check manually.' if conflict else
                             'Model unavailable. Check provisional extraction.' if model == 'fallback' else '')
                    quoted = fields.model_dump()
                    prior = lead['fields']
                    safe = fields.risk == 'none' and previous != 'Opted out'
                    if not matches and not safe:
                        lead.update({k:v for k,v in ids.items() if v})
                    if safe:
                        lead.update({k:v for k,v in ids.items() if v})
                        lead['company'] = msg.company or fields.company or lead['company']
                        prior.update({k:quoted[k] for k in FACTS if quoted[k]})
                        if fields.intent != 'unclear' or 'intent' not in prior:
                            prior['intent'] = fields.intent
                    prior.setdefault('intent', 'unclear')
                    prior['risk'] = fields.risk
                    if previous == 'Opted out':
                        prior['risk'] = 'stop'
                    if safe and previous in ('Booking offered', 'Booked') and re.fullmatch(r'\s*(?:slot )?[12][.! ]*',msg.body,re.I):
                        prior['intent'] = 'business'
                    if safe or 'points' not in lead:
                        lead.update(score(prior, bool(lead['email'] or lead['phone'] or lead['handle'])))
                    if fault:
                        lead['confidence'] = min(.3, lead['confidence'])
                    if previous != 'Opted out':
                        move(lead, 'Scored', path)
                    if previous != 'Booking offered':
                        day = datetime.fromtimestamp(now, timezone(timedelta(hours=5.5))) + timedelta(days=1)
                        lead['slots'] = [day.strftime('%d %b, ') + s + ' IST' for s in ['11:00','15:00']]
                    target, text, why = plan(lead, msg.body, previous, fault)
                    lead['issue'] = 'Extraction' if model == 'fallback' else None
                    attempts = 0
                    if text:
                        delivered, attempts = send(text)
                        if delivered:
                            lead['messages'].append(dict(side='out', text=delivered, at=now, source='Simulation'))
                            lead['sent'] += 1
                        else:
                            lead['issue'] = 'Delivery'
                            lead['retry'] = dict(target=target, text=text)
                            target, why = 'Delivery failed', 'Simulated delivery failed three times.'
                    if previous != 'Opted out':
                        move(lead, target, path)
                    if target == 'Review' and previous == 'Assigned':
                        move(lead, 'Assigned', path)
                        target = 'Assigned'
                    lead['owner'] = 'You' if target == 'Assigned' else 'Sales' if target in ['Review','Delivery failed'] else 'Pilot'
                    lead['action'] = why
                    audit = dict(time=now, event=key[:12], source=msg.source, path=path, model=model,
                                 prompt=version, policy=POLICY, errors=errors, tokens=usage, db_retries=retry,
                                 delivery_retries=attempts, input=redact(msg.body.replace(msg.name, '[name]')),
                                 output={k:redact(v) if v else v for k,v in quoted.items()},
                                 score=lead['points'], label=lead['label'], action=why, decision=target)
                    lead['history'].append(audit)
                    put(sql, 'leads', lead['id'], lead)
                    put(sql, 'events', key, lead['id'])
                return dict(lead=lead, replay=False, usage=usage,
                            calls=len(errors)+int(model not in ('guard','fallback','offline')))
            except (ValueError, TypeError, KeyError, AssertionError):
                raise
            except Exception:
                if retry == 2:
                    db.pending(key, json.dumps(dict(msg=msg.model_dump(), linked=linked)))
                    raise RuntimeError('Write failed. Input queued locally.') from None
                time.sleep(.05 * (2 ** retry))


def review(db, uid, action):
    with LOCK, db.transaction() as sql:
        lead = read(sql, 'leads', uid)
        if not lead:
            raise ValueError('Unknown lead')
        path = [lead['status']]
        now = time.time()
        if action == 'retry' and lead['status'] == 'Delivery failed':
            item = lead['retry']
            move(lead, 'Qualifying', path)
            move(lead, 'Scored', path)
            delivered, _ = send(item['text'])
            if not delivered:
                raise ValueError('Delivery still unavailable')
            lead['messages'].append(dict(side='out', text=delivered, at=now, source='Simulation'))
            lead['sent'] += 1
            move(lead, item['target'], path)
            lead['action'] = 'Replayed simulated delivery.'
            lead['owner'] = 'Pilot'
        elif action in ('accept','close'):
            move(lead, 'Assigned' if action == 'accept' else 'Closed', path)
            lead['owner'] = 'You'
            lead['action'] = 'Human accepted handover.' if action == 'accept' else 'Human closed review.'
        else:
            raise ValueError('Unsupported action')
        lead['issue'] = None
        lead['updated'] = now
        lead['history'].append(dict(path=path, time=now, model='Human', action=lead['action']))
        put(sql, 'leads', uid, lead)
    return lead
