"""Aggregate confirmed specification violations over all G3.1 pipeline instances.

Uses the retained hash-verified instance-analysis ledger for non-winning code,
plus the fresh winning-code checks. Counts a pipeline once if any evaluated
version/parameter assignment has a confirmed violation. Unresolved or missing
implementations are not treated as conforming; overall counts are lower bounds.
"""
import argparse
import ast
import collections
import csv
import hashlib
import itertools
import json
from pathlib import Path
import sys
import yaml

from check_winning_specifications import CONDITIONS, step_condition

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()

def inspect_record(row, spec, h, task):
    if row['audit_status'] != 'resolved':
        return 'undetermined', [row['audit_status']]
    recipe = json.loads(row['requested_steps'])
    structural = json.loads(row['structural_issues'] or '[]')
    parameters = json.loads(row['parameter_issues'] or '[]') + json.loads(row.get('parameter_scope_reviews') or '[]')
    selected = json.loads(row['selected_parameters'])
    planned = {h.CLASSES.get(s['candidate'], s['candidate']): s for s in recipe}
    actual = set(planned)
    for item in structural:
        if item['type'] == 'missing_declared_component': actual.discard(item['component'])
        if item['type'] == 'unlisted_component': actual.add(item['component'])
    allowed = {}
    for step, definition in spec['pipeline']['steps'].items():
        for item in definition['candidates']:
            candidate, attributes = (item,{}) if isinstance(item,str) else next(iter(item.items()))
            allowed[h.CLASSES[candidate]] = (step,candidate,(attributes or {}).get('params',{}))
    present = {(allowed[name][0],allowed[name][1]) for name in actual if name in allowed}
    steps = {s for s,_ in present}
    violations, unresolved = [], []
    for name in actual:
        if name not in allowed:
            violations.append('undeclared_component:'+name); continue
        for parameter, domain in allowed[name][2].items():
            key = h.ALIASES.get(parameter,parameter)
            findings = [f for f in parameters if f['component']==name and f['parameter']==key]
            if findings:
                observed = [f['observed'] for f in findings]
            elif name in planned and parameter in planned[name]['hyperparameters']:
                if row.get('unresolved_parameters'):
                    unresolved.append(name+'.'+key);continue
                owners = [s for s in recipe if parameter in s['hyperparameters']]
                # With one owner, no mismatch means the observed value equals the selected value.
                # With colliding names, the ledger checked the component's declared domain.
                observed = planned[name]['hyperparameters'][parameter] if len(owners)>1 else [selected.get(parameter)]
                if len(owners)>1 and any(not any(h.norm(v)==h.norm(d) for d in domain) for v in observed):
                    unresolved.append(name+'.'+key);continue
            else:
                unresolved.append(name+'.'+key);continue
            if any(not any(h.norm(value)==h.norm(d) for d in domain) for value in observed):
                violations.append('parameter_outside_specification:'+name+'.'+key)
    if task not in steps or ({'classification','regression'}-{task}) & steps:
        violations.append('task_mismatch')
    for step,item in spec['pipeline']['steps'].items():
        if item.get('mandatory',False) and step not in steps:
            violations.append('missing_mandatory_step:'+step)
    for rule in spec['constraints']:
        if step_condition(rule['if'],present):
            for key,prohibited in [('require',False),('forbid',True)]:
                for target in rule.get(key,[]):
                    occurs = target in steps if isinstance(target,str) else all((s,c) in present for s,c in target.items())
                    if occurs == prohibited:violations.append(key+'_violation:'+str(target))
    # Only use directly recorded order inversions. Additional ordering details
    # unavailable in the retained ledger stay outside the confirmed lower bound.
    for item in structural:
        if item['type']!='declared_order_violation':continue
        names=item['component'].split('>')
        if len(names)!=2 or any(n not in allowed for n in names):continue
        first,second=(allowed[n][0] for n in names)
        for order in spec['ordering']:
            pairs=list(itertools.combinations(order['sequence'],2)) if 'sequence' in order else [(order['before'],order['after'])]
            if (second,first) in pairs:violations.append('ordering_violation:'+first+'>'+second)
    return ('confirmed_violation' if violations else 'undetermined' if unresolved else 'no_detected_violation'), sorted(set(violations+unresolved))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--age-ml',default='../age-ml')
    parser.add_argument('--output',default='figures/campaign/pipeline-specification-checks.json')
    args=parser.parse_args();age=Path(args.age_ml).resolve()
    sys.dont_write_bytecode=True;sys.path.insert(0,str(age/'scripts'))
    import _compliance_checks as h
    csv.field_size_limit(10**9)
    paper=Path(__file__).resolve().parents[2]
    fresh=json.loads((paper/'figures/campaign/winning-specification-checks.json').read_text())
    winners={(r['condition'],r['dataset'],r['repetition'],str(r['pipeline_id']),r['candidate_key']):r for r in fresh['winners']}
    base=age/'experiments/results/gemini31-flash-lite-hamlet-cv-w8-storage'
    campaign=json.loads((base/'campaign.json').read_text())
    general=age/campaign['config']['specification']
    pipelines={};specifications={};identities={};tasks={}
    for condition,folder in CONDITIONS.items():
        for rep in range(1,6):
            run=base/folder/f'run-{rep}/ageml-evaluation-v3'
            for result in csv.DictReader((run/'results.csv').open()):
                ds=result['Dataset'];identity=result['Run Identity']
                identities[condition,ds,rep]=identity;tasks[condition,ds,rep]=result['Problem']
                path=base/'specifications/poor.yml' if condition=='poor' else base/f'specifications/specific/{ds}.yml' if condition=='specific' else general
                assert digest(path)==fresh['specification_hashes'][path.relative_to(age).as_posix()]
                specifications[condition,ds]=yaml.safe_load(path.read_text())
                root=run/'protocol'/ds/result['Resume Identity']
                matches=[p for p in root.rglob('selection.json') if json.loads(p.read_text()).get('run_identity')==identity]
                assert len(matches)==1
                for record in json.loads((matches[0].parent/'exploration_failures.json').read_text()):
                    key=(condition,ds,rep,str(record['pipeline_id']))
                    pipelines[key]={'condition':condition,'dataset':ds,'repetition':rep,'pipeline_id':key[-1],'candidate_records':0,'confirmed_records':0,'unresolved_records':0,'evidence':set()}
    table=age/'gpt-analysis/gemini31-compliance-r1-r5/tables/instance_audit.csv'
    coverage=json.loads((table.parents[1]/'coverage.json').read_text())
    for name in ['_compliance_checks.py','_compliance_static.py']:
        assert hashlib.sha256((age/'scripts'/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==coverage['audit_script_sha256'][name]
    inverse={v:k for k,v in CONDITIONS.items()};ignored=0;matched_winners=set()
    for row in csv.DictReader(table.open()):
        condition=inverse[row['condition']];ds=row['dataset'];rep=int(row['repetition'])
        if row['run_identity']!=identities[condition,ds,rep]:ignored+=1;continue
        key=(condition,ds,rep,row['pipeline_id']);assert key in pipelines,key
        outcome,issues=inspect_record(row,specifications[condition,ds],h,tasks[condition,ds,rep])
        winnerkey=(*key,row['candidate_key'])
        if winnerkey in winners:
            direct=winners[winnerkey]
            assert row['code_sha256']==direct['code_sha256']
            # Fresh returned-code inspection supersedes incomplete retained metadata.
            assert not (outcome=='confirmed_violation' and direct['outcome']=='no_detected_violation'),winnerkey
            outcome=direct['outcome'];matched_winners.add(winnerkey)
            issues=['fresh_winner:'+json.dumps(v,sort_keys=True) for v in direct['violations']] if outcome=='confirmed_violation' else list(direct['unresolved'])
        record=pipelines[key];record['candidate_records']+=1
        record['confirmed_records']+=outcome=='confirmed_violation'
        record['unresolved_records']+=outcome=='undetermined'
        if outcome=='confirmed_violation':record['evidence'].update(issues)
    assert len(matched_winners)==len(winners)
    summaries={}
    for condition in CONDITIONS:
        rows=[r for k,r in pipelines.items() if k[0]==condition]
        for r in rows:
            r['outcome']='confirmed_violation' if r['confirmed_records'] else 'undetermined' if not r['candidate_records'] or r['unresolved_records'] else 'no_detected_violation'
            r['evidence']=sorted(r['evidence'])
        counts=collections.Counter(r['outcome'] for r in rows)
        summaries[condition]=dict(total_pipelines=len(rows),confirmed_violating=counts['confirmed_violation'],unresolved=counts['undetermined'],no_detected_violation=counts['no_detected_violation'],candidate_records=sum(r['candidate_records'] for r in rows))
        print(condition,summaries[condition])
    report=dict(model='G3.1',definition='One pipeline instance per condition, dataset, repetition and planner pipeline ID. Confirmed if any evaluated code version or hyperparameter assignment has a confirmed specification violation. Overall counts are lower bounds; unparseable, unsupported or missing implementations are not called conforming.',evidence='Retained hash-verified AST-analysis ledger for non-winners, supplemented by fresh winning-code checks; no generated code is executed. Additional ordering details and unsupported constructs outside the ledger are not certified.',instance_analysis_sha256=digest(table),winning_checks_sha256=digest(paper/'figures/campaign/winning-specification-checks.json'),stale_identity_records_excluded=ignored,summary=summaries,pipelines=list(pipelines.values()))
    Path(args.output).write_text(json.dumps(report,indent=1,sort_keys=True),encoding='utf-8')

if __name__=='__main__':main()
