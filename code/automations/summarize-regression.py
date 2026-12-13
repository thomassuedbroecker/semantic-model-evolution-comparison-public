#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Print a readable regression report and store comparison for one report folder.

Read-only: it only reads run.json, backends.json and audit.json from the folder
and the expected results under data/expected/. It never writes and never starts
containers. Exit 0 when every part of the run passed, 1 otherwise.
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKENDS = ('neo4j', 'mongodb')
STATES = ('S0', 'S1', 'S2', 'S3', 'S4')
# Check groups, tried in this order; the first matching keyword decides.
GROUPS = (
    ('Rejections leave history unchanged', ('rejected', 'invalid', 'stale', 'tampered', 'mismatch',
        'blocked', 'unchanged complete inventory', 'unchanged history', 'cannot', 'unsupported',
        'unknown', 'rollback', 'forged', 'traversal', 'arbitrary', 'counterexample')),
    ('Restart and historical reads', ('restart', 'historical', 'immutable', 'no future')),
    ('Correct answers (exports and queries)', ('export', 'native', 'query', 'oracle')),
    ('Commits, versions and replay', ('',)),
)


def load(path):
    return json.loads(path.read_text()) if path.exists() else None


def group_of(name):
    lowered = name.lower()
    return next(title for title, words in GROUPS if any(w in lowered for w in words))


def mark(value):
    return {True: 'yes', False: 'NO', None: '–'}[value]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('report_dir', type=Path)
    args = parser.parse_args()
    run, backends, audit = (load(args.report_dir / name) for name in ('run.json', 'backends.json', 'audit.json'))
    if run is None and backends is None:
        parser.error('No run.json or backends.json in ' + str(args.report_dir))
    ok = True

    print(f'# Regression report: {args.report_dir}\n')
    print('## 1. Run steps\n')
    print('| Step | Exit | Meaning |\n| --- | --- | --- |')
    meaning = {'offline': 'shared rules without databases', 'backends': 'S0–S4 on fresh Neo4j and MongoDB',
               'audit': 'native probes, input hashes, notices'}
    if run is None:
        print('| – | – | no run.json in this folder; only the backend report is summarized |')
    for step in (run or {}).get('steps', []):
        status = step.get('exit_status', step.get('status'))
        ok &= status == 0
        print(f"| {step['name']} | {status} | {meaning.get(step['name'], '')} |")
    if run and not any(s['name'] == 'audit' for s in run.get('steps', [])):
        print('| audit | not run | skipped because an earlier step failed |')
        ok = False

    results = (backends or {}).get('backends', {})
    print('\n## 2. Checks per store\n')
    print('| Group | ' + ' | '.join(BACKENDS) + ' |\n| --- | --- | --- |')
    counts = {b: {} for b in BACKENDS}
    for b in BACKENDS:
        for check in results.get(b, {}).get('checks', []):
            passed, total = counts[b].get(group_of(check['name']), (0, 0))
            counts[b][group_of(check['name'])] = (passed + (check['result'] == 'PASS'), total + 1)
    for title, _ in GROUPS:
        cells = [f'{p}/{t}' if (p, t) != (0, 0) else '–' for p, t in (counts[b].get(title, (0, 0)) for b in BACKENDS)]
        print(f'| {title} | ' + ' | '.join(cells) + ' |')
    totals = []
    for b in BACKENDS:
        passed = sum(p for p, _ in counts[b].values())
        total = sum(t for _, t in counts[b].values())
        totals.append(f'**{passed}/{total}**' if b in results else '**did not run**')
        ok &= b in results and passed == total
    print('| **All checks** | ' + ' | '.join(totals) + ' |')

    print('\n## 3. Comparison per state\n')
    print('Each store is compared with the hand-written expected result and with the other store.\n')
    print('| State | Neo4j export = expected | MongoDB export = expected | Neo4j queries = expected '
          '| MongoDB queries = expected | Same state identity in both |')
    print('| --- | --- | --- | --- | --- | --- |')
    for label in STATES:
        expected = load(ROOT / f'data/expected/{label}.json')
        expected_rows = load(ROOT / f'data/expected/{label}-queries.json') or {}
        cells = []
        for b in BACKENDS:
            out = results.get(b, {}).get('outputs', {}).get(label)
            cells.append(None if out is None else out.get('export') == expected)
        for b in BACKENDS:
            out = results.get(b, {}).get('outputs', {}).get(label)
            if out is None:
                cells.append('–')
            else:
                hits = sum(out.get('queries', {}).get(q) == rows for q, rows in expected_rows.items())
                cells.append(f'{hits}/{len(expected_rows)}')
        ids = [results.get(b, {}).get('states', {}).get(label) for b in BACKENDS]
        cells.append(None if None in ids else ids[0] == ids[1])
        ok &= all(c is True or (isinstance(c, str) and c.split('/')[0] == c.split('/')[-1]) for c in cells)
        print(f'| {label} | ' + ' | '.join(c if isinstance(c, str) else mark(c) for c in cells) + ' |')

    print('\n## 4. Whole-store comparison\n')
    print('| Comparison | Result |\n| --- | --- |')
    top = (backends or {}).get('checks', [])
    for check in top:
        ok &= check['result'] == 'PASS'
        print(f"| {check['name']} | {check['result']} |")
    if not top:
        print('| states, outputs, migration plan | not compared: both stores must finish first |')
        ok = False

    print('\n## 5. Can the check fail?\n')
    probes = [(b, (audit or {}).get('backends', {}).get(b, {}).get('mismatch_probe')) for b in BACKENDS]
    if not any(p for _, p in probes):
        print('Not shown: the audit step did not run.')
        ok = False
    for b, probe in probes:
        if probe:
            out = json.loads(probe['stdout'])
            print(f"- {b}: actual {out['actual']} vs deliberately wrong {out['expected']} → {out['result']}")

    print('\n## 6. First failure\n')
    failure = (backends or {}).get('failure')
    first = next(((b, c['name']) for b in BACKENDS for c in results.get(b, {}).get('checks', [])
                  if c['result'] != 'PASS'), None)
    if failure:
        print('The backend run stopped: ' + failure.strip().splitlines()[-1])
    elif first:
        print(f'{first[0]}: {first[1]}')
    else:
        print('None.')

    print('\n## 7. Verdict\n')
    print('PASS: both stores match the expected results and each other on S0–S4.' if ok else
          'FAIL: see the first failure; parts marked – or "did not run" were not tested.')
    print('This covers the curated scenario only. It says nothing about speed, scale or cost, '
          'and it is not a human review.')
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
