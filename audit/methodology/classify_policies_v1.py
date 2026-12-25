#!/usr/bin/env python3
"""IaC-Eval v1.0 draft AST classifier: source predicates, not evaluator correctness."""
import argparse, base64, csv, json, hashlib, re, shutil, subprocess
from collections import Counter, defaultdict
from pathlib import Path

COMP={'eq','equal','neq','lt','lte','gt','gte'}
AGG={'count','sum','product','max','min','sort'}
TEXT={'contains','startswith','endswith','regex.match','regex.find_n','regex.find_all_string_submatch_n','glob.match','matches','strings.any_prefix_match','strings.any_suffix_match'}
TYPE={'is_boolean','is_number','is_string','is_array','is_object','is_set','is_null','type_name'}
STRUCT={'json.unmarshal','json.is_valid','yaml.unmarshal','yaml.is_valid'}
MEMBER={'internal.member_2','internal.member_3','member','in'}
REFMARK={'references','depends_on'}
ATTRMARK={'expressions','values','after','before','planned_values','resource_changes','tags','configuration'}
IDMARK=re.compile(r'(?:^id$|^arn$|_id$|_ids$|_arn$|_arns$)')
def walk(x):
    if isinstance(x,dict):
        yield x
        for k,v in x.items():
            if k!='location': yield from walk(v)
    elif isinstance(x,list):
        for v in x: yield from walk(v)
def ref_parts(n):
    if isinstance(n,dict) and n.get('type')=='ref':
        return [str(x.get('value')) for x in n.get('value',[]) if x.get('type') in ('var','string','number')]
    return []
def op_name(n):
    p=ref_parts(n)
    return '.'.join(p) if p else (n.get('value','') if isinstance(n,dict) and n.get('type')=='var' else '')
def call_ops(x):
    out=set()
    for n in walk(x):
        if n.get('type')=='call' and n.get('value'): out.add(op_name(n['value'][0]))
    return out
def expr_text(e, lines):
    loc=e.get('location') or {}
    row=int(loc.get('row',0)); col=int(loc.get('col',0))
    raw=loc.get('text','')
    try: text=base64.b64decode(raw,validate=True).decode('utf-8') if raw else ''
    except Exception: text=''
    if not text and 0<row<=len(lines): text=lines[row-1].strip()
    return row,row+text.count('\n'),col,text.strip()
def head_name(rule):
    h=rule.get('head',{})
    return h.get('name') or op_name({'type':'ref','value':h.get('ref',[])}) or 'UNKNOWN_RULE'
def nodes_without_nested_bodies(x):
    if isinstance(x,dict):
        yield x
        for k,v in x.items():
            if k not in ('location','body'): yield from nodes_without_nested_bodies(v)
    elif isinstance(x,list):
        for v in x: yield from nodes_without_nested_bodies(v)
def nested_bodies(x):
    if isinstance(x,dict):
        for k,v in x.items():
            if k=='location': continue
            if k=='body' and isinstance(v,list):
                yield v
            else: yield from nested_bodies(v)
    elif isinstance(x,list):
        for v in x: yield from nested_bodies(v)
def body_operator(e):
    t=e.get('terms')
    if isinstance(t,list) and t: return op_name(t[0]),t[1:]
    return '',[t] if t is not None else []
def known_bindings(body):
    sets=set(); decoded=set(); bindings=set()
    for e in body:
        op,args=body_operator(e)
        if op in ('assign','eq','equal') and len(args)==2:
            l,r=args
            if isinstance(l,dict) and l.get('type')=='var':
                name=l.get('value')
                if r.get('type')=='set': sets.add(name)
                if call_ops(r)&STRUCT: decoded.add(name)
                if op=='assign' or r.get('type') in ('ref','arraycomprehension','setcomprehension','objectcomprehension','object','array','set','call'): bindings.add(name)
    return sets,decoded,bindings
