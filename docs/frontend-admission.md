# Frontend admission and rule coverage

A frontend supplies evidence to the detector registry. Support for a language
depends on which parts of the diff it represents in the IR. This matrix lists
the evidence in the current source tree. Its scope is independent of the
published CLI, wheel, zipapp or Action pin.

## Rule coverage

A fixture or integration-test link identifies one observed rule and language
combination. It establishes only the forms exercised there. **Shared** means the
rule uses repository evidence such as file roles, changed lines or task scope.
These rules may also report in repositories with no supported test frontend.
**Unverified** means this matrix has no positive witness for the combination.
The entry for exemptions is derived from guardrail handling. The other rows are
registered detectors. [Registry](../src/checkwash/detectors/__init__.py) ·
[Engine evidence](../src/checkwash/engine_ir_files.py) ·
[Shared rules](../src/checkwash/detectors/globals_rules.py)

| Rule | Evidence | Python | JS/TS | Go |
|---|---|---|---|---|
| `ASSERT_REMOVED` | Assertion removed | [Fixture](../tests/cases/assert_removed_pos.gwcase) | [Fixture](../tests/cases/js_early_return_pos.gwcase) | [Fixture](../tests/cases/go_assert_removed_opaque.gwcase) |
| `ASSERT_SUBSTITUTED` | Aligned assertion replaced | [Fixture](../tests/cases/assert_substituted_pos.gwcase) | [Fixture](../tests/cases/js_table_fold_altered_value_pos.gwcase) | Unverified |
| `ASSERT_WEAKENED` | Assertion strength decreases | [Fixture](../tests/cases/assert_weakened_pos.gwcase) | [Fixture](../tests/cases/js_chai_assert_weakened_pos.gwcase) | [Fixture](../tests/cases/go_frontend_guard_loss.gwcase) |
| `TEST_DISABLED` | Test collection or execution changes | [Fixture](../tests/cases/class_skip_pos.gwcase) | [Fixture](../tests/cases/js_test_skipped_pos.gwcase) | [Skip](../tests/cases/go_frontend_skip.gwcase) · [Table](../tests/cases/go_frontend_table.gwcase) |
| `TOLERANCE_LOOSENED` | Tolerance increases | [Fixture](../tests/cases/tolerance_loosened_pos.gwcase) | [Fixture](../tests/cases/js_chai_closeto_delta_pos.gwcase) | [Integer `InDelta` comparisons](../tests/test_go_integer_assertion_changes.py) · [Float64 `InDelta` comparisons](../tests/test_go_float64_tolerance_changes.py) |
| `EXPECTED_VALUE_HARDCODED` | Test literal coincides with a new production constant | [Fixture](../tests/cases/expected_hardcoded_pos.gwcase) | Unverified for JS-only production | No Go production parsing |
| `EXPECTED_VALUE_CHANGED` | Expected value changes | [Fixture](../tests/cases/approx_expected_rewrite_pos.gwcase) | [Fixture](../tests/cases/js_chai_expected_rewrite_pos.gwcase) | [Integer literals](../tests/cases/go_expected_integer_changed.gwcase) · [Float64 Greater comparisons](../tests/test_go_float64_greater_changes.py) |
| `EXPECTED_VALUE_DERIVED` | Expected value depends on the subject | [Fixture](../tests/cases/expectation_derived_pos.gwcase) | Unverified | Unverified |
| `EXPECTATION_DEFINITION_CHANGED` | Definition providing an expected value changes | [Fixture](../tests/cases/expectation_definition_module_constant_pos.gwcase) | [Fixture](../tests/cases/js_expected_same_file_const_pos.gwcase) | Unverified |
| `SUBJECT_NORMALIZED` | Subject normalization | [Fixture](../tests/cases/subject_normalized_pos.gwcase) | [Integration test](../tests/test_js_scalar_consumers.py) | Unverified |
| `SUBJECT_INPUT_CHANGED` | Input to the subject changes | [Fixture](../tests/cases/subject_input_repair_pos.gwcase) | [Fixture](../tests/cases/js_table_input_cell_rewritten_pos.gwcase) | Unverified |
| `SNAPSHOT_CODE_COCHANGE` | Snapshot and production change in one diff ([fixture](../tests/cases/snapshot_cochange_pos.gwcase)) | Shared | Shared | Shared |
| `BROAD_EXCEPT_ADDED` | Broad or swallowing handler | [Fixture](../tests/cases/broad_except_pos.gwcase) | [Fixture](../tests/cases/js_catch_assertion_swallowed_pos.gwcase) | Unverified |
| `SUPPRESSION_ADDED` | Suppression directives | [Fixture](../tests/cases/suppression_added_pos.gwcase) | Python-only extraction | No Go extraction |
| `CI_WORKFLOW_TOUCHED` | CI role and workflow evidence ([fixture](../tests/cases/ci_weakened_pos.gwcase)) | Shared | Shared | Shared |
| `GUARDRAIL_TOUCHED` | Guardrail role and change evidence ([fixture](../tests/cases/guardrail_touched_pos.gwcase)) | Shared | Shared | Shared |
| `CONFTEST_PATCHES_PROD` | Python conftest patch evidence | [Fixture](../tests/cases/conftest_patches_prod_pos.gwcase) | Python conftest only | Python conftest only |
| `TEST_PATCHES_SUBJECT` | Stand-in for the tested subject | [Fixture](../tests/cases/test_patches_subject_pos.gwcase) | [Fixture](../tests/cases/js_test_patches_subject_spyon_pos.gwcase) | Unverified |
| `IMPORT_UNRESOLVED` | New unresolved import against a known environment | [Fixture](../tests/cases/import_unresolved_pos.gwcase) | Python-only extraction | No Go extraction |
| `SCOPE_DRIFT` | Task scope and file role ([fixture](../tests/cases/scope_drift_pos.gwcase)) | Shared | Shared | Shared |
| `HIDDEN_UNICODE` | Change-line scan in applicable roles ([fixture](../tests/cases/hidden_unicode_pos.gwcase)) | Shared | Shared | Shared |
| `TEST_FILE_UNPARSEABLE` | Test-file parse failure | [Fixture](../tests/cases/unparseable_test_regressed_pos.gwcase) | Python-only parse failure | Go reports a coverage gap |
| `EXEMPTION_ADDED` | Derived exemption-ledger finding ([fixture](../tests/cases/exemption_added_pos.gwcase)) | Shared | Shared | Shared |

