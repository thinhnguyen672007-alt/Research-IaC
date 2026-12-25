#!/usr/bin/env python3
"""v1.1: rerun OPA AST, retain v1.0 source units, derive labels from bounded provenance rules."""
import argparse
import csv
import hashlib
import importlib.util
import json
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

# Abstract provenance, not a complete Rego semantic interpreter.
UNKNOWN, COLLECTION, RESOURCE, INDEX, ATTRIBUTE, REFERENCE = 'UNKNOWN','RESOURCE_COLLECTION','RESOURCE_OBJECT','RESOURCE_INDEX','ATTRIBUTE','REFERENCE'
DOMAIN_VALIDATORS={'net.cidr_is_valid'}  # Only the operationally ratified example in v1.1.
ATTR={'expressions','values','change','after','before','provisioners','constant_value','tags','address','name','type'}
REF={'references','depends_on'}
BASE=None


def read_csv(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))


def write_csv(path,rows,columns=None):
    with path.open('x',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=columns or list(rows[0]));writer.writeheader();writer.writerows(rows)


def var(node):
    return node.get('value') if isinstance(node,dict) and node.get('type')=='var' else None


def root_collection(parts):
    # Match concrete Terraform plan/config paths, not variables whose names merely resemble resources.
    names=tuple(p.get('value') for p in parts)
    for prefix in (('input','configuration','root_module','resources'),('input','planned_values','root_module','resources'),('input','resource_changes')):
        if names[:len(prefix)]==prefix:return len(prefix)
    return 0


def step(kind,parts):
    for part in parts:
        name=part.get('value'); typ=part.get('type')
        if typ=='string' and name in REF:kind=REFERENCE
        elif kind==COLLECTION:kind=RESOURCE # index into a resource collection
        elif kind==RESOURCE:kind=ATTRIBUTE # field of selected resource
        elif kind==ATTRIBUTE:kind=ATTRIBUTE
        elif kind==REFERENCE:kind=REFERENCE
        elif typ=='string' and name in ATTR:kind=ATTRIBUTE
        else:kind=UNKNOWN
    return kind


def infer(node,env):
    if not isinstance(node,dict):return UNKNOWN
    typ=node.get('type'); value=node.get('value')
    if typ=='var':return env.get(value,UNKNOWN)
    if typ=='ref' and isinstance(value,list) and value:
        prefix=root_collection(value)
        if prefix:return step(COLLECTION,value[prefix:])
        return step(env.get(value[0].get('value'),UNKNOWN),value[1:])
    if typ in ('arraycomprehension','setcomprehension') and isinstance(value,dict):
        inner=dict(env)
        for e in value.get('body',[]):bind(e,inner)
        k=infer(value.get('term'),inner)
        return COLLECTION if k in (RESOURCE,INDEX) else k if k in (ATTRIBUTE,REFERENCE) else UNKNOWN
    if typ=='array' and isinstance(value,list):
        kinds={infer(x,env) for x in value}
        return kinds.pop() if len(kinds)==1 else UNKNOWN
    if typ=='call' and value and BASE.op_name(value[0])=='sprintf' and len(value)==3:
        # Formatting an attribute-derived input retains attribute lineage, not its type.
        k=infer(value[2],env)
        return ATTRIBUTE if k==ATTRIBUTE else UNKNOWN
    return UNKNOWN


def bind(e,env):
    terms=e.get('terms')
    if isinstance(terms,dict) and 'symbols' in terms:
        for symbol in terms['symbols']:
            if var(symbol):env[var(symbol)]=UNKNOWN;continue
            value=symbol.get('value',[]) if isinstance(symbol,dict) else []
            if symbol.get('type')=='call' and len(value)>=3 and BASE.op_name(value[0]) in BASE.MEMBER:
                k=infer(value[-1],env)
                name=var(value[-2])
                if name:env[name]=RESOURCE if k==COLLECTION else k if k in (ATTRIBUTE,REFERENCE) else UNKNOWN
                if len(value)==4 and var(value[1]):env[var(value[1])]=INDEX if k==COLLECTION else UNKNOWN
        return
    op,args=BASE.body_operator(e)
    if op not in ('assign','eq') or len(args)!=2 or not var(args[0]) or e.get('negated'):return
    left,right=args; name=var(left)
    if op=='eq' and env.get(name,UNKNOWN)!=UNKNOWN:return
    # An index variable used to select a concrete resource is a resource index.
    if right.get('type')=='ref' and isinstance(right.get('value'),list):
        parts=right['value']; prefix=root_collection(parts)
        idx=prefix if prefix else 1 if parts and env.get(parts[0].get('value'))==COLLECTION else 0
        if idx and len(parts)==idx+1 and var(parts[idx]):env[var(parts[idx])]=INDEX
    env[name]=infer(right,env)


