#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Capture sequential tutorial commands, expected failures and history."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--instance', required=True)
    parser.add_argument('--port-offset', required=True, type=int)
    parser.add_argument('--report-dir', required=True, type=Path)
    args = parser.parse_args()
    if args.report_dir.exists():
        parser.error('Choose a fresh report directory')
    args.report_dir.mkdir(parents=True)
    records = []
    def run(name, action, *options, expected=0):
        command = [sys.executable, str(ROOT/'code/automations/learning-runner.py'), action,
            '--instance', args.instance, '--port-offset', str(args.port_offset), '--report',
            str(args.report_dir/(name+'.json')), *options]
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
        (args.report_dir/(name+'.stdout.txt')).write_text(result.stdout)
        (args.report_dir/(name+'.stderr.txt')).write_text(result.stderr)
        record = {'name': name, 'command': command, 'expected_exit': expected, 'exit_status': result.returncode}
        records.append(record)
        print(name, 'exit', result.returncode, flush=True)
        if result.returncode != expected:
            raise AssertionError(name+' unexpected exit')
        return json.loads((args.report_dir/(name+'.json')).read_text())
    try:
        run('start', 'start')
        for i in range(5):
            label = f'S{i}'
            parent = 'S-empty' if i == 0 else f'S{i-1}'
            if i == 4:
                run('plan', 'plan')
            run(label, 'commit', '--state', label, '--expected-parent', parent)
            if i == 1:
                before = run('S1-replay', 'commit', '--state', 'S1', '--expected-parent', 'S1')
                run('stale-parent', 'commit', '--state', 'S2', '--expected-parent', 'S0', expected=1)
                after = run('after-stale', 'inspect', '--state', 'S1')
                for name in ('neo4j', 'mongodb'):
                    assert before['backends'][name]['inventory_sha256'] == after['backends'][name]['inventory_sha256']
        run('S4-replay', 'commit', '--state', 'S4', '--expected-parent', 'S3')
        run('restart', 'restart')
        previous = None
        for label in ('S4', 'S1', 'S0', 'S3', 'S2', 'S4'):
            result = run('read-'+label+('-again' if previous and label == 'S4' else ''), 'inspect', '--state', label)
            if previous:
                for name in ('neo4j', 'mongodb'):
                    assert previous['backends'][name]['inventory_sha256'] == result['backends'][name]['inventory_sha256']
            previous = result
        run('single-query', 'inspect', '--state', 'S0', '--query', 'company_destinations')
        run('unsupported-query', 'inspect', '--state', 'S4', '--query', 'company_destinations', expected=1)
        run('unknown-state', 'inspect', '--state', 'unknown-state', expected=1)
        final = run('after-failures', 'inspect', '--state', 'S4')
        for name in ('neo4j', 'mongodb'):
            assert previous['backends'][name]['inventory_sha256'] == final['backends'][name]['inventory_sha256']
        exit_status = 0
    except Exception as error:
        records.append({'failure': type(error).__name__+': '+str(error)})
        exit_status = 1
    (args.report_dir/'commands.json').write_text(json.dumps({'exit_status': exit_status, 'steps': records,
        'limits': 'Sequential per-store commits; no cross-store atomicity. Full regression is separate.'}, indent=2)+'\n')
    return exit_status


if __name__ == '__main__':
    raise SystemExit(main())
