#!/usr/bin/env python3
"""Create blind policy-level validation packets without showing automatic predictions."""
import argparse
import csv
import hashlib
import json
import random
import shutil
from collections import Counter, defaultdict
from pathlib import Path

SEED = 20261225
PER_STRATUM = 5
ANNOTATION_FIELDS = ['annotation_id','task_id','rule_name','branch','line_start','line_end','column','evidence','target','mechanism','unit_role','notes']


def read_csv(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))


def write_csv(path, fields, rows):
    with path.open('x',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(rows)


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


INSTRUCTIONS = '''# Independent annotation — Codebook v1.1

## Blind-review protocol
- Use only the supplied Codebook v1.1, original Rego policy files and source-language documentation if needed. Do not open automated classifications, previous review files, the other reviewer's annotations, or ask AI to generate/check labels. Do not attempt to infer the expected automated labels.
- Independently read ALL 30 policies, including helper rules and alternatives. Annotate every source-check candidate that fits the frozen codebook's source-unit rules, including meaningful unresolved structural candidates (bare aggregate, outer quantifier, undefined helper). Do not count ordinary bindings, comments, routine helper calls, or mere iteration again. Repeated rule alternatives are separate occurrences. Do not use prompt/reference output to supply missing source evidence; this evaluates source classification, not correctness of the evaluator.
- For each check, append a row to `annotations.csv`. `annotation_id` is your own unique ID (e.g. A001); it is NOT an automatic check ID. Record `task_id`, rule name, 1-based rule alternative/branch in source order, 1-based first/last line, and 1-based starting column of the expression (use the first non-whitespace character of the occurrence, except multiple expressions on the same line require the actual expression start). Copy exact evidence, including a multi-line expression if relevant; CSV-quote text containing commas or newlines. For ambiguous branch/location retain source evidence and explain in notes. `target` is T0–T5, `mechanism` is M0–M10. One primary label per axis. Use T0/M0 when genuinely unresolved. `unit_role`: PREDICATE, UNBOUNDED_AGGREGATE, QUANTIFIER_WRAPPER, UNDEFINED_HELPER.
- In `policy_completion.csv`, mark each policy DONE, fill the number of rows you annotated, and write your name in reviewer_name. Explicitly record zero checks if a policy contains none under the codebook. Do not skip any selected policy or replace it. Explain uncertainty in notes, without forcing a label.
- Keep the frozen codebook and sample unchanged. If you see a codebook flaw, note it and continue according to the frozen version; later revisions need a new evaluation sample. Do not reconcile with the other reviewer until both annotations and completion sheets have been submitted and frozen.
- Return both CSV files to the coordinator. Do not include the other reviewer's packet. The coordinator will match check units, measure agreement on original independent work, resolve differences without looking at model predictions, then compare the adjudicated reference against the locked classifier output.

Example of inspecting source line numbers: `nl -ba policies/task_135.rego` (substitute the actual task ID). No automatic suggestions are provided.
'''


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,default=Path('.'));p.add_argument('--output-dir',type=Path)
    p.add_argument('--confirm-codebook-frozen',action='store_true',help='Run only after team agrees to freeze the exact v1.1 codebook and sampling protocol.')
    args=p.parse_args()
    if not args.confirm_codebook_frozen:raise SystemExit('First ratify/freeze v1.1 and the sample protocol with your team, then pass --confirm-codebook-frozen.')
    root=args.repo.resolve();m=root/'audit/methodology';a=root/'audit/results/auto_v1_1';out=(args.output_dir or root/'audit/validation/independent_v1_1').resolve()
    if out.exists():raise SystemExit(f'Output exists: {out}; do not re-roll or overwrite review packets.')
    development={name:m/name for name in ('pilot_sample.csv','review_94_checks.csv','codebook_v1_1_decisions.csv')}
    exclusions=defaultdict(set)
    for name,path in development.items():
        for r in read_csv(path):exclusions[r['task_id']].add(name)
    data_path=root/'audit/data/data.csv';data=read_csv(data_path)
    assert len(data)==458 and len(exclusions)==71
    cb=m/'codebook_v1_1.md';assert '| T5 |' in cb.read_text() and '| M10 |' in cb.read_text()
    pred=a/'auto_check_classification_v1_1.csv';summary=a/'auto_summary_v1_1.json';policy_predictions=a/'auto_policy_classification_v1_1.csv';classifier=m/'classify_policies_v1_1.py';base=m/'classify_policies_v1.py'
    # Lock the exact inputs and predictions for later scoring; never copy labels to reviewer packets.
    s=json.loads(summary.read_text());assert s['policy_count']==458 and s['source_check_count']==5530 and s['codebook_sha256']==sha(cb) and s['v1_0_engine_sha256']==sha(base)
    prediction_rows=read_csv(policy_predictions);assert len(prediction_rows)==458
    prediction_hash={r['task_id']:r['sha256'] for r in prediction_rows}
    strata=defaultdict(list)
    for i,r in enumerate(data,1):
        task=f'task_{i:03d}';policy=root/'audit/policies'/f'{task}.rego'
        assert sha(policy)==prediction_hash[task],f'Source changed since predictions: {task}'
        if task not in exclusions:strata[int(r['Difficulty'])].append(task)
    assert set(strata)==set(range(1,7)) and sum(map(len,strata.values()))==387
    rng=random.Random(SEED);sample=[];stratum_summary=[]
    for h in sorted(strata):
        eligible=sorted(strata[h]);selected=sorted(rng.sample(eligible,PER_STRATUM))
        n=len(selected);N=len(eligible)
        stratum_summary.append(dict(difficulty=h,eligible=N,selected=n,inclusion_probability=n/N,design_weight=N/n))
        for task in selected:sample.append(dict(task_id=task,difficulty=h,eligible_in_stratum=N,sampled_in_stratum=n,inclusion_probability=n/N,design_weight=N/n,policy_sha256=prediction_hash[task]))
    assert len(sample)==30 and len({r['task_id'] for r in sample})==30 and not any(r['task_id'] in exclusions for r in sample)
    out.mkdir(parents=True,exist_ok=False)
    write_csv(out/'sample_manifest.csv',list(sample[0]),sample)
    write_csv(out/'excluded_development_policies.csv',['task_id','exclusion_sources'],[dict(task_id=k,exclusion_sources='|'.join(sorted(v))) for k,v in sorted(exclusions.items())])
    locked={str(p.relative_to(root)):sha(p) for p in [data_path,cb,pred,summary,policy_predictions,classifier,base,*development.values()]}
    protocol=dict(status='COORDINATOR_FREEZE_ASSERTED_BY_COMMAND_NOT_INDEPENDENT_VALIDATION',sampling_unit='whole policy',seed=SEED,sampling_algorithm='Python random.Random(seed).sample on sorted eligible IDs within each difficulty, fixed 5 per stratum, no replacement',all_policies=458,excluded_development_policies=71,eligible_policies=387,sampled_policies=30,strata=stratum_summary,locked_sha256=locked,scope='Estimates apply only to the 387 development-excluded policies. The exclusion is based on development use and is not a fully untouched preregistered benchmark; rare labels may have zero sample support. Do not claim population-wide accuracy.',scoring_plan='Match independently annotated units fairly before scoring. Report pairwise extraction agreement and label agreement on matched units, adjudicate without predictions, then compare extraction and labels against locked auto predictions. Use N_h/n_h policy weights for design-based population summaries; include misses/extra checks and report raw sample values. Zero-support labels are not estimable.')
    with (out/'validation_protocol.json').open('x',encoding='utf-8') as f:json.dump(protocol,f,indent=2,ensure_ascii=False);f.write('\n')
    for reviewer in ('A','B'):
        folder=out/f'reviewer_{reviewer}';folder.mkdir();policy_dir=folder/'policies';policy_dir.mkdir()
        shutil.copyfile(cb,folder/'codebook_v1_1.md')
        (folder/'README_REVIEW.md').write_text(INSTRUCTIONS,encoding='utf-8')
        write_csv(folder/'sample_manifest.csv',['task_id','difficulty','policy_sha256'],[{k:r[k] for k in ('task_id','difficulty','policy_sha256')} for r in sample])
        write_csv(folder/'annotations.csv',ANNOTATION_FIELDS,[])
        write_csv(folder/'policy_completion.csv',['task_id','status','annotation_count','reviewer_name','notes'],[dict(task_id=r['task_id'],status='PENDING',annotation_count='',reviewer_name='',notes='') for r in sample])
        for r in sample:
            name=r['task_id']+'.rego';shutil.copyfile(root/'audit/policies'/name,policy_dir/name)
        shutil.make_archive(str(out/f'reviewer_{reviewer}'),'zip',root_dir=folder)
    print('Frozen sample: 30 policies, 5 per difficulty; seed',SEED)
    for h in stratum_summary:print(f'Difficulty {h["difficulty"]}: {h["selected"]}/{h["eligible"]}, weight={h["design_weight"]:.1f}')
    print('Excluded 71 development policies; eligible frame 387.')
    print('Blind packets:',out/'reviewer_A.zip',out/'reviewer_B.zip')
    print('No automatic check rows, labels or predictions included in packets. Keep coordinator files private until both reviewers finish.')

if __name__=='__main__':main()
