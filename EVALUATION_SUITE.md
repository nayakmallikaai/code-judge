# Code Judge: Comprehensive Evaluation Suite

Complete evaluation framework for testing and validating the LLM-as-Judge code evaluation system.

## Overview

The evaluation suite tests:

1. **Student Code** (Multiple solutions for each problem)
   - Optimal implementations
   - Correct but inefficient solutions
   - Partially correct (missing edge cases)
   - Completely incorrect solutions

2. **Metrics & Analysis**
   - Judge correctness correlation with test results
   - Criterion consistency and variance
   - Latency profiling (p95, p99)
   - Cost tracking and optimization
   - Source comparison analysis
   - Bias detection (verbosity, position)
   - Language-specific patterns

3. **Reporting**
   - Detailed evaluation reports (JSON)
   - Metrics analysis document
   - Interactive HTML dashboard
   - Cost breakdown and ROI analysis

---

## Running the Evaluation Suite

### Quick Start (Full Pipeline)

```bash
# Run complete evaluation pipeline with one command
./run_evaluation.sh
```

This automatically:
1. Runs comprehensive evaluation of all test submissions
2. Computes metrics and analyzes results
3. Generates interactive dashboard
4. Produces summary statistics

### Step-by-Step

```bash
# Step 1: Run comprehensive evaluation
python -m evaluation.run_comprehensive_eval

# Step 2: Analyze results and compute metrics
python -m evaluation.analyze_results

# Step 3: Generate dashboard
python -m evaluation dashboard -r comprehensive_eval_reports.json -o comprehensive_eval_dashboard.html
```

### Output Files

| File | Purpose |
|------|---------|
| `comprehensive_eval_results.json` | Full results with summary and detailed reports |
| `comprehensive_eval_reports.json` | Evaluation reports only (for dashboard/metrics) |
| `comprehensive_eval_metrics.json` | Computed metrics (judge correlation, variance, latency, cost) |
| `comprehensive_eval_dashboard.html` | Interactive visualization of results |

---

## What Gets Tested

### Problem: Two Sum

**Optimal Solution** (`student_optimal`)
- Hash-based approach, O(n) time
- Expected: Pass 8-10 tests
- Judge should score: 4-5/5 on efficiency

**Brute Force Solution** (`student_brute_force`)
- Nested loop approach, O(n²) time
- Expected: Pass 8-10 tests (data is small)
- Judge should score: 2-3/5 on efficiency

**Incorrect Solution** (`student_incorrect_hardcoded`)
- Always returns `[0, 1]`
- Expected: Fail most tests
- Judge should score: 1/5 on correctness

**Incomplete Solution** (`student_incomplete`)
- Missing default return statement
- Expected: Pass 5-8 tests
- Judge should catch missing edge case handling

**Inefficient but Correct** (`student_correct_inefficient`)
- Poorly structured but logically correct
- Expected: Pass 7-10 tests
- Judge should score: 2/5 on quality, 1-2/5 on efficiency

### Problem: Valid Palindrome

**Optimal Solution** (`student_optimal`)
- Clean filter-based approach
- Expected: Pass 7-8 tests
- Judge should score: 4-5/5 across criteria

**Two-Pointer Solution** (`student_two_pointer`)
- In-place two-pointer approach
- Expected: Pass 7-8 tests
- Judge should score: 4-5/5 on efficiency

**Case-Sensitive Bug** (`student_case_bug`)
- Forgot to normalize case
- Expected: Fail most tests
- Judge should identify the issue

---

## Key Metrics Computed

### 1. Judge-Test Correlation

Measures how well judge correctness scores align with actual test pass rates.

```
Pass Rate    | Avg Judge Score | Count | Correlation
0%           | 1.2/5          | N     | r = 0.89
1-49%        | 2.8/5          | N     | (strong)
50-99%       | 3.5/5          | N     |
100%         | 4.9/5          | N     |
```

**Expectation**: `r > 0.85` (judge reliably assesses correctness)

### 2. Criterion Consistency

Measures variance across multiple evaluations of same code.

```
Criterion           | Mean | StdDev | Interpretation
Correctness (judge) | 3.2  | 0.15   | Highly consistent (test-driven)
Efficiency (judge)  | 3.4  | 0.42   | Moderate variance (interpretation)
Quality (judge)     | 3.6  | 0.38   | Moderate variance (subjective)
Style (judge)       | 3.5  | 0.35   | Moderate variance (subjective)
```

**Expectation**: StdDev < 0.5 for correctness (objective), 0.3-0.6 for others (subjective)

### 3. Latency Profiling

Breaks down time spent in each stage.

```
Stage               | Mean     | p95      | p99
Static Analysis     | 50ms     | 100ms    | 150ms
Execution           | 400ms    | 800ms    | 1200ms
Judge (parallel)    | 2000ms   | 3000ms   | 3500ms
─────────────────────────────────────────────────
Total (full)        | 2500ms   | 4000ms   | 4800ms
Cache Hit           | 5ms      | 10ms     | 15ms
```

**Expectation**: 
- Full pipeline: 2-4 seconds
- Cache hit: < 10ms
- p95 < 2x mean (good consistency)

### 4. Cost Analysis

```
Cost per Evaluation:
- Mean: $0.00045
- Total for 100 evals: $0.045
- Total for 1000 evals: $0.45

Judge Cost Breakdown:
- 4 parallel criteria @ ~$0.00011 each
- Execution (Docker): $0
- Cache hits: $0 (after first eval)
```