def iter_branches(ast):
    counts=Counter()
    for rule in ast.get('rules',[]):
        if rule.get('default'):continue
        name=BASE.head_name(rule); r=rule
        while isinstance(r,dict):
            counts[name]+=1;yield name,counts[name],r
            r=r.get('else')


def visit_body(body,env,callback):
    local=dict(env)
    for e in body:
        if not isinstance(e,dict):continue
        callback(e,dict(local))
        terms=e.get('terms')
        nested_env=dict(local)
        if isinstance(terms,dict) and 'domain' in terms and 'body' in terms:
            k=infer(terms['domain'],local); val=var(terms.get('value')); key=var(terms.get('key'))
            if val:nested_env[val]=RESOURCE if k==COLLECTION else k if k in (ATTRIBUTE,REFERENCE) else UNKNOWN
            if key:nested_env[key]=INDEX if k==COLLECTION else UNKNOWN
        for child in BASE.nested_bodies(terms):visit_body(child,nested_env,callback)
        bind(e,local)
    return local


def infer_rule_collections(branches):
    kinds=defaultdict(list)
    for name,_,r in branches:
        head=r.get('head',{});key=head.get('key');ref=head.get('ref',[])
        # Rego v1 partial-object heads such as valid_instances[instance] if {...}
        # parse as a root plus a variable key. A count of this object counts keys.
        if len(ref)==2 and var(ref[0]) and var(ref[1])==var(key) and head.get('value',{}).get('type')=='boolean' and head['value']['value'] is True:
            name=var(ref[0])
        if not var(key):
            kinds[name].append(UNKNOWN);continue
        env=visit_body(r.get('body',[]),{},lambda e,v:None)
        kinds[name].append(infer(key,env))
    return {n:COLLECTION for n,v in kinds.items() if v and all(k==RESOURCE for k in v)}


def infer_parameters(branches,globals_):
    signatures={}
    for name,_,r in branches:
        names=[var(a) for a in r.get('head',{}).get('args',[])]
        if names and all(names):signatures[name]=len(names)
    params={}
    # Iterative conservative union of observed call-site provenance; unknown or conflicting sites stay UNKNOWN.
    for _ in range(8):
        calls=defaultdict(list)
        for name,_,r in branches:
            env=dict(globals_); formal=r.get('head',{}).get('args',[])
            env.update({var(a):k for a,k in zip(formal,params.get(name,[])) if var(a)})
            def record(e,local):
                op,args=BASE.body_operator(e)
                if op in signatures and len(args)==signatures[op]:calls[op].append([infer(a,local) for a in args])
                for n in BASE.nodes_without_nested_bodies(e.get('terms')):
                    if n.get('type')=='call' and n.get('value'):
                        op=BASE.op_name(n['value'][0]);args=n['value'][1:]
                        if op in signatures and len(args)==signatures[op]:calls[op].append([infer(a,local) for a in args])
            visit_body(r.get('body',[]),env,record)
        new={n:[col[0] if len(set(col))==1 else UNKNOWN for col in zip(*v)] for n,v in calls.items() if v}
        if new==params:return new
        params=new
    return params


def refine(r,e,env,undefined):
    t,m=r['target'],r['mechanism']; op,args=BASE.body_operator(e); neg=bool(e.get('negated'))
    terms=e.get('terms'); role='PREDICATE'; action='BASELINE_RETAINED'; reason='v1.0 AST primary rules retained'
    kinds=[infer(a,env) for a in args]
    if isinstance(terms,dict) and 'domain' in terms and 'body' in terms:
        role='QUANTIFIER_WRAPPER'; t,m='T0','M0';action='STRUCTURE_RETAINED';reason='Outer universal quantifier; nested predicates retained separately'
    elif m=='M6' and op in BASE.AGG:
        role='UNBOUNDED_AGGREGATE'; t='T0';action='STRUCTURE_RETAINED';reason='Aggregate without explicit cardinality comparison'
    elif r['compile_status']=='CHECK_ERROR' and op in undefined:
        role='UNDEFINED_HELPER';t,m='T0','M0';action='STRUCTURE_RETAINED';reason='Undefined helper confirmed by static compiler error'
    elif len(args)==2 and (op=='neq' and not neg or neg and op in ('eq','equal')) and kinds==[RESOURCE,RESOURCE]:
        t,m='T5','M7' if neg else 'M2';action='V11_RESOURCE_DISTINCTNESS';reason='Both operands resolve to complete resource objects'
    elif not neg and op in DOMAIN_VALIDATORS:
        m='M10';t='T2' if kinds==[ATTRIBUTE] else t;action='V11_DOMAIN_VALIDATION';reason='Dedicated CIDR-validity predicate'
    elif t=='T0' or m=='M0':
        if m=='M6' and op in BASE.COMP:
            count_kinds=[infer(n['value'][1],env) for n in BASE.nodes_without_nested_bodies(args) if n.get('type')=='call' and len(n.get('value',[]))==2 and BASE.op_name(n['value'][0])=='count']
            if count_kinds and all(k==COLLECTION for k in count_kinds):t='T3';action='AST_PROVENANCE_COUNT';reason='Count over traced resource collection or resource indices'
            elif count_kinds and all(k==ATTRIBUTE for k in count_kinds):t='T2';action='AST_PROVENANCE_COUNT';reason='Count over nested attribute/configuration collection'
        elif op in BASE.COMP and any(k==REFERENCE for k in kinds):
            t='T4';m='M7' if neg else 'M5' if not any(a.get('type')=='null' for a in args) else 'M1';action='AST_PROVENANCE_REFERENCE';reason='Operand traced to explicit reference metadata'
        elif m in ('M2','M3','M7') and any(k==ATTRIBUTE for k in kinds) and not any(k in (RESOURCE,COLLECTION,REFERENCE) for k in kinds):
            t='T2';action='AST_PROVENANCE_ATTRIBUTE';reason='Operand or helper parameter traced to resource attribute/configuration'
    out=dict(r)
    out.update(target=t,mechanism=m,label_status='NEEDS_REVIEW' if t=='T0' or m=='M0' else 'AUTO_DRAFT',unit_role=role,
               v1_0_auto_target=r['target'],v1_0_auto_mechanism=r['mechanism'],v1_1_rule=action,v1_1_reason=reason)
    return out


