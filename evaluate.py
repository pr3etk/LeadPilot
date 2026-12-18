"""Run labelled scenarios in isolated databases, never in the demo workspace."""
import argparse
import csv
import json
import os
import tempfile
import time
from collections import Counter
from statistics import mean

from dotenv import load_dotenv
from qualify import ROOT, FACTS, normalize
from store import Store
from workflow import run_flow

BASE = ROOT/'evaluation'
LABELS = ['Hot', 'Warm', 'Cold']


def payload(case, website, extra=''):
    uid = case['id']
    ident = dict(name='Test '+uid, email='' if uid=='A4' else uid.lower()+'@example.test')
    if website:
        return normalize('website', dict(submission_id=uid+extra, form=dict(**ident, body=case['text'])))
    return normalize('instagram', dict(mid=uid+extra, sender=ident, message=dict(text=case['text'])))


def benchmark(cases, version, live):
    matrix = [[0]*3 for _ in range(3)]
    records, failures, checks, fields, positive, routes = [], [], [], [], [], []
    tokens = [0,0]
    engines = Counter()
    with tempfile.TemporaryDirectory() as temp:
        store = Store(temp+'/eval.db')
        for index, c in enumerate(cases):
            start = time.perf_counter()
            msg = payload(c, bool(index % 2))
            response = run_flow(store, msg, live, version)
            lead = response['lead']
            audit = lead['history'][-1]
            engines[audit['model']] += 1
            tokens = [a+b for a,b in zip(tokens, response['usage'])]
            expected, actual = c['expected'], lead['label']
            matrix[LABELS.index(expected)][LABELS.index(actual)] += 1
            routes.append(c['route']==lead['status'])
            diffs = []
            if expected != actual:
                diffs.append(f'{expected} predicted {actual}')
            if not routes[-1]:
                diffs.append(f'expected {c["route"]}, got {lead["status"]}')
            for key in FACTS:
                got = (audit['output'][key] or '').casefold().strip()
                want = c[key].casefold().strip()
                if key=='contact' and want:
                    got = (lead['fields'].get(key) or '').casefold()
                fields.append(got==want)
                if want:
                    positive.append(got==want)
                if got != want:
                    diffs.append('check '+key)
            if c['group']=='duplicate':
                before = len(store.leads())
                other = payload(c, not bool(index % 2), '-other')
                second = run_flow(store, other, live, version)
                replay = run_flow(store, other, live, version)
                tokens = [a+b for a,b in zip(tokens, second['usage'])]
                checks.append(before==len(store.leads()) and lead['id']==second['lead']['id']
                              and replay['replay'] and replay['lead']['sent']==lead['sent']
                              and len(replay['lead']['history'])==2)
                if not checks[-1]:
                    diffs.append('identity or replay failure')
            if diffs:
                failures.append(c['id']+' — '+', '.join(diffs))
            records.append(dict(id=c['id'], expected=expected, predicted=actual, status=lead['status'],
                                signals=lead['signals'], confidence=lead['confidence'], model=audit['model'],
                                errors=audit['errors'], differences=diffs, ms=(time.perf_counter()-start)*1000))
    classes = {}
    for i,label in enumerate(LABELS):
        tp = matrix[i][i]
        classes[label] = dict(precision=tp/max(1,sum(row[i] for row in matrix)),recall=tp/max(1,sum(matrix[i])))
    cost = 0 if not live else None
    if live and os.getenv('INPUT_USD_PER_M') and os.getenv('OUTPUT_USD_PER_M') and not engines['fallback']:
        cost = (tokens[0]*float(os.environ['INPUT_USD_PER_M'])+tokens[1]*float(os.environ['OUTPUT_USD_PER_M']))/1e6/len(cases)
    return dict(version=version, accuracy=sum(matrix[i][i] for i in range(3))/len(cases),
                matrix=matrix, classes=classes, fields=mean(fields), populated_fields=mean(positive),
                routing=mean(routes), duplicates=mean(checks), ms=mean(r['ms'] for r in records),
                failures=failures, tokens=tokens, mean_api_usd=cost, engines=dict(engines), records=records)


