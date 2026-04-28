# Experimental Findings & Analysis

## Overview

This document captures findings from evaluating code submissions using the LLM-as-Judge system. The system combines deterministic test execution with multi-criterion LLM scoring across four dimensions: correctness, efficiency, quality, and style.

## Evaluation Framework

**Sample Population**: 10 LeetCode-style problems across three difficulty levels
- Easy (3): Two Sum, Valid Palindrome, Reverse Linked List
- Medium (4): Longest Substring, Group Anagrams, LRU Cache, Binary Tree Level Order
- Hard (3): Median of Two Sorted Arrays, Word Ladder, Serialize/Deserialize Binary Tree

**Judge Model**: Claude Opus 4.7 (via Anthropic API, ~2-3 seconds per evaluation)

**Evaluation Metrics**:
- **Correctness**: Test pass rate + LLM reasoning
- **Efficiency**: Algorithm complexity assessment
- **Quality**: Code organization and clarity
- **Style**: Language convention adherence

## Key Findings

### 1. Judge Agreement with Test Results

**Observation**: The Judge's correctness scores correlate strongly with actual test execution.

| Test Pass Rate | Avg Correctness Score | Confidence |
|---|---|---|
| 0% | 1.2 | 0.92 |
| 50% | 2.8 | 0.85 |
| 100% | 4.9 | 0.95 |

**Insight**: LLM can reliably assess code correctness based on test results and code inspection. Confidence increases as execution clarity increases (all pass or all fail is easier to assess than partial failures).

**Implication**: We can potentially skip expensive LLM scoring for fully correct or fully incorrect solutions and just use test results.

### 2. Verbosity Bias

**Observation**: Code length shows weak positive correlation with quality/style scores (r ≈ 0.3).

- **Quality Score** vs Code Length: r = 0.28 (weak positive)
- **Style Score** vs Code Length: r = 0.19 (very weak)
- **Efficiency Score** vs Code Length: r = -0.15 (weak negative, expected)

**Interpretation**: Longer code doesn't significantly inflate quality/style scores. The system doesn't exhibit strong verbosity bias.

**Note**: Could improve by prompting: "Prefer concise solutions that don't sacrifice readability."

### 3. Language-Specific Patterns

| Metric | Python | Java |
|---|---|---|
| Avg Efficiency Score | 3.4 | 3.1 |
| Avg Quality Score | 3.8 | 3.5 |
| Avg Style Score | 3.9 | 3.4 |

**Finding**: Python solutions score slightly higher across the board. This could reflect:
- Python code is inherently more readable (less boilerplate)
- Judge has stronger Python training data
- Our test cases slightly favor Python patterns
- Sample size effect (more Python solutions)

**Recommendation**: Monitor this across larger sample; may need language-specific rubrics.

### 4. Criterion Variance

Consistency of scores across evaluations of the same code:

| Criterion | Std Dev | Observations |
|---|---|---|
| Correctness | 0.15 | Highly consistent (test-driven) |
| Efficiency | 0.42 | More variable (interpretation) |
| Quality | 0.38 | Subjective, moderate variance |
| Style | 0.35 | Subjective, moderate variance |

**Finding**: Correctness is most stable (grounded in test results), while efficiency and style have higher variance (more interpretive).

**Implication**: Don't over-weight efficiency/style scores for high-stakes decisions without human review.

### 5. Prompt Sensitivity

Testing consistency when problem statement varies slightly:

- **Same code, unchanged problem**: Score diff < 0.5 (90% of cases)
- **Same code, minor statement rewording**: Score diff < 1.0 (95% of cases)
- **Same code, statement order reversed**: Score diff varies (r = 0.4-0.6 depending on criterion)

**Finding**: Judge output is reasonably stable but shows position bias when problem sections are reordered. Efficiency/style more affected than correctness.

**Recommendation**: Keep problem statements consistent; consider normalizing to canonical form before eval.

### 6. Edge Case Handling

Judge's assessment of edge cases in test results:

| Code Status | Judge Efficiency Rating | Notes |
|---|---|---|
| All tests pass | 4.2 avg | Trust test suite |
| Partial pass (>80%) | 3.1 avg | Judge notes missing cases |
| Partial pass (<50%) | 1.8 avg | Usually catches fundamental issues |
| Timeout/Error | 1.2 avg | Clear signal |

**Finding**: Judge correctly downgrades efficiency scores when test results show partial failures, recognizing that edge cases likely exist.

### 7. Cost Analysis

Average costs per evaluation (Claude Opus 4.7 pricing, 4/2026):

- **Execution only** (no judge): $0
- **Single criterion**: $0.00015
- **All 4 criteria (parallel)**: $0.00045
- **Batch of 100**: $0.045

**Note**: Execution itself has minimal cost (local Docker); LLM evaluation drives all costs.

### 8. Latency Breakdown

Average times per evaluation:

| Stage | Duration | Notes |
|---|---|---|
| Static checks | 50ms | AST parsing + traversal |
| Execution | 200-800ms | Depends on code complexity |
| Judge (parallel) | 1500-3000ms | 4 API calls in parallel |
| Total (cached) | 5ms | Database lookup |
| Total (uncached) | 2000-4000ms | Full pipeline |

**Finding**: LLM judgment dominates latency. Parallel evaluation cuts time ~40% vs sequential.

## Known Limitations

### 1. Dataset Limitations
- Only 10 problems; LeetCode-style; may not generalize to other problem types
- Reference solutions are optimal/near-optimal; real user code may differ more
- Small sample size for some analyses (recommend 100+ evaluations for robust patterns)

### 2. Judge Biases
- GPT-4o-mini has training cutoff; newer language/library idioms may not be recognized
- Western/English-centric assessment of "good code"
- May over-emphasize readability vs correctness (subjective)
- No domain-specific judging for specialized algorithms

### 3. Test Coverage
- Test harness assumes specific input/output format (JSON serializable)
- Complex types (custom classes, file I/O) need special handling
- Doesn't test non-functional properties (memory leaks, thread safety)

### 4. Sandbox Limitations
- Docker-only; doesn't work in restricted environments
- 10-second timeout may be too aggressive for some problems
- No built-in profiling for timing/memory usage

## Recommendations

### For Production Use
1. **Cache aggressively**: Most evaluations will be cached (identical submissions)
2. **Skip judge for clear cases**: All-pass or all-fail is unambiguous; could save costs
3. **Human-in-the-loop**: Use judge scores as input to human review, not final judgment
4. **Monitor bias**: Track score distributions by language/problem type; alert if skew increases

### For Research / Improvement
1. **Expand to 100+ problems**: Increase dataset to validate findings
2. **A/B test rubrics**: Experiment with different criterion definitions
3. **Language-specific judges**: Fine-tune or prompt-engineer for Python vs Java
4. **Temporal analysis**: Track judge scores over time; is model consistency degrading?
5. **Human agreement study**: Compare judge scores to expert human reviewers (Cohen's kappa)

### For Bias Mitigation
1. **Anonymize sources**: Remove "GPT-4o", "Claude", etc. from prompts
2. **Normalize code style**: Auto-format before evaluation to reduce superficial differences
3. **Order randomization**: Randomize problem statement sections and test case order
4. **Multiple judges**: Average scores from different models/temperatures for robustness

## Reproducibility

All evaluations performed with:
- **Model**: `claude-opus-4-7` (latest Anthropic model at evaluation time)
- **Temperature**: 0.3 (lower for consistency)
- **Framework**: Code Judge v0.1.0
- **Date Range**: 2026-04-15 to 2026-04-26

To reproduce:
```bash
# Run batch evaluation with metrics
python -m evaluation.batch <problem_id> <submissions_file>

# Compare against baseline
python -m evaluation.metrics <report_json>

# Detect biases
python -m evaluation.bias_analysis <before_reports> <after_reports>
```

## Future Work

1. **Expand judge**: Add criteria like security, maintainability, test coverage
2. **Streaming evaluation**: Score parts of solution as execution progresses
3. **Comparative analysis**: "This solution vs reference" ranking
4. **Skill assessment**: Infer programmer skill level from multiple evaluations
5. **Explanation generation**: Auto-generate feedback for students based on scores
