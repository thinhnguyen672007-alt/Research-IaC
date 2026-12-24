# Pilot codebook addendum (proposal; not ratified)

These are AI-assisted annotations prepared from the team's pinned 458-row CSV.
They require independent human review. Do not use them as inter-rater agreement
data before independent review.

## Coding refinements to review
- Primary mechanism per check: M1 for presence/non-null, even when implemented
  using != null; M2 for substantive value comparison (including unification);
  M5 for explicit comparison of resource references; notes record secondary
  comparison, negation, or exact string implementation. M3 means substring,
  prefix, or other string-pattern checking, not all string equality.
- T4/M1 when the expression checks explicit references metadata for presence
  only; this does not establish target identity. If only an ID/ARN field is
  present or non-null, use T2/M1. T4/M5 for actual reference comparisons.
- T3 means cardinality of resources, not a numeric capacity attribute.
- M6 includes aggregation. Task 050 line 9 contains a bare count around a
  comprehension: record outer aggregate as T0/M6 (no explicit quantity
  constraint) and the 3 inner predicates separately at the same source line.
  Whether count enforces nonzero needs OPA test; do not treat as confirmed error.
- M8_candidate: set membership/allowlist. Examples: task 418 line 78,
  task 020 line 223. Candidate pending agreement.
- M9_candidate: type validation (is_boolean and similar type predicates).
  Example: task 050 line 17. Candidate pending agreement.
- Count each uncommented predicate occurrence, not unique requirements.
  Do not count wrapper/helper calls a second time or assignments/iteration
  statements as check predicates. Distinguish repeated rule alternatives.
- Static coverage only: task 129 does not compile; its 10 visible checks
  are annotated as STATIC_ONLY_COMPILE_ERROR, not executed checks.
  Task 330 lines 72–74 form an unreferenced parameterized helper; marked
  INACTIVE_HELPER and kept as source annotations; exclude from active-check
  counts if reporting active evaluator behavior.
- The pilot sample is not a representative estimate of 458 policies.

## Candidate findings to investigate (not automatic defect labels)
| Task | Evidence | Status |
|---|---|---|
| 001 | Lines 31–32 match log permission strings; 40–42 exact reference addresses; name values not all explicitly validated. | Suspected; compare prompt and controlled mutations. |
| 020 | Lines 105 substring trust check; 148–164 literal setting references; no distinct-index constraint for subnet/environment pairs. | Suspected; test invariance, presence and identity requirements. |
| 050 | Line 9 bare count over a comprehension; line 17 checks Boolean type, not true; no pizza-specific intent constraint seen in source. | Suspected; evaluate empty/filter input and compare prompt. |
| 060 | Line 25 checks presence of dynamic_partitioning_configuration, not its enabled value. | Static gap observed; dynamic defect needs test. |
| 067 | Lines 25–28 presence checks; role index reused across configuration/planned_values; trust string test. | Suspected; test alternative order and reference correctness. |
| 129 | Line 12 calls commented-out scaling_group_valid; Prompt/Intent disagree on On-Demand vs Spot. | Compilation defect and text mismatch confirmed on team's OPA 0.70.0; semantic impact not measured. |
| 159 | Lines 17–18 check Lambda type; comment mentions file name/handler but has no corresponding check. | Static gap observed; mutate handler/file and assess. |
| 169 | Lines 11–12 compare requested node type and replication factor; comment line 7 refers to a different service. | Comment inconsistency, not a demonstrated evaluator defect. |
| 330 | Lines 49 and 51 require 50 and 5.7 vs prompt 5GB and 8.4.3; private_subnet_ids helper unreferenced. | Text mismatch confirmed; test actual plan and independent labels. |
| 430 | Lines 27–31 and 55–57 do not count multiple subnets/associations or compare their target identities. | Static gap observed; dynamic defect needs test. |
| 452 | Lines 13,16 only test subnet_id/allocation_id non-null; no explicit public-connectivity check. | Static gap observed; evaluate provider defaults and mutations. |

This addendum does not replace Codebook v0.1. Revise and freeze a new version
after human reviewers agree, then validate automatic classification on an
independent sample.