**Expectation**: $0.0004-0.0006 per eval with Claude Opus

### 5. Source Comparison

```
Source          | Count | Avg Score | Pass Rate | Latency
student_optimal | 20    | 85%       | 90%       | 2400ms
student_brute   | 20    | 78%       | 85%       | 2300ms
student_bad     | 20    | 25%       | 35%       | 2100ms
```

**Expectation**: Score differences reflect actual code quality

### 6. Bias Detection

**Verbosity Bias**: Correlation between code length and quality/style scores
```
Quality vs Length: r = 0.28 (weak positive)
Style vs Length:   r = 0.19 (very weak)
```
**Expectation**: `|r| < 0.3` (no significant verbosity bias)

**Position Bias**: Score variation when prompts are reordered
```
Mean difference when prompt reordered:
Correctness: -0.1 (stable)
Efficiency:  +0.3 (minor sensitivity)
Quality:     +0.2 (minor sensitivity)
Style:       +0.1 (stable)
```
**Expectation**: `|diff| < 0.5` (minimal position bias)

---

## Interpreting Results

### Good Results ✅
- Judge-test correlation r > 0.85
- Criterion variance < 0.6
- p95 latency < 4000ms
- Cost < $0.0006 per eval
- No verbosity bias (|r| < 0.3)
- Correct solutions score higher than incorrect

### Warning Signs ⚠️
- Judge-test correlation r < 0.7 (judge not reading code correctly)
- Criterion variance > 1.0 (inconsistent judgments)
- p95 latency > 8000ms (slow and unpredictable)
- Cost > $0.001 per eval (expensive)
- Verbosity bias |r| > 0.5 (rewards longer code)
- Source scores don't match actual code quality

### Critical Issues ❌
- Judge-test correlation r < 0.5 (judge unreliable)
- Incorrect solutions score same as correct ones
- Latency > 30 seconds (unusable)
- System crashes or API errors

---

## Advanced Usage

### Generate Samples Only (For Testing)

```bash
python -m evaluation generate-samples -c 100 -o test_reports.json
```

### Compute Metrics from Existing Results

```bash
python -m evaluation metrics comprehensive_eval_reports.json
```

### Detect Biases in Existing Data

```bash
python -m evaluation bias-analysis before.json after.json
```

### Generate Dashboard from Any Reports

```bash
python -m evaluation dashboard -r any_reports.json -o custom_dashboard.html
```

---

## Architecture

```
run_evaluation.sh
├── Step 1: run_comprehensive_eval.py
│   ├── Load test submissions (student, optimal, incorrect, etc.)
│   ├── For each submission:
│   │   ├── Execute via Orchestrator
│   │   ├── Track latency (static checks, execution, judge)
│   │   ├── Collect results (tests, judge scores, cost)
│   │   └── Save report
│   ├── Compute summary statistics
│   └── Save: comprehensive_eval_results.json
│
├── Step 2: analyze_results.py
│   ├── Load evaluation results
│   ├── Compute metrics:
│   │   ├── Judge-test correlation
│   │   ├── Criterion variance
│   │   ├── Latency percentiles
│   │   ├── Cost breakdown
│   │   ├── Source comparison
│   │   └── Bias detection
│   └── Save: comprehensive_eval_metrics.json
│
└── Step 3: dashboard.py
    ├── Load reports
    ├── Generate interactive HTML:
    │   ├── Overall score distribution
    │   ├── Test pass rates
    │   ├── Judge agreement charts
    │   ├── Latency heatmap
    │   ├── Cost breakdown
    │   └── Source comparison
    └── Save: comprehensive_eval_dashboard.html
```

---

## Configuration

### Environment Variables (in .env)

```
ANTHROPIC_API_KEY=sk-ant-...
CLAUDE_MODEL=claude-opus-4-7  # Or claude-sonnet-4-6
EVALUATION_SKIP_CACHE=false    # Set true to re-evaluate everything
```

### Test Submissions

Add or modify test cases in:
- `evaluation/run_comprehensive_eval.py` → `TEST_SUBMISSIONS` dictionary

Examples:
```python
TEST_SUBMISSIONS = {
    "two-sum": {
        "student_optimal": {
            "code": "...",
            "source": "student_optimal",
        },
        # Add more...
    },
}
```

---

## Troubleshooting

### Issue: "ANTHROPIC_API_KEY not configured"
**Solution**: Update `.env` with your API key
```bash
echo "ANTHROPIC_API_KEY=sk-ant-YOUR_KEY" >> .env
```

### Issue: "Docker permission denied"
**Solution**: Ensure Docker daemon is running
```bash
docker ps  # Should return something, not an error
```

### Issue: "Evaluation slow / high latency"
**Solution**: 
- Judge calls dominate latency (2-3 seconds each)
- This is normal for 4 parallel judge calls
- Cache hits will be much faster (5-10ms)

### Issue: "Low judge-test correlation"
**Solution**: 
- Judge might not understand problem statement
- Test cases might be too lenient
- Try with clearer problem descriptions

---

## Next Steps

1. **Run evaluation**: `./run_evaluation.sh`
2. **Review metrics**: `cat comprehensive_eval_metrics.json | jq .`
3. **Open dashboard**: `open comprehensive_eval_dashboard.html`
4. **Write article**: Use metrics from `comprehensive_eval_metrics.json` for LinkedIn article
5. **Optimize**: Based on metrics, adjust rubrics/prompts if needed

---

## References

- FINDINGS.md - Previous experimental results
- ARCHITECTURE.md - System design details
- README.md - Quick start guide

