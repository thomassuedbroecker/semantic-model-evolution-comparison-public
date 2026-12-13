#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""One command, isolated clean/restart S0–S4 and auditable exits."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def start_mongo_ui(args, report):
    """Start the read-only mongo-express UI next to the retained regression stores.

    The UI is always started so it is available in this lab as in Labs 0–5; using it
    is optional. It is not an acceptance step: its result is recorded apart from
    `steps` and never changes the run's exit status.
    """
    command = [str(ROOT/'code/automations/mongo-ui.sh'), 'up', args.instance, str(args.port_offset)]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    report['mongo_ui'] = {'command': command, 'exit_status': result.returncode,
        'stdout': result.stdout, 'stderr': result.stderr, 'counts_toward_exit_status': False}
    print(result.stdout.strip().splitlines()[-1] if result.returncode == 0 and result.stdout.strip()
        else f'warning: mongo-express UI did not start: {result.stderr.strip()}', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--instance', required=True)
    parser.add_argument('--port-offset', type=int, required=True)
    parser.add_argument('--report-dir', type=Path, required=True)
    args = parser.parse_args()
    if not args.instance.startswith('regression') or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789-' for c in args.instance):
        parser.error('Use a regression-prefixed isolated instance')
    if not 0 <= args.port_offset <= 10000:
        parser.error('port-offset must be 0..10000')
    if args.report_dir.exists():
        parser.error('Report directory already exists; choose an unused path')
    args.report_dir.mkdir(parents=True)
    report = {'date': datetime.now(timezone.utc).date().isoformat(), 'observed_at_utc': datetime.now(timezone.utc).isoformat(),
        'command':' '.join(sys.argv), 'steps':[], 'human_review':'pending',
        'technical_acceptance':'not established until criterion audit; patch meaning pending',
        'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
            for base in ('code/applications','code/tests','data','code/automations')
            for p in (ROOT/base).rglob('*') if p.is_file() and not p.is_relative_to(ROOT/'data/evaluation') and '.runtime' not in p.parts and '__pycache__' not in p.parts
            and not p.name.startswith('.env')}}
    commands = [
        ('offline', [str(ROOT/'code/automations/test-offline.sh'), '--report', str(args.report_dir/'offline.json')]),
        ('backends', [str(ROOT/'code/automations/test-parity.sh'), '--regression', '--instance', args.instance,
            '--port-offset', str(args.port_offset), '--report', str(args.report_dir/'backends.json')]),
        ('audit', [sys.executable, str(ROOT/'code/automations/audit-regression.py'),
            '--run', str(args.report_dir/'backends.json'), '--report', str(args.report_dir/'audit.json')])]
    try:
        for name, command in commands:
            if name == 'audit' and report['steps'][-1]['exit_status'] != 0:
                report['steps'].append({'name':name, 'status':'not run', 'reason':'backend run failed'})
                continue
            result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
            (args.report_dir/(name+'.stdout.txt')).write_text(result.stdout)
            (args.report_dir/(name+'.stderr.txt')).write_text(result.stderr)
            report['steps'].append({'name':name, 'command':command, 'exit_status':result.returncode,
                'stdout':name+'.stdout.txt', 'stderr':name+'.stderr.txt'})
            print(f'{name}: exit {result.returncode}', flush=True)
            if name == 'backends':
                start_mongo_ui(args, report)
        report['exit_status'] = int(any(s.get('exit_status',1) != 0 for s in report['steps']))
    except Exception as error:
        report['exit_status'] = 1
        report['failure'] = type(error).__name__ + ': ' + str(error)
    finally:
        with (args.report_dir/'run.json').open('x') as stream:
            stream.write(json.dumps(report,indent=2)+'\n')
    return report['exit_status']


if __name__ == '__main__':
    raise SystemExit(main())
