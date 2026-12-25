#!/usr/bin/env python3
"""Review v1.1 candidates and write a versioned codebook; preserve all v1.0 inputs."""
import argparse
import csv
import re
from collections import Counter
from pathlib import Path


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path('.'))
    parser.add_argument('--output-dir', type=Path)
    args = parser.parse_args()
    root = args.repo.resolve()
    methodology = root / 'audit/methodology'
    out = (args.output_dir or methodology).resolve()
    paths = [out/'codebook_v1_1.md', out/'codebook_v1_1_decisions.csv']
    if any(p.exists() for p in paths):
        raise SystemExit('v1.1 output exists; refuse overwrite. Choose another --output-dir.')
    current = read_csv(root/'audit/results/reviewed_v1/reviewed_check_classification_v1.csv')
    candidates = read_csv(methodology/'codebook_v1_1_candidates.csv')
    key = lambda r:(r['task_id'],r['check_id'])
    original = {key(r):r for r in current}
    assert len(current)==len(original)==5530
    assert len(candidates)==len({key(r) for r in candidates})==58
    unresolved = {key(r) for r in current if r['target']=='T0' or r['mechanism']=='M0'}
    contrast = {key(r) for r in current if r['target']=='T2' and r['evidence'].strip()=='not connector1 == connector2'}
    assert len(unresolved)==52 and len(contrast)==6
    assert {key(r) for r in candidates} == unresolved | contrast
    decisions=[]
    for r in candidates:
        x=dict(r)
        source=original[key(r)]
        for field in ('task_id','rule_name','check_id','line_start','evidence'):
            assert r[field]==source[field], f'Source mismatch {key(r)} {field}'
        assert (r['current_target'],r['current_mechanism'])==(source['target'],source['mechanism'])
        target,mechanism=source['target'],source['mechanism']
        evidence=r['evidence'].strip()
        role='PREDICATE'
        distinct=re.fullmatch(r'(?:not\s+(\w+)\s*==\s*(\w+)|(\w+)\s*!=\s*(\w+))',evidence)
        if distinct:
            a,b=(distinct.group(1),distinct.group(2)) if distinct.group(1) else (distinct.group(3),distinct.group(4))
            # Verify the local source origins rather than relying on proposal_action or prose notes.
            lines=(root/'audit/policies'/f'{r["task_id"]}.rego').read_text().splitlines()
            i=int(r['line_start'])-1
            assert lines[i].strip()==evidence
            context='\n'.join(lines[max(0,i-36):i])
            origins=[]
            for var in (a,b):
                v=re.escape(var)
                bindings=re.findall(r'\b(?:some\s+'+v+r'\s+in\s+([^\n]+)|'+v+r'\s*:=\s*([^\n]+))',context)
                assert bindings, f'No nearby origin for {key(r)} {var}'
                origins.append(' '.join(bindings[-1]).strip())
            if all('input.configuration.root_module.resources' in o for o in origins):
                assert target=='T0' and mechanism in ('M2','M7')
                target,action='T5','ADOPT_T5'
                reason='Both distinctness operands resolve to complete resource objects; not nested attributes or reference identity. Original mechanism retained.'
            elif all('vcgroup.expressions.connector' in o for o in origins):
                assert (target,mechanism)==('T2','M7')
                action='KEEP_T2_CONTRAST'
                reason='Both operands resolve to nested connector configuration blocks, not independent resources.'
            else:
                raise SystemExit(f'Unexpected operand origins: {key(r)}')
        elif r['task_id']=='task_234' and evidence=='net.cidr_is_valid(args.cidr_block)':
            assert (target,mechanism)==('T2','M0')
            mechanism,action='M10','ADOPT_M10'
            reason='Dedicated domain-validity predicate for the CIDR attribute, not a data-type check, regex, or comparison.'
        elif evidence.startswith('every '):
            assert (target,mechanism)==('T0','M0')
            action,role='KEEP_QUANTIFIER_BOUNDARY','QUANTIFIER_WRAPPER'
            reason='Universal quantifier wrapper retained in original candidate denominator; nested checks annotated separately; no extra target or mechanism inferred.'
        elif evidence.startswith('count(') and (target,mechanism)==('T0','M6'):
            action,role='KEEP_BARE_COUNT','UNBOUNDED_AGGREGATE'
            reason='No explicit cardinality bound; do not equate aggregate result with required resource quantity.'
        elif r['task_id']=='task_129' and evidence=='scaling_group_valid(input.resource_changes)':
            assert source['compile_status']=='CHECK_ERROR' and (target,mechanism)==('T0','M0')
            action,role='KEEP_COMPILE_ERROR','UNDEFINED_HELPER'
            reason='Undefined helper in original compile-error policy; commented-out body is not an executable check.'
        else:
            raise SystemExit(f'Unexpected candidate: {key(r)}')
        x.update(v1_1_action=action,v1_1_target=target,v1_1_mechanism=mechanism,unit_role=role,
                 revision_decision='AI_ASSISTED_DRAFT_DECISION',revision_reason=reason,
                 proposal_corrected='YES' if (target,mechanism)!=(r['candidate_target'],r['candidate_mechanism']) else 'NO')
        decisions.append(x)
    outcomes=Counter(r['v1_1_action'] for r in decisions)
    assert outcomes=={'ADOPT_T5':28,'ADOPT_M10':1,'KEEP_BARE_COUNT':15,'KEEP_QUANTIFIER_BOUNDARY':7,'KEEP_COMPILE_ERROR':1,'KEEP_T2_CONTRAST':6},outcomes
    fixed=[r for r in decisions if r['proposal_corrected']=='YES']
    assert {r['task_id'] for r in fixed}=={'task_453','task_454','task_455'} and len(fixed)==3
    book=(methodology/'codebook_v1_0.md').read_text(encoding='utf-8')
    def replace_once(old,new):
        nonlocal book
        assert book.count(old)==1, f'Unexpected v1.0 text: {old[:60]}'
        book=book.replace(old,new,1)
    replace_once('# IaC-Eval policy classification — Codebook v1.0','# IaC-Eval policy classification — Codebook v1.1')
    replace_once('**Date:** 2026-12-25 | **Status:** Pilot-agreed operational draft; independent reliability evaluation pending.','**Date:** 2026-12-25 | **Status:** AI-assisted operational revision, ready for team ratification and independent reliability evaluation; not validated accuracy.')
    replace_once('## A. Target (one primary target per check)', '''## Revision evidence and version control
- Preserve Codebook v1.0, its original automatic classification, and the 94-row AI-assisted review snapshot. The v1.1 decisions extend the codebook; they are not independent gold labels.
- Review basis: 52 unresolved source candidates across 37 policies, plus six resolved nested-block comparison contrast cases. The 58 candidate decisions are tracked in `codebook_v1_1_decisions.csv`.
- Add T5 for explicit distinctness of complete resource objects (28 observed candidates; 25 M7 and 3 M2). Keep six nested-block comparisons at T2/M7. Correct three proposal-queue routing errors for tasks 453–455 using actual source origins; the original queue is preserved.
- Add narrowly bounded M10 for dedicated domain-validity predicates (one observed CIDR case). Rare label; no claim of demonstrated breadth or reliability. Verify new built-ins before extending the rule.
- Retain 15 bare counts, seven universal-quantifier wrappers, and one undefined helper as unresolved primary labels. Do not force labels. Record structural role separately without changing the original 5,530 source-candidate denominator.
- These changes must be applied consistently to the entire corpus, not only the 58 development candidates. Freeze definitions after team ratification; independently annotate a disjoint evaluation sample. Report both v1.0 and v1.1 and label coverage separately from accuracy.

## A. Target (one primary target per check)''')
    replace_once('| T0 | Other/unclear | Target not safely identifiable or no explicit intended constraint; route to review, no forced inference. |','''| T5 | Resource distinctness | Explicit inequality or negated equality of two complete, already selected resource objects, with traceable resource origins; checks object distinction, not deployed-cloud identity. Exclude nested configuration blocks (T2), explicit resource counts (T3), and reference/relationship identity checks (T4). Mere selection of two variables is not T5. |
| T0 | Other/unclear | Target not safely identifiable, no explicit intended constraint, or structural/undefined candidate with no single primary target; no forced inference. |''')
    replace_once('| M0 | Other/unclear | Mechanism cannot be established or unsupported construction; human review required. |','''| M10 | Domain-specific validation | Dedicated predicate deciding validity under a technical domain's rules, currently operationalized for `net.cidr_is_valid` (task 234 L11). Exclude generic type predicates (M9), regex/text patterns (M3), plain comparisons (M2), reference checks (M5), membership (M8), and parsing/decoded-structure checks (M4). Do not assign other functions solely by name; verify their documented semantics prior to extending the operational list. |
| M0 | Other/unclear | Unsupported or structurally unresolved mechanism; keep reason and route to review. |''')
    replace_once('explicit negation → M7; aggregation → M6; type → M9; known set membership → M8;', 'explicit negation → M7; aggregation → M6; type → M9; dedicated domain validity → M10; known set membership → M8;')
    replace_once('## C. Defect labels (separate, not inferred by this classifier)','''## v1.1 inclusion, exclusion and source-unit boundary
| Source pattern | Primary labels | Reason |
|---|---|---|
| `not subnet1 == subnet2` with resource-object origins | T5/M7 | Explicit distinctness; negation precedence. |
| `peer_vpc != base_vpc` with resource-object origins | T5/M2 | Explicit inequality, not logical `not`. |
| `not connector1 == connector2` where variables come from `vcgroup.expressions.connector` | T2/M7 | Nested configuration elements are not independent resource objects. |
| `count(subnets) > 1` with a resource collection | T3/M6 | Explicit cardinality constraint. |
| `vpc.address in subnet.expressions.vpc_id.references` | T4/M8 | Reference membership. |
| `net.cidr_is_valid(args.cidr_block)` | T2/M10 | Dedicated CIDR domain-validity predicate. |
| `count([...])` without explicit comparison | T0/M6 | Unbounded aggregate, not an explicit cardinality constraint. |
| `every subnet in subnets {...}` outer expression | T0/M0 | Structural universal-quantifier wrapper; nested predicates retain their own labels. |
| Undefined `scaling_group_valid(...)` in task 129 | T0/M0 | Compile-error source candidate, not an executed predicate. |

Use a separate `unit_role` field when appropriate: `PREDICATE`, `UNBOUNDED_AGGREGATE`, `QUANTIFIER_WRAPPER`, or `UNDEFINED_HELPER`. These roles are not additional primary Target/Mechanism labels. Keep the original candidate denominator for longitudinal comparison. For a future predicate-only analysis, explicitly define and report its denominator; do not silently remove wrappers or undefined candidates. An empty collection may satisfy `every`; assess surrounding constraints before making any defect claim.

## C. Defect labels (separate, not inferred by this classifier)''')
    book+='\n## Ratification checklist\n- Confirm T5 scope and M10 bounded definition with the team; retain other v1.0 definitions and primary-label precedence.\n- Reapply the rules corpus-wide and inspect potential equivalent constructions, including already-labelled records.\n- Freeze v1.1 before independent evaluation; exclude development examples from the independent evaluation sample. Do not treat the AI-assisted candidate decisions as independent agreement or validated accuracy.\n'
    out.mkdir(parents=True,exist_ok=True)
    with paths[0].open('x',encoding='utf-8') as f:f.write(book)
    with paths[1].open('x',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(decisions[0]));writer.writeheader();writer.writerows(decisions)
    print('Reviewed 58 candidates (52 unresolved + 6 contrast cases).')
    for action,n in outcomes.items():print(f'{action}: {n}')
    print('Corrected proposal routing: tasks 453, 454, 455.')
    print('Saved:',paths[0]);print('Saved:',paths[1]);print('v1.0 and original results unchanged. Team ratification and corpus-wide application still pending.')

if __name__=='__main__':main()