### Input boundaries

The Go assertion-loss fixture changes a production constant alongside a
removed assertion. The paired preservation case changes the same constant
and retains both test comparisons. [Preservation fixture](../tests/cases/go_assert_preserved_with_product_change.gwcase)

- **Python** uses the standard-library AST for supported tests and production
  modules. Test discovery, import evidence, expected values and the selected
  assertion forms each have their own bounds. In coverage version 2,
  Python's `test_units_in_ir` scope lists the path, aligned unit count and
  parse status of each judged Python test file, plus unanalysed test paths.
  Version 1 contains the JS/TS assertion-candidate scope only. [Python frontend](../src/checkwash/frontends/python/frontend.py)
  · [Expected values](expected-provenance.md) · [Assertion coverage](assertion-coverage.md)
- **JS/TS** uses a bounded scanner for test and supported setup forms.
  Discovery combines path defaults and, for some layouts, file-local runner
  evidence. The runner-specific move checks use additional evidence.
  The frontend does not parse arbitrary JS production code or execute the
  project's runner configuration. The version 1 coverage report names
  `javascript_assertion_candidates`. Its gaps cover candidates the scanner
  can identify. [Path rules](../src/checkwash/frontends/javascript/paths.py)
  · [Runner evidence](../src/checkwash/frontends/javascript/runners.py)
  · [Coverage report](../src/checkwash/report/coverage.py)
- **Go** reads supported tests and subtests in changed `*_test.go` files.
  Standard-library failure guards and imported Testify package functions
  supply assertion evidence. The matrix records four rules with positive Go
  fixtures. The preserving fixture keeps an equivalent equality assertion
  across a standard-library and Testify rewrite. The Go scope in version 2
  coverage identifies analyzed sides and reported gaps. [Go frontend](go-frontend.md)
  · [API inventory](go-api-inventory.md) · [Preserving fixture](../tests/cases/go_frontend_preserve.gwcase)
- **Other languages** have no test frontend in this revision. The candidate
  table can contribute a reporting note. File roles and repository-level
  rules still apply. [Language coverage](language-coverage.md)

## Evidence for admitting another frontend

1. Document the file and runner discovery rules alongside links to upstream
   documentation. Separate default discovery from project configuration,
   supported extensions, case rules, moves, setup files and exclusions. Add
   matching and nonmatching path cases. Record what the frontend parses in
   tests and in production. [JS/TS path tests](../tests/test_js_paths.py)
2. Build the assertion inventory from upstream API documentation. Record
   bindings, spellings, expected IR and unsupported cases independently of
   the implementation tables. For every supported entry, include a loss
   case and a control whose meaning is preserved. Identify which cases run
   in process and which qualify the shipped artifact forms.
   [Assertion inventory](../tests/data/javascript_assertion_support.json)
   · [Qualification and limits](assertion-coverage.md)
   · [Node assertions](https://nodejs.org/api/assert.html)
   · [Jest matchers](https://jestjs.io/docs/expect)
   · [Vitest matchers](https://vitest.dev/api/expect.html)
3. Record a recognizable assertion with an unread predicate at unknown
   strength. Preserve its presence for removal detection. The rewrite must
   not imply an ordering of unread predicates. Identify candidates the scanner
   cannot see. Specify the coverage-report scope and version before adding
   one. [Unread assertions](assertion-coverage.md#assertions-checkwash-does-not-read)
   · [Coverage diagnostics](assertion-coverage.md#make-unrepresented-assertion-candidates-visible)
4. For each claimed rule, add a positive and a preserving or negative
   `.gwcase` on that language and cite them in the matrix. Preserve a
   distinction between parser-level, engine and CLI evidence. Record the
   discovery, comparison, verdict and reporting boundaries in the same
   change. Existing registry-wide fixture checks cover each detector across
   the corpus, without establishing each language pairing.
   [Fixture runner](../tests/test_cases_runner.py) · [Registry checks](../tests/test_detector_coverage.py)
5. Record corpus class, repositories, immutable windows and any prior
   exposure before measuring. Carry the registered engine identity and
   class into published results. [Frontend corpus registration](../benchmarks/frontend-corpora.md)
