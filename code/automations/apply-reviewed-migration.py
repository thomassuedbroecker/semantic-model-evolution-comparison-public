#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Apply the exact approved project plan and capture native evidence.

Each backend commits independently; this is not a distributed transaction.
Preflight both stores before applying either. Failures retain per-backend progress.
"""
import argparse
from dataclasses import asdict, replace
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import traceback

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'code'),str(ROOT/'code/applications')]
from applications.neo4j.adapter import Neo4jAdapter
from applications.mongodb.adapter import MongoDBAdapter
from common.adapter import ReviewedMigration, UnknownState, StaleParent
from common.migration import ReviewRequired, verify_request
from common.model import Snapshot, canonical_json
from common.queries import UnsupportedQuery
from common.local_env import mongodb_user, passwords, pinned_image


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--instance',required=True)
    parser.add_argument('--port-offset',type=int,required=True)
    parser.add_argument('--plan-id',required=True)
    parser.add_argument('--review-record',default='rename-review')
    parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args()
    if not args.instance or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789-' for c in args.instance):
        parser.error('Invalid instance')
    if not 0<=args.port_offset<=10000:parser.error('Invalid port offset')
    if not args.plan_id.startswith('major-') or len(args.plan_id)!=70 or any(c not in '0123456789abcdef' for c in args.plan_id[6:]):
        parser.error('Invalid plan ID')
    path=ROOT/args.report
    if path.exists():parser.error('Report already exists; choose a new filename')
    def load(p):return json.loads((ROOT/p).read_text())
    plan=load('docs/migrations/'+args.plan_id+'.json')
    req=ReviewedMigration(plan['plan_id'],plan['expected_parent'],plan['target_ontology']['revision'],plan['transformation_revision'],args.review_record)
    parent=req.expected_parent
    state=plan['expected_manifest']['state_id']
    report={'date':datetime.now(timezone.utc).date().isoformat(),'observed_at_utc':datetime.now(timezone.utc).isoformat(),
        'command':'.venv/bin/python code/automations/apply-reviewed-migration.py '+' '.join(sys.argv[1:]),
        'instance':args.instance,'python':platform.python_version(),
        'drivers':{n:version(n) for n in ('neo4j','pytz','pymongo','dnspython')},
        'plan':plan,'review':None,'authorization':'actual user application approval; no synthetic review',
        'scope':'reviewed major migration, rollback, replay, historical reads and native parity',
        'not_executed':['full lab acceptance','performance benchmarks','human interpretation/publication review'],
        'backends':{},'comparisons':[],'lifecycle':[],
        'hashes':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
            for base in ('code/applications','code/tests','data','code/automations','docs/migrations')
            for p in (ROOT/base).rglob('*') if p.is_file() and not p.is_relative_to(ROOT/'data/evaluation') and '.runtime' not in p.parts
            and '__pycache__' not in p.parts and not p.name.startswith('.env')}}
    adapters={};credentials={}
    def equal(bucket,name,actual,expected):
        actual=json.loads(json.dumps(actual));expected=json.loads(json.dumps(expected))
        ok=canonical_json(actual)==canonical_json(expected)
        bucket.append({'name':name,'actual':actual,'expected':expected,'result':'PASS' if ok else 'FAIL'})
        if not ok:raise AssertionError(name)
    try:
        credentials=passwords()
        offset=args.port_offset
        env=dict(os.environ,NEO4J_PASSWORD=credentials['neo4j'],MONGODB_PASSWORD=credentials['mongodb'],MONGODB_USER=mongodb_user(),
            PARITY_INSTANCE=args.instance,PARITY_BOLT_PORT=str(37687+offset),PARITY_HTTP_PORT=str(37474+offset),PARITY_MONGODB_PORT=str(47017+offset))
        def lifecycle(action):
            r=subprocess.run([str(ROOT/'code/automations/containers.sh'),action,'parity'],env=env,text=True,capture_output=True)
            report['lifecycle'].append({'action':action,'exit_status':r.returncode,'stdout':r.stdout,'stderr':r.stderr})
            if r.returncode:raise RuntimeError('Container '+action+' failed: '+r.stderr)
        def connect(name):
            if name=='neo4j':return Neo4jAdapter(f'bolt://127.0.0.1:{37687+offset}','neo4j',credentials[name])
            return MongoDBAdapter(f'mongodb://localhost:{47017+offset}/?replicaSet=rs0',mongodb_user(),credentials[name])
        lifecycle('up')
        report['docker']=subprocess.check_output(['docker','version','--format','{{.Server.Version}}'],text=True).strip()
        report['compose']=subprocess.check_output(['docker','compose','version'],text=True).strip()
        snapshots={};old_parent=None
        for label,v in [('S0','1.0.0'),('S1','1.0.0'),('S2','1.0.1'),('S3','1.1.0'),('S4','2.0.0')]:
            snapshots[label]=Snapshot.build(load(f'data/ontologies/{v}.json'),load(f'data/states/{label}.json'),old_parent)
            old_parent=snapshots[label].manifest.state_id
        report['states']={s:asdict(snap.manifest) for s,snap in snapshots.items()}
        # Preflight both backends and resolve genuine project approval before writes.
        for name in ('neo4j','mongodb'):
            adapter=adapters[name]=connect(name)
            bucket=report['backends'][name]={'checks':[],'outputs':{},'status':'preflight'}
            checks=bucket['checks']
            active=adapter.active_state
            equal(checks,'active state is exact parent or exact replay result',active in (parent,state),True)
            source=adapter.snapshot(parent)
            review=verify_request(source,req,parent)
            report['review']=review
            if active==parent:equal(checks,'recomputed approved plan',adapter.plan_migration(plan['target_definition']),plan)
            bucket['before_inventory']=adapter.inventory()
            if name=='neo4j':bucket['server']=adapter._read(lambda tx:tx.run('CALL dbms.components() YIELD name,versions,edition RETURN name,versions,edition').data())
            else:
                info=adapter.client.server_info();bucket['server']={k:info[k] for k in ('version','gitVersion','modules')}
                hello=adapter.client.admin.command('hello');bucket['replica_set']={k:hello[k] for k in ('setName','hosts','primary','isWritablePrimary')}
            image='neo4j:5.26.0-community' if name=='neo4j' else 'mongo:8.0.17'
            bucket['image_digests']=json.loads(subprocess.check_output(['docker','image','inspect',pinned_image(image),'--format','{{json .RepoDigests}}'],text=True))
            for label in ('S3','S0','S2','S1'):
                sid=snapshots[label].manifest.state_id
                equal(checks,'preflight '+label+' export',adapter.export_state(sid),load(f'data/expected/{label}.json'))
                for q,oracle in load(f'data/expected/{label}-queries.json').items():
                    equal(checks,'preflight '+label+' native '+q,adapter.query(q,sid),oracle)
        for name,adapter in adapters.items():
            bucket=report['backends'][name];checks=bucket['checks']
            before=adapter.inventory()
            if adapter.active_state==parent:
                def fail(tx):
                    equal(checks,'staged complete S4 manifest',asdict(adapter._snapshot(tx,state).manifest),plan['expected_manifest'])
                    equal(checks,'staged active pointer',adapter._active(tx),state)
                    equal(checks,'staged native travel query',adapter._query(tx,'company_travel_destinations',state),load('data/expected/S4-queries.json')['company_travel_destinations'])
                    raise RuntimeError('Deliberate reviewed migration rollback probe')
                try:adapter.migrate(req,parent,_after_staged=fail)
                except RuntimeError as err:
                    if str(err)!='Deliberate reviewed migration rollback probe':raise
                else:raise AssertionError('Rollback probe did not fail')
                equal(checks,'rollback preserves full inventory',adapter.inventory(),before)
            equal(checks,'approved migration result',adapter.migrate(req,parent),state)
            bucket['status']='committed'
            after=adapter.inventory()
            for key,rows in before.items():
                if key=='active':continue
                remaining=[canonical_json(row) for row in after[key]]
                for row in rows:
                    encoded=canonical_json(row)
                    if encoded not in remaining:raise AssertionError('Changed historical '+key)
                    remaining.remove(encoded)
                equal(checks,'immutable prior '+key,len(after[key])-len(remaining),len(rows))
            saved=adapter.compatibility_report(state)
            equal(checks,'persisted actual approval',saved['review'],report['review'])
            equal(checks,'persisted plan binding',saved['plan_id'],req.plan_id)
            equal(checks,'persisted result binding',saved['resulting_state_id'],state)
            bucket['migration_report']=saved
            equal(checks,'exact replay result',adapter.migrate(req,parent),state)
            equal(checks,'replay creates no history',adapter.inventory(),after)
            for label,request_value,parent_value,error in (
                ('changed transformation',replace(req,transformation_revision='changed'),parent,ReviewRequired),
                ('stale expected parent',req,snapshots['S2'].manifest.state_id,StaleParent)):
                try:adapter.migrate(request_value,parent_value)
                except error:pass
                else:raise AssertionError(label+' did not reject')
                equal(checks,label+' leaves history unchanged',adapter.inventory(),after)
            bucket['after_inventory']=after
        def reads(phase):
            for name,adapter in adapters.items():
                bucket=report['backends'][name];checks=bucket['checks']
                for label in ('S3','S0','S4','S2','S1'):
                    sid=snapshots[label].manifest.state_id
                    exported=adapter.export_state(sid)
                    equal(checks,phase+' '+label+' exact export',exported,load(f'data/expected/{label}.json'))
                    equal(checks,phase+' '+label+' exact manifest',asdict(adapter.snapshot(sid).manifest),asdict(snapshots[label].manifest))
                    queries={}
                    for q,oracle in load(f'data/expected/{label}-queries.json').items():
                        queries[q]=adapter.query(q,sid)
                        equal(checks,phase+' '+label+' native '+q,queries[q],oracle)
                    unsupported='company_destinations' if label=='S4' else 'company_travel_destinations'
                    try:adapter.query(unsupported,sid)
                    except UnsupportedQuery:pass
                    else:raise AssertionError('Unsupported historical query accepted')
                    equal(checks,phase+' '+label+' ontology query mapping',adapter.active_state,state)
                    bucket['outputs'][label]={'export':exported,'queries':queries}
                for operation in (lambda:adapter.export_state('unknown-state'),lambda:adapter.query('company_services','unknown-state')):
                    try:operation()
                    except UnknownState:pass
                    else:raise AssertionError('Unknown state did not reject')
                equal(checks,phase+' all reads preserve exact inventory',adapter.inventory(),bucket['after_inventory'])
        reads('after application')
        for adapter in adapters.values():adapter.close()
        adapters={}
        lifecycle('restart')
        for name in ('neo4j','mongodb'):
            adapter=adapters[name]=connect(name);bucket=report['backends'][name]
            equal(bucket['checks'],'exact inventory after restart',adapter.inventory(),bucket['after_inventory'])
            equal(bucket['checks'],'replay after restart',adapter.migrate(req,parent),state)
        reads('after restart')
        for key in ('outputs','migration_report'):
            equal(report['comparisons'],'exact backend '+key,report['backends']['neo4j'][key],report['backends']['mongodb'][key])
        for bucket in report['backends'].values():bucket['status']='verified';bucket['exit_status']=0
        report['exit_status']=0
    except Exception:
        report['exit_status']=1;report['failure']=traceback.format_exc()
        for value in credentials.values():report['failure']=report['failure'].replace(value,'[REDACTED]')
        print(report['failure'],file=sys.stderr)
    finally:
        for adapter in adapters.values():adapter.close()
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'backend_checks':{k:len(v['checks']) for k,v in report['backends'].items()},'comparisons':len(report['comparisons']),'exit_status':report['exit_status'],'report':str(args.report)}))
    return report['exit_status']

if __name__=='__main__':raise SystemExit(main())
