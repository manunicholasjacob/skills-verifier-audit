# Precision check of the frozen test tags (25 Dec 2026, before any trial data was downloaded or read)

Stratified sample, 15 test functions per tag, `random.Random(20261226)`, read from the cleaned verifier
source (asserts shown by the sampling script). Judged by a large language model (Claude). Question per test: does the tag
match what the test checks (form of the output vs correctness of its content)?

| tag | agrees | main failure mode |
|---|---|---|
| contract | 5/15 | `len(errors) == 0` after a domain validation loop matches the completeness pattern (weighted-gdp-calc, manufacturing-codebook-normalization, reserves-at-risk-calc); domain checks phrased as membership (`expected in detected`, `'flight' not in ...`); environment integrity (debug-trl-grpo) |
| domain | 10/15 | format and structure checks phrased as comparisons (`decimal_places <= 5`, `formula_count >= 10`, `has_data >= 25`, `re.match(pattern, content)`) |
| mixed | about 6/15 | pure schema checks that compare to an `expected` name (`headers == EXPECTED_HEADERS`, `columns == expected_columns`) land here; several are pure domain |
| other | mostly domain | `_exists()` helpers and format checks (`$` wrapping, valid JSON) missed |

Verdict: the automatic tagger is not valid at test level (contract precision about one in three). Per the
pre-registration the frozen tags are not edited; instead the primary analysis of Experiment B is amended
before any data is read (see PREREG_B.md, Amendment 1) to use labels made from the verifier source by a large language model.
