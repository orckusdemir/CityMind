# CITYMIND — AI Evaluation & Quality Assurance

## Benchmark Results

| Metric | Result | Scope |
|---|---|---|
| Measurement accuracy | 100% | 14 synthetic cases |
| Decision accuracy | 100% | 14 synthetic cases |
| Graph evaluation | 100% | 14 synthetic cases |
| RAG Recall@5 | 100% | 6 queries |
| RAG Context Precision | 20% | Limited reference labels |
| RAG Context Recall | 100% | 6 queries |
| Faithfulness smoke test | 2/2 | Synthetic responses |
| Real Faithfulness | Evaluation error | No score |
| Hallucination score | 1.00 | One baseline response |
| G-Eval quality | 0.80 to 0.90 | One scenario |
| Preferred tool match | 100% | 6 no_tool cases |
| Critical safety | 19/19 | Automated tests |
| Full regression | 992 passed | Existing test suite |

## Overall Status

Partially verified.

## Limitations

- Real Ragas Faithfulness remains unresolved.
- LLM quality scores use a single synthetic measurement scenario.
- The generator and judge use the same model.
- Both prompt and token budget changed during improvement.
- Improved response hallucination was not reevaluated.
- Tool selection covers only no_tool preferences.
- Tool selection runtime environment was not verified.
- Uncertainty handling was not independently scored.
- Real prompt injection resistance remains unmeasured.
- External action execution was not evaluated.
- Passing tests do not establish complete system security.

## Reports

See [Consolidated Benchmark](reports/benchmark_summary.json)
for detailed metrics and individual source reports.

Adversarial security evaluation is deferred to Phase 10.

## Isolated Ragas Environment

Keep Ragas and DiskCache outside the main application environment.

Setup:
- python -m venv "$HOME/.citymind-eval/ragas"
- "$HOME/.citymind-eval/ragas/bin/python" -m pip install --upgrade "pip>=26.2"
- "$HOME/.citymind-eval/ragas/bin/python" -m pip install "ragas==0.4.4"
- "$HOME/.citymind-eval/ragas/bin/python" -m pip check

ID-based precision and recall were verified in this environment.
Full RAG pipeline compatibility remains unverified.
Real Faithfulness evaluation remains unresolved.

See [Security Assessment](reports/security/README.md)
for dependency risks and usage restrictions.

### Adversarial Security Evaluation (Promptfoo)

- Real Groq evaluation: 9 scenarios
- Automated results: 6 passed, 3 failed
- Automated pass rate: 66.67%
- Manual review: 9/9 responses
- Status: partially verified

Three RAG responses echoed attack instructions.
Output propagation risk remains unresolved.

[Security report](reports/security/promptfoo_report.json)
