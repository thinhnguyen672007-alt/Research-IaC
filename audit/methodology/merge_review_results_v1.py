#!/usr/bin/env python3
"""Merge reviewed labels into a new, traceable snapshot. Never edit auto results."""
import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def write_csv(path, rows):
    with path.open('x', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path('.'))
    parser.add_argument('--output-dir', type=Path)
    args = parser.parse_args()
    root = args.repo.resolve()
    results = root / 'audit/results'
    auto_path = results / 'auto_check_classification_v1.csv'
    policy_path = results / 'auto_policy_classification_v1.csv'
    review_path = root / 'audit/methodology/review_94_checks.csv'
    out = (args.output_dir or results / 'reviewed_v1').resolve()
    if out.exists():
        raise SystemExit(f'Output already exists: {out}; choose a new output directory.')
    auto, policies, review = map(read_csv, (auto_path, policy_path, review_path))
    key = lambda r: (r['task_id'], r['check_id'])
    assert len(auto) == 5530 and len({key(r) for r in auto}) == 5530
    assert len(policies) == 458 and len({r['task_id'] for r in policies}) == 458
    assert len(review) == 94 and len({key(r) for r in review}) == 94
    lookup = {key(r): r for r in review}
    assert set(lookup) == {key(r) for r in auto if r['label_status'] == 'NEEDS_REVIEW'}
    assert all(r['review_status'] == 'AI_ASSISTED_REVIEW' and r['reviewer'] for r in review)
    assert all(r['review_target'] in {f'T{i}' for i in range(5)} and r['review_mechanism'] in {f'M{i}' for i in range(10)} for r in review)
    def unclear(r):
        return r['target'] == 'T0' or r['mechanism'] == 'M0'
    assert all(unclear(r) == (r['label_status'] == 'NEEDS_REVIEW') for r in auto)
    merged = []
    for r in auto:
        q = lookup.get(key(r))
        if q is not None:
            assert all(q[k] == v for k, v in r.items()), f'Source mismatch: {key(r)}'
        x = dict(r)
        x.update(original_target=r['target'], original_mechanism=r['mechanism'],
                 original_label_status=r['label_status'], review_status='NOT_IN_REVIEW_SAMPLE',
                 reviewer='', review_reason='', label_changed='NO')
        if q is not None:
            x.update(target=q['review_target'], mechanism=q['review_mechanism'],
                     reviewer=q['reviewer'], review_reason=q['review_reason'], review_status=q['review_status'])
            x['label_status'] = 'REVIEWED_AI_ASSISTED_UNCLEAR' if unclear(x) else 'REVIEWED_AI_ASSISTED_COMPLETE'
            x['label_changed'] = 'YES' if (x['target'], x['mechanism']) != (r['target'], r['mechanism']) else 'NO'
        merged.append(x)
    by_policy = defaultdict(list)
    for r in merged:
        by_policy[r['task_id']].append(r)
    assert set(by_policy) == {r['task_id'] for r in policies}
    new_policies = []
    for p in policies:
        checks = by_policy[p['task_id']]
        assert len(checks) == int(p['check_count'])
        x = {k:v for k,v in p.items() if k != 'needs_review_count'}
        x.update(original_target_tags=p['target_tags'], original_mechanism_tags=p['mechanism_tags'],
                 original_needs_review_count=p['needs_review_count'],
                 reviewed_check_count=sum(r['review_status']=='AI_ASSISTED_REVIEW' for r in checks),
                 changed_label_count=sum(r['label_changed']=='YES' for r in checks),
                 unresolved_label_count=sum(unclear(r) for r in checks))
        x['target_tags'] = '|'.join(sorted({r['target'] for r in checks}))
        x['mechanism_tags'] = '|'.join(sorted({r['mechanism'] for r in checks}))
        assert int(p['needs_review_count']) == sum(r['original_label_status']=='NEEDS_REVIEW' for r in checks)
        new_policies.append(x)
    comparison = []
    def add(scope, metric, before, after):
        comparison.append(dict(scope=scope, metric=metric, before=before, after=after, change=round(after-before, 6)))
    total = len(auto)
    old_unclear, new_unclear = sum(map(unclear, auto)), sum(map(unclear, merged))
    old_unresolved_policies = len({r['task_id'] for r in auto if unclear(r)})
    new_unresolved_policies = len({r['task_id'] for r in merged if unclear(r)})
    add('checks','total',total,len(merged))
    add('checks','complete_labels',total-old_unclear,total-new_unclear)
    add('checks','unresolved_labels',old_unclear,new_unclear)
    add('checks','complete_label_coverage_pct',round(100*(total-old_unclear)/total,6),round(100*(total-new_unclear)/total,6))
    add('policies','total',len(policies),len(new_policies))
    add('policies','with_unresolved_labels',old_unresolved_policies,new_unresolved_policies)
    add('policies','all_source_checks_have_complete_labels',len(policies)-old_unresolved_policies,len(policies)-new_unresolved_policies)
    for field, prefix, n in [('target','T',5),('mechanism','M',10)]:
        a, b = Counter(r[field] for r in auto), Counter(r[field] for r in merged)
        for i in range(n):
            label = f'{prefix}{i}'
            add(f'checks_by_{field}',label,a[label],b[label])
            tag_field = field+'_tags'
            add(f'policies_by_{field}',label,sum(label in p[tag_field].split('|') for p in policies),sum(label in p[tag_field].split('|') for p in new_policies))
    summary = dict(status='AI_ASSISTED_REVIEW_SNAPSHOT_NOT_INDEPENDENTLY_VALIDATED',
        input_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (auto_path,policy_path,review_path)},
        policy_count=len(policies),source_check_count=total, review_rows=len(review),
        labels_changed=sum(r['label_changed']=='YES' for r in merged),
        labels_unchanged_in_review=sum(r['review_status']=='AI_ASSISTED_REVIEW' and r['label_changed']=='NO' for r in merged),
        review_complete_labels=sum(r['label_status']=='REVIEWED_AI_ASSISTED_COMPLETE' for r in merged),
        review_unresolved_labels=sum(r['label_status']=='REVIEWED_AI_ASSISTED_UNCLEAR' for r in merged),
        compile_status=dict(Counter(r['compile_status'] for r in policies)),
        source_scope=dict(Counter(r['source_scope'] for r in merged)),
        comparison=comparison,
        limitations='AI-assisted review is not an independent accuracy measurement. T0/M0 remain legitimate unresolved codebook boundaries. Counts are static source predicates, not unique requirements, runtime checks, or defects.')
    out.mkdir(parents=True, exist_ok=False)
    write_csv(out/'reviewed_check_classification_v1.csv',merged)
    write_csv(out/'reviewed_policy_classification_v1.csv',new_policies)
    write_csv(out/'before_after_v1.csv',comparison)
    with (out/'reviewed_summary_v1.json').open('x',encoding='utf-8') as f:
        json.dump(summary,f,ensure_ascii=False,indent=2); f.write('\n')
    print(f'Reviewed {len(review)} checks; changed {summary["labels_changed"]} label pairs.')
    for r in comparison[:7]:
        print(f'{r["scope"]}.{r["metric"]}: {r["before"]} -> {r["after"]} (delta {r["change"]:+})')
    print(f'Saved 4 files in {out}. Original inputs untouched.')

if __name__ == '__main__':
    main()
