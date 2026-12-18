"""All state changes and outbound choices live in Python."""
import re
from qualify import first

CAP = 4
POLICY = 'services-1'
EDGES = {
    'New': {'Qualifying'},
    'Qualifying': {'Scored'},
    'Scored': {'Review', 'Opted out', 'Parked', 'Follow-up sent', 'Awaiting details',
               'Booking offered', 'Booked', 'Delivery failed', 'Message limit'},
    'Review': {'Assigned', 'Closed'},
    'Assigned': {'Closed'},
    'Opted out': set()
}
for status in EDGES['Scored'] | {'Assigned', 'Closed'}:
    if status != 'Opted out':
        EDGES.setdefault(status, set()).add('Qualifying')


def move(lead, target, path):
    if target not in EDGES[lead['status']]:
        raise ValueError('Invalid transition')
    lead['status'] = target
    path.append(target)


def score(fields, reachable):
    t = fields.get('timeline') or ''
    amount = fields.get('budget') or ''
    b = re.search(r'\d+(?:\.\d+)?', amount.replace(',', ''))
    money = float(b[0]) if b else 0
    if first(r'(?:lakh|lac|l\b)', amount):
        money *= 100000
    elif first(r'k\b', amount):
        money *= 1000
    slow = first(r'quarter|year|\b(?:[2-9]|\d\d+) months?', t)
    role = fields.get('role') or ''
    active = fields.get('intent') == 'business' and bool(fields.get('need'))
    signals = {
        'Service fit': 35 if active else 0,
        'Budget': (25 if money >= 50000 and '$' not in amount else 10 if money else 0),
        'Timeline': 5 if slow else 20 if t else 0,
        'Authority': 15 if first(r'founder|owner|ceo|cto|director|partner', role) else 5 if role else 0,
        'Contact': 5 if reachable else 0
    }
    if not active:
        signals = dict.fromkeys(signals, 0)
    points = sum(signals.values())
    label = 'Hot' if points >= 75 else 'Warm' if points >= 35 else 'Cold'
    confidence = (0.92 if fields['intent'] == 'other' else 0.35 if not active else
                  round(.68 + .08 * sum(bool(x) for x in (amount, t, role)) + .04 * reachable, 2))
    reason = ('Exploratory or outside our services.' if fields['intent'] == 'other' else
              'No clear service request yet.' if not active else
              'Service match' + (', stated budget' if amount else '') +
              (', longer timeline' if slow else ', near-term timeline' if t else '') +
              (', decision-maker identified' if signals['Authority'] == 15 else '') + '.')
    return dict(points=points, label=label, confidence=confidence, reason=reason, signals=signals)


def plan(lead, message, previous, fault):
    f = lead['fields']
    risk = f['risk']
    if risk == 'stop' or previous == 'Opted out':
        return 'Opted out', '', 'All automated messages suppressed.'
    if risk != 'none' or fault or previous in ('Review', 'Assigned'):
        return 'Review', '', fault or ('Review required for ' + risk if risk != 'none' else 'Human review pending.')
    if lead['confidence'] < .6:
        return 'Review', '', 'Low confidence. A person must verify the request.'
    if previous == 'Booked' and lead.get('meeting'):
        return 'Booked', '', 'Existing simulated booking retained.'
    if lead['label'] == 'Cold':
        return 'Parked', '', 'No outreach for low fit.'
    if not (lead['email'] or lead['phone'] or lead['handle']):
        return 'Review', '', 'No return contact.'
    if lead['sent'] >= CAP:
        return 'Message limit', '', 'Four automatic messages already logged.'
    if lead['label'] == 'Hot':
        if previous == 'Booking offered':
            choice = first(r'\b(?:slot )?[12]\b', message) if re.fullmatch(r'\s*(?:slot )?[12][.! ]*', message, re.I) else None
            if choice:
                slot = lead['slots'][int(choice[-1])-1]
                lead['meeting'] = slot
                return 'Booked', 'Demo booking recorded for ' + slot + ' on Google Meet. No invitation sent.', 'Simulated slot selected.'
            return 'Booking offered', '', 'Waiting for a valid slot number. No repeat offer.'
        if lead['sent'] >= CAP - 1:
            return 'Review', '', 'One message left. A person should schedule the meeting.'
        return 'Booking offered', ('Would you like a Google Meet consultation? Reply 1 for ' +
                lead['slots'][0] + ' or 2 for ' + lead['slots'][1] + '. These are simulated slots.'), 'Offer a consultation.'
    if previous in ('Awaiting details', 'Follow-up sent') and lead.get('asked'):
        return 'Awaiting details', '', 'Retain a conservative score. No automatic chase.'
    questions = []
    if not f.get('budget'):
        questions.append('What budget range do you have in mind?')
    if not f.get('timeline'):
        questions.append('When would you like to launch?')
    lead['asked'] = True
    service = first(r'chatbot|website|app\b|cloud|automation|online store|landing page', f.get('need') or '')
    topic = service.lower() if service else 'technology'
    note = 'Thanks for your ' + topic + ' enquiry. '
    if questions:
        return 'Awaiting details', note + ' '.join(questions), 'Personalized follow-up to clarify missing details.'
    return 'Follow-up sent', note + 'Would you like to discuss the scope with our team?', 'Personalized follow-up.'
