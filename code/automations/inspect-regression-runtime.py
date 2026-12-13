#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Read exact runtime image identities and pinned server notices."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--instance',required=True)
    p.add_argument('--report',type=Path,required=True)
    args=p.parse_args()
    if args.report.exists():p.error('Report exists')
    if not args.instance.startswith('regression') or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789-' for c in args.instance):p.error('Invalid instance')
    report={'date':datetime.now(timezone.utc).date().isoformat(),'command':' '.join(sys.argv),'checks':[], 'commands':[],
        'human_review':'pending','full_image_sbom':'not generated','license_scan':'not run'}
    pins={}
    for line in (ROOT/'code/automations/compose.yaml').read_text().splitlines():
        if line.strip().startswith('image:'):
            pin=line.split('image:',1)[1].strip()
            pins['neo4j' if pin.startswith('neo4j:') else 'mongodb']=pin
    def run(command):
        r=subprocess.run(command,capture_output=True)
        report['commands'].append({'command':command,'exit_status':r.returncode,
            'stdout_sha256':hashlib.sha256(r.stdout).hexdigest(),'stderr':r.stderr.decode()})
        if r.returncode:raise RuntimeError('Read-only image command failed')
        return r.stdout
    def equal(name,actual,expected):
        ok=actual==expected
        report['checks'].append({'name':name,'actual':actual,'expected':expected,'result':'PASS' if ok else 'FAIL'})
        if not ok:raise AssertionError(name)
    try:
        for name,pin in pins.items():
            container=f'semantic-evolution-parity-{args.instance}-{name}-1'
            actual=json.loads(run(['docker','inspect',container,'--format','{"pin":{{json .Config.Image}},"image_id":{{json .Image}}}']))
            equal(name+' container exact Compose pin',actual['pin'],pin)
            image_id=run(['docker','image','inspect',pin,'--format','{{.Id}}']).decode().strip()
            equal(name+' container exact local image content',actual['image_id'],image_id)
        notices={'neo4j':[(f'/var/lib/neo4j/{name}',f'third_party/neo4j-5.26.0-community/{name}') for name in ('LICENSE.txt','LICENSES.txt','NOTICE.txt')],
            'mongodb':[('/usr/share/doc/mongodb-org-server/copyright','third_party/mongodb-8.0.17/copyright')]}
        for name,paths in notices.items():
            for source,retained in paths:
                contents=run(['docker','run','--rm','--entrypoint','cat',pins[name],source])
                equal('pinned image notice matches '+retained,hashlib.sha256(contents).hexdigest(),hashlib.sha256((ROOT/retained).read_bytes()).hexdigest())
        report['exit_status']=0
    except Exception as error:
        report['exit_status']=1;report['failure']=type(error).__name__+': '+str(error)
    with args.report.open('x') as stream:stream.write(json.dumps(report,indent=2)+'\n')
    print(f"Runtime notice/identity checks: {len(report['checks'])}; exit {report['exit_status']}")
    return report['exit_status']


if __name__=='__main__':raise SystemExit(main())