def main():
    global BASE
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',type=Path,default=Path('.'));p.add_argument('--output-dir',type=Path);args=p.parse_args()
    root=args.repo.resolve();results=root/'audit/results';policy_dir=root/'audit/policies';out=(args.output_dir or results/'auto_v1_1').resolve()
    if out.exists():raise SystemExit(f'Output exists: {out}; refusing overwrite.')
    cb=root/'audit/methodology/codebook_v1_1.md'; assert cb.exists() and 'Codebook v1.1' in cb.read_text() and '| T5 |' in cb.read_text() and '| M10 |' in cb.read_text()
    base_path=root/'audit/methodology/classify_policies_v1.py';spec=importlib.util.spec_from_file_location('iac_v10_engine',base_path);BASE=importlib.util.module_from_spec(spec);spec.loader.exec_module(BASE)
    auto=read_csv(results/'auto_check_classification_v1.csv'); static=read_csv(results/'static_check_results.csv'); old_policies=read_csv(results/'auto_policy_classification_v1.csv')
    checks_by_task=defaultdict(list)
    for r in auto:checks_by_task[r['task_id']].append(r)
    files=sorted(policy_dir.glob('*.rego')); assert len(files)==458 and len(auto)==5530 and len(static)==458
    status={r['task_id']:r for r in static};old_policy={r['task_id']:r for r in old_policies}
    allchecks=[];policies=[];misses=0
    import re
    for i,path in enumerate(files,1):
        task=path.stem;assert hashlib.sha256(path.read_bytes()).hexdigest()==old_policy[task]['sha256'],f'Policy changed {task}'
        # Regenerate v1.0 units from original sources, then re-walk AST for v1.1 provenance.
        fresh,ps,err=BASE.classify_file(path,status[task]['status'])
        assert ps=='PARSE_OK',f'{task}: {err}'
        expected=checks_by_task[task]
        assert len(fresh)==len(expected) and all(all(str(a[k])==b[k] for k in BASE.CHECK_COLUMNS) for a,b in zip(fresh,expected)),f'v1.0 unit/baseline mismatch {task}'
        ast=json.loads(subprocess.check_output(['opa','parse','-f','json','--json-include','locations,-comments',str(path)],text=True,timeout=20));branches=list(iter_branches(ast));globals_=infer_rule_collections(branches);params=infer_parameters(branches,globals_)
        index=defaultdict(list)
        for name,branch,r in branches:
            env=dict(globals_);env.update({var(a):k for a,k in zip(r.get('head',{}).get('args',[]),params.get(name,[])) if var(a)})
            def record(e,local):
                loc=e.get('location',{});row=int(loc.get('row',0));col=int(loc.get('col',0))
                if row:index[(name,branch,row,col)].append((e,local))
            visit_body(r.get('body',[]),env,record)
            for b in BASE.nested_bodies(r.get('head',{})):visit_body(b,env,record)
        undefined=set(re.findall(r'undefined function\s+([\w.]+)',status[task].get('error','')))
        refined=[]
        for r in fresh:
            matches=index[(r['rule_name'],int(r['branch']),int(r['line_start']),int(r['column']))]
            if len(matches)!=1:
                misses+=1;x=dict(r);x.update(unit_role='PREDICATE',v1_0_auto_target=r['target'],v1_0_auto_mechanism=r['mechanism'],v1_1_rule='AMBIGUOUS_AST_LOCATION',v1_1_reason='No unique AST match; retained original label')
            else:x=refine(r,*matches[0],undefined)
            refined.append(x)
        allchecks.extend(refined)
        q=dict(old_policy[task]);q.update(target_tags='|'.join(sorted({r['target'] for r in refined})),mechanism_tags='|'.join(sorted({r['mechanism'] for r in refined})),needs_review_count=sum(r['label_status']=='NEEDS_REVIEW' for r in refined),changed_label_count=sum((r['target'],r['mechanism'])!=(r['v1_0_auto_target'],r['v1_0_auto_mechanism']) for r in refined));policies.append(q)
        if i%50==0 or i==458: print(f'{i}/458 policies re-parsed',flush=True)
    assert len(allchecks)==5530
    # Comparison with AI assistance is diagnostic only. Never feed review decisions to inference.
    key=lambda r:(r['task_id'],r['check_id']); new={key(r):r for r in allchecks};reviewed=read_csv(results/'reviewed_v1/reviewed_check_classification_v1.csv');decisions=read_csv(root/'audit/methodology/codebook_v1_1_decisions.csv')
    expected_v11={key(r):(r['target'],r['mechanism']) for r in reviewed if r['review_status']=='AI_ASSISTED_REVIEW'}
    for r in decisions:expected_v11[key(r)]=(r['v1_1_target'],r['v1_1_mechanism'])
    aligned=[]
    for k,(t,m) in sorted(expected_v11.items()):
        r=new[k];aligned.append(dict(task_id=k[0],check_id=k[1],line_start=r['line_start'],evidence=r['evidence'],development_expected_target=t,development_expected_mechanism=m,auto_target=r['target'],auto_mechanism=r['mechanism'],decision='MATCH' if (t,m)==(r['target'],r['mechanism']) else 'DIFFERENCE'))
    comparison=[]
    def compare(metric,b,a):comparison.append(dict(metric=metric,before=b,after=a,change=a-b))
    compare('policy_count',458,len(policies));compare('source_check_count',len(auto),len(allchecks));compare('complete_labels',sum(r['label_status']!='NEEDS_REVIEW' for r in auto),sum(r['label_status']!='NEEDS_REVIEW' for r in allchecks));compare('unresolved_labels',sum(r['label_status']=='NEEDS_REVIEW' for r in auto),sum(r['label_status']=='NEEDS_REVIEW' for r in allchecks));compare('policies_with_unresolved',sum(int(r['needs_review_count'])>0 for r in old_policies),sum(int(r['needs_review_count'])>0 for r in policies))
    for field,labels in [('target',[f'T{i}' for i in range(6)]),('mechanism',[f'M{i}' for i in range(11)])]:
        b=Counter(r[field] for r in auto);a=Counter(r[field] for r in allchecks)
        for label in labels:compare(label,b[label],a[label])
    summary=dict(status='AUTO_V1_1_DRAFT_NOT_INDEPENDENTLY_VALIDATED',policy_count=len(policies),source_check_count=len(allchecks),compile_status=dict(Counter(r['compile_status'] for r in policies)),parse_status=dict(Counter(r['parse_status'] for r in policies)),targets=dict(Counter(r['target'] for r in allchecks)),mechanisms=dict(Counter(r['mechanism'] for r in allchecks)),label_status=dict(Counter(r['label_status'] for r in allchecks)),unit_roles=dict(Counter(r['unit_role'] for r in allchecks)),changed_label_pairs=sum((r['target'],r['mechanism'])!=(r['v1_0_auto_target'],r['v1_0_auto_mechanism']) for r in allchecks),ambiguous_ast_locations=misses,development_alignment=dict(Counter(r['decision'] for r in aligned)),development_alignment_count=len(aligned),codebook_sha256=hashlib.sha256(cb.read_bytes()).hexdigest(),v1_0_engine_sha256=hashlib.sha256(base_path.read_bytes()).hexdigest(),limitations='Bounded syntactic provenance, not full Rego dataflow analysis. Development alignment is against AI-assisted decisions and is not independent accuracy. Static source candidates are not actual executions or defects.')
    out.mkdir(parents=True,exist_ok=False)
    write_csv(out/'auto_check_classification_v1_1.csv',allchecks);write_csv(out/'auto_policy_classification_v1_1.csv',policies);write_csv(out/'before_after_auto_v1_1.csv',comparison);write_csv(out/'development_alignment_v1_1.csv',aligned)
    with (out/'auto_summary_v1_1.json').open('x',encoding='utf-8') as f:json.dump(summary,f,indent=2);f.write('\n')
    print(json.dumps(summary,indent=2));print('Outputs:',out)

if __name__=='__main__':main()