def classify_expr(e,rule_names,sets,decoded,bindings,resource_collections):
    terms=e.get('terms')
    op,args=body_operator(e)
    if isinstance(terms,dict) and 'symbols' in terms: return None
    if op=='assign': return None
    if op in ('eq','equal') and len(args)==2 and args[0].get('type')=='var' and args[0].get('value') in bindings and args[1].get('type') in ('ref','arraycomprehension','setcomprehension','objectcomprehension','object','array','set','call'):
        return None
    neg=bool(e.get('negated'))
    bare_name=op_name(terms) if isinstance(terms,dict) else ''
    if not neg and (op in rule_names or bare_name in rule_names): return None
    if not neg and op.startswith('data.') and op.split('.')[-1] in rule_names: return None
    if isinstance(terms,dict) and terms.get('type')=='boolean' and terms.get('value') is True and not neg: return None
    ns=list(nodes_without_nested_bodies(args))
    refs=[ref_parts(n) for n in ns if n.get('type')=='ref']
    refs=[p for p in refs if p]
    ops={op}|call_ops(args)
    strvals=[n.get('value','') for n in ns if n.get('type')=='string']
    def is_attr(p): return bool(set(p[1:]) & ATTRMARK) or (len(p)>1 and p[0] not in ('input','data') and not p[0].startswith('$'))
    explicit_ref=any(set(p[1:])&REFMARK for p in refs)
    cross_id=op in COMP and len(args)==2 and all(isinstance(a,dict) and a.get('type')=='ref' for a in args) and len(ref_parts(args[0]))>1 and len(ref_parts(args[1]))>1 and ref_parts(args[0])[0]!=ref_parts(args[1])[0] and any(any(IDMARK.search(part) for part in p[1:]) for p in refs)
    resource_type=op in COMP and any(p[-1]=='type' for p in refs) and any(re.match(r'^(aws_|azurerm_|google_)',s) for s in strvals)
    attr=any(is_attr(p) for p in refs)
    null_test=op=='neq' and any(a.get('type')=='null' for a in args if isinstance(a,dict))
    set_lookup=isinstance(terms,dict) and terms.get('type')=='ref' and len(ref_parts(terms))>1 and ref_parts(terms)[0] in sets
    target='T4' if explicit_ref or cross_id else 'T1' if resource_type else 'T2' if attr else 'T0'
    mechanism='M0'; note=[]; review=False
    if neg:
        mechanism='M7'
        if op in rule_names or bare_name in rule_names: note.append('Negated helper; target needs call-graph review')
    elif ops & AGG:
        mechanism='M6'
        if op in AGG:
            target='T0'; note.append('Bare aggregate without explicit comparison; intended cardinality not established')
        elif op in COMP:
            counted_resource_collection=False
            for n in ns:
                if n.get('type')=='call' and n.get('value') and op_name(n['value'][0])=='count':
                    for arg in n['value'][1:]:
                        parts=ref_parts(arg)
                        if arg.get('type')=='var' and arg.get('value') in resource_collections:
                            counted_resource_collection=True
                        if parts and (parts[-1] in ('resources','resource_changes') or (len(parts)==1 and parts[0] in resource_collections)):
                            counted_resource_collection=True
                        if arg.get('type') in ('arraycomprehension','setcomprehension'):
                            comp=arg.get('value',{})
                            term=comp.get('term',{})
                            var=term.get('value') if term.get('type')=='var' else None
                            for ce in comp.get('body',[]):
                                co,ca=body_operator(ce)
                                if co in ('assign','eq') and len(ca)==2 and ca[0].get('type')=='var' and ca[0].get('value')==var:
                                    p=ref_parts(ca[1])
                                    if len(p)>=2 and p[-2] in ('resources','resource_changes'):
                                        counted_resource_collection=True
            if counted_resource_collection: target='T3'; note.append('Count over statically identified resource collection; verify provenance')
            elif target=='T0': note.append('Aggregation target requires dataflow review')
        else: note.append('Nested aggregate; verify target')
    elif ops & TYPE:
        mechanism='M9'
    elif set_lookup or ops & MEMBER:
        mechanism='M8'
        if target=='T0' and set_lookup and any(x in ref_parts(terms)[0].lower() for x in ('engine','instance','type','allowed','valid')): target='T2'; note.append('Set lookup target inferred from identifier; verify helper arguments')
    elif ops & STRUCT or any(p[0] in decoded for p in refs):
        mechanism='M4'; note.append('Explicit structured-data or decoded-variable lineage')
    elif ops & TEXT:
        mechanism='M3'
        if target=='T0' and any(isinstance(a,dict) and a.get('type')=='var' and re.search(r'engine|instance_class|name|value|arn|policy',str(a.get('value'))) for a in args): target='T2'; note.append('Attribute inferred from helper argument; review call site')
    elif target=='T4' and op in COMP and not null_test:
        mechanism='M5'; note.append('Explicit reference/ID comparison; not proof of intended relationship')
    elif null_test:
        mechanism='M1'
        if target=='T4': note.append('Reference metadata non-null only; target not verified')
    elif op in COMP:
        mechanism='M2'
    elif isinstance(terms,dict) and terms.get('type')=='ref':
        if attr or explicit_ref:
            mechanism='M1'
            if explicit_ref: note.append('Reference metadata presence only; target not verified')
        else:
            note.append('Bare reference may be a binding or external rule; review')
    elif isinstance(terms,dict) and terms.get('type')=='every':
        note.append('Universal quantifier; nested checks emitted separately')
    else:
        if op: target='T0'
        note.append('Unsupported/undefined operator or ambiguous expression; review; not a verified requirement check')
    if op in ('eq','equal') and len(args)==2 and args[0].get('type')=='var' and not resource_type and target=='T0':
        note.append('Possible variable binding vs comparison; needs review')
    if target=='T0' or mechanism=='M0': review=True
    if not note: note.append('Primary labels inferred from AST; not semantic validation')
    return target,mechanism,'NEEDS_REVIEW' if review else 'AUTO_DRAFT','; '.join(note)

