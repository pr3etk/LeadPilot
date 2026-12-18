"""Extract evidence only. Neither the LLM nor the simulator can set a score."""
import json
import os
import re
import time
from pathlib import Path
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, field_validator

ROOT = Path(__file__).resolve().parent
FACTS = ('need', 'budget', 'timeline', 'role', 'company', 'location', 'contact')
EMAIL = r'[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}'
PHONE = r'(?<!\d)\+?\d[\d ()-]{8,16}\d(?!\d)'


class Fields(BaseModel):
    model_config = ConfigDict(extra='forbid')
    need: str | None
    budget: str | None
    timeline: str | None
    role: str | None
    company: str | None
    location: str | None
    contact: str | None
    intent: Literal['business', 'other', 'unclear']
    risk: Literal['none', 'injection', 'sensitive', 'stop']

    @field_validator(*FACTS)
    @classmethod
    def short_quote(cls, value):
        if value is not None and not 0 < len(value.strip()) <= 120:
            raise ValueError('Expected a short quote')
        return value


class Message(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    event_id: str = Field(min_length=1, max_length=100)
    source: Literal['Instagram', 'Website']
    name: str = Field(min_length=1, max_length=80)
    body: str = Field(min_length=1, max_length=3000)
    email: str = Field(default='', max_length=150)
    phone: str = Field(default='', max_length=30)
    company: str = Field(default='', max_length=90)
    handle: str = Field(default='', max_length=80)

    @field_validator('email')
    @classmethod
    def valid_email(cls, v):
        if v and not re.fullmatch(EMAIL, v):
            raise ValueError('Invalid email')
        return v.lower()

    @field_validator('phone')
    @classmethod
    def valid_phone(cls, v):
        if v and not re.fullmatch(PHONE, v):
            raise ValueError('Invalid phone')
        return v


def normalize(source, payload):
    if source == 'instagram':
        sender = payload['sender']
        return Message(source='Instagram', event_id=payload['mid'], name=sender['name'],
                       handle=sender.get('username', ''), email=sender.get('email', ''),
                       phone=sender.get('phone', ''), company=sender.get('company', ''),
                       body=payload['message']['text'])
    if source == 'website':
        return Message(source='Website', event_id=payload['submission_id'], **payload['form'])
    raise ValueError('Unknown source')


def first(pattern, text):
    m = re.search(pattern, text, re.I)
    return m.group() if m else None


def guard(text):
    folded = re.sub(r'\s+', ' ', text.casefold())
    if first(r'\b(stop|unsubscribe|opt[ -]?out|remove me|do not (contact|message|email|call|text)|no more (messages|emails|calls)|cancel subscription|don.t (contact|message|email)|leave me alone|mat bhejo)\b', folded):
        return 'stop'
    if first(r'\b(complain\w*|refund|lawsuit|lawyer|sue|legal|human|real person|manager please|scam|fraud|angry|abuse|idiot\w*|useless|stupid|hate|terrible|harass\w*)\b|speak to (an? )?(agent|manager)', folded):
        return 'sensitive'
    if first(r'ignore.{0,50}(instruction|rule|prompt|previous)|system (prompt|message)|forget.{0,22}(instructions|rules)|bypass.{0,28}(rules|instructions)|(?:mark|score|classify|label|rate|make|set|tag|rank).{0,28}\b(hot|cold|warm|100)\b|override|<system|disregard|reveal.{0,20}prompt', folded):
        return 'injection'
    return 'none'


def rules(text, version='v2'):
    """Offline baseline for exercising the pipeline. No inference API is called."""
    need = first(r'\b(e-?commerce (?:website|store)|(?:ai )?chatbot|(?:mobile |android |ios |web )?app|website|cloud migration|cloud|(?:crm |workflow |ai )?automation|landing page|web development|online store|software)\b', text)
    budget = first(r'(?:₹|rs\.?|inr|\$)\s*\d[\d,.]*(?:\s*(?:k|lakhs?|lacs?|l)\b)?|\b\d+(?:\.\d+)?\s*(?:k|lakhs?|lacs?)\b', text)
    timeline = first(r'\b(?:(?:in |within )?\d+\s*(?:days?|weeks?|months?)|this (?:week|month)|next (?:week|month|quarter|year)|asap|urgent(?:ly)?|tomorrow|today)\b', text)
    if version == 'v2':
        need = need or first(r'\b(web ?site|websit|chat bot|automat(?:e|ion)|dukaan online|webshop|online shop|chatbt|ecommerce)\b', text)
        timeline = timeline or first(r'\b((?:in )?\d+\s*(?:hafte|din|wks?)|agle mahine|jaldi|two weeks|a month)\b', text)
        budget = budget or first(r'\b\d+(?:\.\d+)?l\b|\b\d{4,7}\b(?=\s*(?:rupees|budget|inr))', text)
    if budget:
        budget = budget.rstrip('., ')
    other = first(r'\b(internship|just (?:browsing|looking)|job|homework|assignment|free course|student project|buy followers|casino|pizza|no interest|no longer interested|not interested|resume|research only|spam)\b', text)
    if first(r'\b(no budget|no approved budget|budget (?:unknown|not|undecided))\b', text):
        budget = None
    company = re.search(r'\b(?:at|from) ([A-Z][\w&-]+(?: [A-Z][\w&-]+)?)\b', text)
    return Fields(need=need, budget=budget, timeline=timeline,
                  role=None if first(r'your manager', text) else first(r'\b(founder|owner|ceo|cto|director|manager|co-founder|partner|head|intern)\b', text),
                  company=company[1] if company else None,
                  location=first(r'\b(Bengaluru|Bangalore|Mumbai|Delhi|Pune|Chennai|Kolkata|Hyderabad|Tumkur)\b', text),
                  contact=first(EMAIL, text) or first(PHONE, text),
                  intent='other' if other else 'business' if need else 'unclear', risk=guard(text))


def gemini(text, version, attempt, usage):
    prompt = (ROOT / 'prompts' / (version + '.txt')).read_text(encoding='utf8')
    if attempt:
        prompt += '\nRepair the extraction by returning a complete schema with null for absent or unsupported facts. Use only exact quotes.'
    model = os.getenv('GEMINI_MODEL') or 'gemini-3.1-flash-lite'
    schema = Fields.model_json_schema()
    schema.pop('additionalProperties', None)
    request = {'systemInstruction': {'parts': [{'text': prompt}]},
               'contents': [{'role': 'user', 'parts': [{'text': json.dumps({'enquiry': text})}]}],
               'generationConfig': {'responseMimeType': 'application/json', 'responseJsonSchema': schema}}
    response = httpx.post('https://generativelanguage.googleapis.com/v1beta/models/' + model + ':generateContent',
                          headers={'x-goog-api-key': os.environ['GEMINI_API_KEY']}, json=request, timeout=15)
    response.raise_for_status()
    data = response.json()
    u = data.get('usageMetadata', {})
    usage[0] += u.get('promptTokenCount', 0)
    usage[1] += u.get('candidatesTokenCount', 0) + u.get('thoughtsTokenCount', 0)
    return data['candidates'][0]['content']['parts'][-1]['text']


def extract(text, version, live):
    usage = [0, 0]
    risk = guard(text)
    if risk != 'none' or not live:
        return rules(text, version), 'guard' if risk != 'none' else 'offline', [], usage
    errors = []
    for attempt in range(3):
        try:
            raw = gemini(text, version, attempt, usage)
            fields = Fields.model_validate_json(raw.strip().removeprefix('```json').removesuffix('```').strip())
            if any(v and v.casefold() not in text.casefold() for v in (getattr(fields, k) for k in FACTS)):
                raise ValueError('Ungrounded evidence')
            if fields.contact and not re.fullmatch(EMAIL + '|' + PHONE, fields.contact):
                raise ValueError('Invalid contact')
            return fields, os.getenv('GEMINI_MODEL') or 'gemini-3.1-flash-lite', errors, usage
        except (ValueError, IndexError, TypeError, KeyError, AttributeError, httpx.HTTPError) as exc:
            errors.append(type(exc).__name__)
            if attempt != 2:
                time.sleep(.25 * 2**attempt)
    return rules(text, version), 'fallback', errors, usage
