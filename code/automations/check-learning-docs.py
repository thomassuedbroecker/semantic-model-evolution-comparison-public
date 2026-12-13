#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Local checks: links, syntax, lab structure, recorded states, oracles and pins."""
from pathlib import Path
import ast,json,re,subprocess,hashlib,sys
from datetime import datetime, timezone
R=Path(__file__).resolve().parents[2]; checks=[]
def check(name, condition, actual=None):
 checks.append({'name':name,'result':'PASS' if condition else 'FAIL','actual':actual})
def linkcheck(p):
 text=p.read_text()
 # Markdown links, not code identifiers; ignore fragments and web URLs.
 for target in re.findall(r'(?<!!)\[[^\]\n]+\]\(([^)]+)\)',text):
  target=target.strip('<>').split('#')[0]
  if not target or re.match(r'[a-zA-Z]+:',target):continue
  check(str(p.relative_to(R))+' link '+target,(p.parent/target).exists())
for p in (R/'code').rglob('*.py'):
 if '.runtime' not in p.parts:
  try: ast.parse(p.read_text()); check('Python syntax '+str(p.relative_to(R)),True)
  except SyntaxError as e:check('Python syntax '+str(p),False,str(e))
for p in (R/'code/automations').glob('*.sh'):
 r=subprocess.run(['sh','-n',str(p)],capture_output=True,text=True);check('shell syntax '+p.name,r.returncode==0,r.stderr)
for p in sorted(R.rglob('*.md')):
 if any(part in ('.github','.venv','.runtime','third_party','.git') for part in p.relative_to(R).parts): continue
 linkcheck(p)
 check(str(p.relative_to(R))+' balanced fences',p.read_text().count('```')%2==0)
 for i,(lang,body) in enumerate(re.findall(r'```([^\n]*)\n(.*?)```',p.read_text(),re.S)):
  if lang=='python':
   try:ast.parse(body);check(p.name+' Python example '+str(i),True)
   except SyntaxError as e:check(p.name+' Python example '+str(i),False,str(e))
  if lang=='sh':
   r=subprocess.run(['sh','-n'],input=body,capture_output=True,text=True);check(p.name+' shell example '+str(i),r.returncode==0,r.stderr)
# README.md is the central navigation: it must link every Markdown file.
readme_links={(R/t.strip('<>').split('#')[0]).resolve() for t in re.findall(r'(?<!!)\[[^\]\n]+\]\(([^)]+)\)',(R/'README.md').read_text())}
for p in sorted(R.rglob('*.md')):
 if p.name=='README.md' and p.parent==R: continue
 if any(part in ('.github','.venv','.runtime','.git') for part in p.relative_to(R).parts): continue
 check('README navigation lists '+str(p.relative_to(R)),p.resolve() in readme_links)
for p in (R/'docs/labs').glob('[0-6][0-9]-*.md'):
 for i in range(1,10):check(p.name+' element '+str(i),f'## {i}. ' in p.read_text())
 check(p.name+' two exercises', 'Exercise A' in p.read_text() and 'Exercise B' in p.read_text())
# Reference run for the current code: graph-model01 (typed Neo4j property graph).
# Its states and outputs equal those of the earlier final01 run.
b=json.loads((R/'data/evaluation/result/graph-model01/backends.json').read_text())
ledger=json.loads((R/'data/expected/state-identities.json').read_text())
check('ledger equals both observed manifests',ledger['states']==b['backends']['neo4j']['states']==b['backends']['mongodb']['states'])
for label,manifest in ledger['states'].items():
 expected=json.loads((R/f'data/expected/{label}.json').read_text())
 expectedq=json.loads((R/f'data/expected/{label}-queries.json').read_text())
 for name in ('neo4j','mongodb'):
  # assert the report actually has matching per-state export/query evidence
  observed=b['backends'][name]['outputs'][label]
  check(name+' '+label+' actual export',observed.get('export')==expected)
  for query,rows in expectedq.items():
   check(name+' '+label+' actual '+query, observed.get('queries',{}).get(query)==rows)
 for key in ('entities','relationships'):
  check(label+' '+key+' membership count',sum(x[0]==key for x in manifest['members'])==len(expected['data'][key]))
# The current reference run executed the present shared model, adapters, fixtures
# and Compose file; their bytes must still match the hashes it recorded.
for name,sha in b['hashes'].items():
 if (name.startswith(('code/applications/','data/')) and not name.endswith('.md')) or name.endswith('compose.yaml'):
  check('preserved semantic/pin source '+name,hashlib.sha256((R/name).read_bytes()).hexdigest()==sha)
for folder in ('code','docs','docs/labs','data','data/evaluation','data/evaluation/result'):
 check('requested layout '+folder,(R/folder).is_dir())
# The labs are plain learning documentation: no requirement/acceptance/decision IDs.
for p in sorted(R.rglob('*.md')):
 if any(part in ('.github','.venv','.runtime','third_party','.git') for part in p.relative_to(R).parts): continue
 found=sorted(set(re.findall(r'\b(?:REQ|AT|DEC)-\d{3}',p.read_text())))
 check(str(p.relative_to(R))+' free of requirement IDs',not found,found or None)
for name,sha in b['project_review_artifact_hashes'].items():
 check('unchanged concrete review '+name,hashlib.sha256((R/name).read_bytes()).hexdigest()==sha)
for filename in ('requirements-neo4j.txt','requirements-mongodb.txt'):
 for line in (R/'code'/filename).read_text().splitlines():
  if line and not line.startswith('#'):
   package,pin=line.split('==')
   check('unchanged selected driver pin '+package,b['drivers'][package]==pin)
report={'date':datetime.now(timezone.utc).date().isoformat(),'checks':checks,'passed':sum(x['result']=='PASS' for x in checks),'failed':sum(x['result']=='FAIL' for x in checks)}
path=Path(sys.argv[1])
if path.exists(): raise SystemExit('Choose a fresh report filename')
path.parent.mkdir(parents=True,exist_ok=True)
path.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='checks'}))
for c in checks:
 if c['result']=='FAIL':print(c)
sys.exit(bool(report['failed']))