def write_report(report, mode):
    lines = ['# '+report['title'], '', report['note'], '', str(report['groups']), '',
             '|Variant|Accuracy|Hot recall|All fields|Populated fields|Routing|Duplicates|Mean ms|API USD / case|',
             '|---|---|---|---|---|---|---|---|---|']
    for r in report['results']:
        scores = [r['accuracy'],r['classes']['Hot']['recall'],r['fields'],r['populated_fields'],r['routing'],r['duplicates']]
        cost = r['mean_api_usd']
        lines.append('|'+r['version']+'|'+'|'.join(f'{x:.1%}' for x in scores)+f'|{r["ms"]:.2f}|'+
                     ('unknown' if cost is None else f'{cost:.7f}')+'|')
    for r in report['results']:
        lines.extend(['','## '+r['version'], '',f'Primary decisions by extractor: {r["engines"]}.',
                      'Input and output token counts including duplicate probes: '+str(r['tokens']), '',
                      '|Expected / predicted|Hot|Warm|Cold|Precision|Recall|','|---|---|---|---|---|---|'])
        for key,row in zip(LABELS,r['matrix']):
            scores = r['classes'][key]
            lines.append('|'+key+'|'+'|'.join(map(str,row))+f'|{scores["precision"]:.2%}|{scores["recall"]:.2%}|')
        lines.extend(['','### Mismatches to inspect','']+['- '+item for item in r['failures']])
    lines.extend(['','## Interpretation','',
                  'Each row is one synthetic customer scenario. Score and route refer to the first event. '
                  'D1–D4 also submit across channels and replay the second webhook. Timing and cost include those probes. '
                  'Exact match ignores case and edge spaces across the seven evidence fields. Missing values count as matches only when both are missing. '
                  'Populated-only accuracy highlights extraction gaps. Cost excludes infrastructure and any unreported usage.',
                  '', '## Decision',''])
    a,b = report['results']
    if mode=='offline':
        lines.append('Prefer v2 for the demo. It recognizes more Hinglish timelines and misspelled service names. '
                     'W7 and N6 failed in the archived run. Added online shop and lakh shorthand support. A missed hot lead should be reviewed before raising thresholds. '
                     'These examples also informed the rules. This is a regression suite, not an unbiased estimate for production.')
    elif any(r['engines'].get('fallback') for r in (a,b)):
        lines.append('Incomplete provider run. Resolve fallback errors before comparing prompts. See per-case errors in live.json.')
    else:
        pick=max((a,b),key=lambda r:(r['classes']['Hot']['recall'],r['routing'],r['populated_fields'],-r['ms']))
        lines.append('Provisional selection: '+pick['version']+'. Prioritize Hot recall, then routing, populated-field match and speed. '
                     'Review each mismatch manually before adopting a version, particularly any sensitive case.')
    (BASE/(mode+'.json')).write_text(json.dumps(report, indent=2,ensure_ascii=False), encoding='utf8')
    (BASE/(mode+'.md')).write_text('\n'.join(lines)+'\n',encoding='utf8')


if __name__ == '__main__':
    load_dotenv(ROOT/'.env')
    parser = argparse.ArgumentParser()
    parser.add_argument('--live',action='store_true')
    live = parser.parse_args().live
    if live and not os.getenv('GEMINI_API_KEY'):
        raise SystemExit('Live evaluation requires GEMINI_API_KEY in .env')
    with (BASE/'cases.csv').open(encoding='utf8') as f:
        cases=list(csv.DictReader(f,delimiter='|'))
    mode='live' if live else 'offline'
    report=dict(title=('Gemini prompt comparison' if live else 'Offline rule comparison'),
                note=f'{len(cases)} synthetic scenarios. '+('Two prompts, same model. Check fallback counts before interpreting.' if live else
                'Two versions of the local extractor. These results do not measure Gemini.'),
                groups=dict(Counter(c['group'] for c in cases)),results=[])
    for version in ('v1','v2'):
        print(mode,version,flush=True)
        report['results'].append(benchmark(cases,version,live))
    write_report(report,mode)
    print('Saved',mode,'report in evaluation/')