CHECK_COLUMNS=['task_id','rule_name','branch','check_id','line_start','line_end','column','evidence','target','mechanism','compile_status','source_scope','label_status','notes']
POLICY_COLUMNS=['task_id','sha256','compile_status','parse_status','check_count','target_tags','mechanism_tags','needs_review_count','static_only_count','no_static_root_path_count','parse_error']
def write_csv(p,cols,rows):
    with p.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=cols);w.writeheader();w.writerows(rows)
def classify_file(path,compile_status):
    lines=path.read_text(encoding='utf-8').splitlines()
    cmd=['opa','parse','-f','json','--json-include','locations,-comments',str(path)]
    try:
        p=subprocess.run(cmd,capture_output=True,text=True,timeout=20)
        if p.returncode!=0:
            return [],'PARSE_ERROR',(p.stderr or p.stdout).strip()[:2000]
        ast=json.loads(p.stdout)
    except (OSError,subprocess.TimeoutExpired,ValueError) as e: return [],'PARSE_ERROR',str(e)
    rules=ast.get('rules',[])
    names={head_name(r) for r in rules}
    resource_collections=set()
    for r in rules:
        key=r.get('head',{}).get('key',{})
        if not isinstance(key,dict) or key.get('type')!='var': continue
        for e in r.get('body',[]):
            op,args=body_operator(e)
            if op in ('assign','eq') and len(args)==2 and args[0].get('type')=='var' and args[0].get('value')==key.get('value'):
                p=ref_parts(args[1])
                if len(p)>=2 and p[-2] in ('resources','resource_changes'):
                    resource_collections.add(head_name(r))
    roots={head_name(r) for r in rules if not r.get('head',{}).get('args')}
    deps=defaultdict(set)
    for r in rules:
        name=head_name(r)
        for n in walk(r.get('body',[])):
            if n.get('type') in ('ref','var'):
                v=op_name(n)
                if v in names and v!=name: deps[name].add(v)
    reachable=set(roots)
    while True:
        new=set().union(reachable,*(deps[x] for x in reachable))
        if new==reachable: break
        reachable=new
    out=[]; branch_count=Counter()
    def process_body(body,name,branch,scope,inherited):
        sets,decoded,bindings=known_bindings(body)
        sets|=inherited[0]; decoded|=inherited[1]; bindings|=inherited[2]
        for e in body:
            if not isinstance(e,dict): continue
            c=classify_expr(e,names,sets,decoded,bindings,resource_collections)
            if c:
                row,end,col,ev=expr_text(e,lines)
                if row>0 and ev:
                    t,m,stat,notes=c
                    out.append(dict(task_id=path.stem,rule_name=name,branch=branch,check_id='',line_start=row,line_end=end,column=col,evidence=ev,target=t,mechanism=m,compile_status=compile_status,source_scope=scope,label_status=stat,notes=notes))
            for nested in nested_bodies(e.get('terms')):
                process_body(nested,name,branch,scope,(sets,decoded,bindings))
    for r in rules:
        if r.get('default'): continue
        n=head_name(r); rr=r
        while isinstance(rr,dict):
            branch_count[n]+=1
            scope='STATIC_ONLY_COMPILE_ERROR' if compile_status=='CHECK_ERROR' else 'NO_STATIC_ROOT_PATH' if n not in reachable else 'STATIC_ROOT_PATH'
            process_body(rr.get('body',[]),n,branch_count[n],scope,(set(),set(),set()))
            # Some Rego checks appear in head comprehensions/else branches.
            for b in nested_bodies(rr.get('head',{})): process_body(b,n,branch_count[n],scope,(set(),set(),set()))
            rr=rr.get('else')
    out.sort(key=lambda x:(x['line_start'],x['column'],x['rule_name'],x['branch']))
    for i,r in enumerate(out,1): r['check_id']=f'C{i:03d}'
    return out,'PARSE_OK',''

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--repo',type=Path,default=Path('.'))
    a.add_argument('--output-dir',type=Path)
    a.add_argument('--overwrite',action='store_true')
    a.add_argument('--no-install-codebook',action='store_true')
    args=a.parse_args()
    root=args.repo.resolve(); policy_dir=root/'audit/policies'
    out=(args.output_dir or root/'audit/results').resolve()
    files=sorted(policy_dir.glob('*.rego'))
    expected={f'task_{i:03d}' for i in range(1,459)}
    if len(files)!=458 or {f.stem for f in files}!=expected: raise SystemExit('Expected exactly task_001.rego ... task_458.rego')
    static=root/'audit/results/static_check_results.csv'
    if not static.exists(): raise SystemExit('Missing static_check_results.csv; run check_policies.py first.')
    with static.open(newline='',encoding='utf-8-sig') as f:
        status={r['task_id']:r['status'] for r in csv.DictReader(f)}
    if set(status)!=expected: raise SystemExit('Static results do not cover the exact 458 task IDs.')
    dests=[out/n for n in ('auto_check_classification_v1.csv','auto_policy_classification_v1.csv','auto_summary_v1.json','pilot_alignment_v1.csv')]
    if not args.overwrite and any(p.exists() for p in dests): raise SystemExit('Output already exists; use --overwrite only to regenerate these auto files.')
    if not args.no_install_codebook:
        src=Path(__file__).with_name('codebook_v1_0.md')
        dest=root/'audit/methodology/codebook_v1_0.md'
        if not src.exists(): raise SystemExit('Place codebook_v1_0.md beside script, or use --no-install-codebook.')
        if dest.exists() and dest.read_bytes()!=src.read_bytes(): raise SystemExit('Codebook v1.0 differs; inspect version before running.')
    out.mkdir(parents=True,exist_ok=True)
    allchecks=[]; policies=[]
    for i,path in enumerate(files,1):
        rr,ps,err=classify_file(path,status[path.stem])
        allchecks.extend(rr)
        policies.append(dict(task_id=path.stem,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),compile_status=status[path.stem],parse_status=ps,check_count=len(rr),target_tags='|'.join(sorted({x['target'] for x in rr})),mechanism_tags='|'.join(sorted({x['mechanism'] for x in rr})),needs_review_count=sum(x['label_status']=='NEEDS_REVIEW' for x in rr),static_only_count=sum(x['source_scope']=='STATIC_ONLY_COMPILE_ERROR' for x in rr),no_static_root_path_count=sum(x['source_scope']=='NO_STATIC_ROOT_PATH' for x in rr),parse_error=err))
        if i%50==0 or i==458: print(f'{i}/458 parsed',flush=True)
    write_csv(dests[0],CHECK_COLUMNS,allchecks)
    write_csv(dests[1],POLICY_COLUMNS,policies)
    auto=defaultdict(Counter); manual=defaultdict(Counter)
    pilot=root/'audit/methodology/manual_annotations.csv'
    pilot_ids=set()
    if pilot.exists():
        with pilot.open(newline='',encoding='utf-8-sig') as f:
            for r in csv.DictReader(f):
                pilot_ids.add(r['task_id'])
                manual[(r['task_id'],r['rule_name'],int(r['line_start']))][(r['target'],r['mechanism'].removesuffix('_candidate'))]+=1
        for r in allchecks:
            if r['task_id'] in pilot_ids: auto[(r['task_id'],r['rule_name'],r['line_start'])][(r['target'],r['mechanism'])]+=1
    alignment=[]
    def pack(c): return ';'.join(f'{t}/{m} x{n}' for (t,m),n in sorted(c.items()))
    for key in sorted(set(auto)|set(manual)):
        x,y=manual[key],auto[key]
        alignment.append(dict(task_id=key[0],rule_name=key[1],line_start=key[2],pilot_count=sum(x.values()),auto_count=sum(y.values()),pilot_labels=pack(x),auto_labels=pack(y),decision='MATCH' if x==y else 'REVIEW_DIFFERENCE'))
    write_csv(dests[3],['task_id','rule_name','line_start','pilot_count','auto_count','pilot_labels','auto_labels','decision'],alignment)
    summary={'status':'AUTO_DRAFT_NOT_INDEPENDENTLY_VALIDATED','policy_count':len(policies),'parse_status':dict(Counter(r['parse_status'] for r in policies)),'compile_status':dict(Counter(r['compile_status'] for r in policies)), 'source_check_count':len(allchecks),'targets':dict(Counter(r['target'] for r in allchecks)), 'mechanisms':dict(Counter(r['mechanism'] for r in allchecks)), 'label_status':dict(Counter(r['label_status'] for r in allchecks)), 'source_scope':dict(Counter(r['source_scope'] for r in allchecks)), 'policy_counts_by_target':{t:sum(t in p['target_tags'].split('|') for p in policies) for t in sorted({r['target'] for r in allchecks})}, 'policy_counts_by_mechanism':{m:sum(m in p['mechanism_tags'].split('|') for p in policies) for m in sorted({r['mechanism'] for r in allchecks})},'pilot_calibration_alignment':{'pilot_source_rows':sum(sum(c.values()) for c in manual.values()),'auto_rows_on_pilot':sum(sum(c.values()) for c in auto.values()),'line_rule_groups':dict(Counter(r['decision'] for r in alignment)), 'note':'AI-assisted pilot alignment is diagnostic only, not accuracy or independent agreement.'}}
    dests[2].write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    if not args.no_install_codebook and not dest.exists(): shutil.copyfile(src,dest)
    print(json.dumps(summary,indent=2,ensure_ascii=False))
    print(f'Outputs: {out}\nNo original policies or manual annotations modified.')
if __name__=='__main__': main()
