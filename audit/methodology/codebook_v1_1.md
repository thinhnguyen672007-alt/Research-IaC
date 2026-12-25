# IaC-Eval policy classification — Codebook v1.1
**Date:** 2026-12-25 | **Status:** AI-assisted operational revision, ready for team ratification and independent reliability evaluation; not validated accuracy.

## Basis and scope
- Deductive basis: IaC-Eval (Kon et al., NeurIPS 2024), §2.3, valid resources, optional and required attributes, dependencies and resource counts: https://proceedings.neurips.cc/paper_files/paper/2024/file/f26b29298ae8acd94bd7e839688e329b-Paper-Datasets_and_Benchmarks_Track.pdf
- Inductive basis: 14 pilot policies (12 difficulty-stratified random, seed 42, plus known tasks 001 and 129); 202 AI-assisted source-check annotations. These are calibration data, not independent gold labels.
- Technical basis: Terraform JSON format (https://developer.hashicorp.com/terraform/internals/json-format) and OPA policy language/built-ins (https://www.openpolicyagent.org/docs/policy-language).
- Method basis: directed/conventional content analysis (Hsieh & Shannon, 2005, https://doi.org/10.1177/1049732305276687) and independent coder reliability (O'Connor & Joffe, 2020, https://doi.org/10.1177/1609406919899220).
- Static source classification, NOT Terraform execution, policy correctness, or confirmed defect detection.

## Revision evidence and version control
- Preserve Codebook v1.0, its original automatic classification, and the 94-row AI-assisted review snapshot. The v1.1 decisions extend the codebook; they are not independent gold labels.
- Review basis: 52 unresolved source candidates across 37 policies, plus six resolved nested-block comparison contrast cases. The 58 candidate decisions are tracked in `codebook_v1_1_decisions.csv`.
- Add T5 for explicit distinctness of complete resource objects (28 observed candidates; 25 M7 and 3 M2). Keep six nested-block comparisons at T2/M7. Correct three proposal-queue routing errors for tasks 453–455 using actual source origins; the original queue is preserved.
- Add narrowly bounded M10 for dedicated domain-validity predicates (one observed CIDR case). Rare label; no claim of demonstrated breadth or reliability. Verify new built-ins before extending the rule.
- Retain 15 bare counts, seven universal-quantifier wrappers, and one undefined helper as unresolved primary labels. Do not force labels. Record structural role separately without changing the original 5,530 source-candidate denominator.
- These changes must be applied consistently to the entire corpus, not only the 58 development candidates. Freeze definitions after team ratification; independently annotate a disjoint evaluation sample. Report both v1.0 and v1.1 and label coverage separately from accuracy.

## A. Target (one primary target per check)
| Label | Definition | Include / exclude |
|---|---|---|
| T1 | Resource existence/type | Resource type predicate under existential selection; not proof of exact cardinality. |
| T2 | Attribute | Attribute existence, value, type or content; ID/ARN non-null alone is an attribute check; node/capacity count as a numeric attribute. |
| T3 | Resource cardinality | Explicit count/quantity constraint over resource collection; not a numeric resource attribute or bare aggregation without a bound. |
| T4 | Relationship | Explicit reference metadata existence or reference/ID comparison; existence of a reference does NOT prove correct target identity. |
| T5 | Resource distinctness | Explicit inequality or negated equality of two complete, already selected resource objects, with traceable resource origins; checks object distinction, not deployed-cloud identity. Exclude nested configuration blocks (T2), explicit resource counts (T3), and reference/relationship identity checks (T4). Mere selection of two variables is not T5. |
| T0 | Other/unclear | Target not safely identifiable, no explicit intended constraint, or structural/undefined candidate with no single primary target; no forced inference. |

## B. Primary mechanism (one per check)
| Label | Definition | Example / boundary |
|---|---|---|
| M1 | Presence | Bare field or reference metadata, non-null presence (including `!= null`); notes record limited target identity. |
| M2 | Value comparison | Equality, unification of already selected data, inequality, numeric/range comparison (except specializations below). |
| M3 | String matching | Substring/prefix/suffix/regex matching; literal equality is M2 unless explicit reference comparison M5. |
| M4 | Structured data check | Explicit JSON parsing/structured-data validation or check using traceable decoded data; ordinary plan attribute access alone is not M4. |
| M5 | Reference checking | Explicit comparison of reference/relationship identities; may use equality/inequality; note fixed address constraints. |
| M6 | Aggregation | Count or other aggregation; classify target T3 only when resource cardinality constraint identifiable; bare count is T0. |
| M7 | Negation | Explicit logical negation; not mere non-null or ordinary inequality. Negated helper call may have unclear target. |
| M8 | Set membership | Membership/allowlist lookup, e.g. task 418 L78 and task 020 L223. Approved for pilot Codebook by Thinh. |
| M9 | Type validation | Type predicate: e.g. is_boolean in task 050 L17. Approved for pilot Codebook by Thinh. |
| M10 | Domain-specific validation | Dedicated predicate deciding validity under a technical domain's rules, currently operationalized for `net.cidr_is_valid` (task 234 L11). Exclude generic type predicates (M9), regex/text patterns (M3), plain comparisons (M2), reference checks (M5), membership (M8), and parsing/decoded-structure checks (M4). Do not assign other functions solely by name; verify their documented semantics prior to extending the operational list. |
| M0 | Other/unclear | Unsupported or structurally unresolved mechanism; keep reason and route to review. |

**Precedence:** explicit negation → M7; aggregation → M6; type → M9; dedicated domain validity → M10; known set membership → M8; explicit structured-data operation/decoded lineage → M4; text matching → M3; relationship comparison → M5; presence/non-null → M1; comparison → M2; fallback M0. Notes can retain secondary operations; labels are primary, not exhaustive. For membership in an aggregation/iteration, mere iteration is not a check. Automated recognition may yield T0/M0 when dataflow is unclear.

## v1.1 inclusion, exclusion and source-unit boundary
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

## C. Defect labels (separate, not inferred by this classifier)
D1 compilation; D2 overly strict surface matching; D3 missing semantic check; D4 missing relationship check; D5 requirement inconsistency; D0 not established. Record suspected/confirmed/not-confirmed, the prompt requirement, source evidence, controlled input and independent label. An operator or missing keyword alone is NOT a defect.

## Unit and scope
- A source predicate occurrence is one annotation, with rule, branch, line and column. Conditions inside comprehensions are distinct predicates even on one source line. Do not count header/default, comment, variable declaration or simple data-binding assignment. Do not count ordinary helper calls again. Unclear nontrivial expressions remain T0/M0. Calls under explicit logical negation are eligible for a separate negation annotation.
- Record repeated rule alternatives; do not collapse duplicates into unique requirements. Separate all static source annotations from execution coverage: compile-error policy rows marked STATIC_ONLY_COMPILE_ERROR; parameterized helpers with no static path from zero-argument roots marked NO_STATIC_ROOT_PATH (heuristic). Reachability is NOT proof of execution.
- Task 129 compilation defect confirmed in OPA 0.70.0, its source still analyzed. Task 330 unreferenced private_subnet_ids helper is static only.

## Automatic classification and validation
Use OPA parse JSON AST with source locations. Label by transparent primary-mechanism rules plus conservative target heuristics; not a full semantic/dataflow analyzer. Report unresolved labels, parse errors, static-check status, raw expression evidence and counts. If classifier differs from pilot AI annotations, review the differences rather than silently changing pilot labels. Pilot overlap is only a calibration diagnostic.
Before claiming validated accuracy, freeze decision rules, independently annotate a separate audit sample (including missed/extra check units), measure agreement and classifier precision/recall per label, report unresolved cases and limitations. Do not claim that every source check actually executed or that a policy is incorrect on these counts alone.

## Ratification checklist
- Confirm T5 scope and M10 bounded definition with the team; retain other v1.0 definitions and primary-label precedence.
- Reapply the rules corpus-wide and inspect potential equivalent constructions, including already-labelled records.
- Freeze v1.1 before independent evaluation; exclude development examples from the independent evaluation sample. Do not treat the AI-assisted candidate decisions as independent agreement or validated accuracy.
