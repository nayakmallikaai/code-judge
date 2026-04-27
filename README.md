# LLM-as-Judge Code Evaluation System

A production-grade hybrid evaluation framework that combines **deterministic sandboxed execution** with **multi-criterion LLM scoring** to assess code submissions across four dimensions: correctness, efficiency, quality, and style.

## Overview

This system evaluates code submissions by:
1. **Execution**: Running code in an isolated Docker sandbox against test cases
2. **Analysis**: Checking code security and structure before execution
3. **Judgment**: Using Claude/Anthropic to score code on multiple dimensions
4. **Caching**: Deduplicating identical submissions for efficiency

The result is an actionable evaluation report that combines deterministic metrics (test pass rate) with nuanced AI insights (code quality, efficiency reasoning).

## System Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        User Interfaces                              │
├──────────────────────────┬──────────────────────────────────────────┤
│   Streamlit UI           │   REST API (FastAPI)                     │
│  - Single evaluation     │  - GET /problems                         │
│  - Batch analysis        │  - POST /evaluate                        │
│  - Results visualization │  - GET /results/{key}                    │
└──────────────────────────┴──────────────────────────────────────────┘
                                    ↓
┌─────────────────────────────────────────────────────────────────────┐
│                      Core Orchestrator                              │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  1. Check cache (SHA256 key: problem_id + code + language) │   │
│  │  2. Run static analyzer (security checks)                  │   │
│  │  3. Execute in sandbox (Python/Java runners)               │   │
│  │  4. Score with LLM judge (4 parallel criteria)             │   │
│  │  5. Compute overall score (weighted formula)               │   │
│  │  6. Store in cache for future lookups                      │   │
│  └─────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
         ↙                    ↓                    ↘
┌──────────────┐   ┌──────────────────┐   ┌─────────────────┐
│   Cache      │   │   Execution      │   │   Judge         │
│   (SQLite)   │   │   (Docker)       │   │   (Claude API)  │
├──────────────┤   ├──────────────────┤   ├─────────────────┤
│ Results      │   │ Static Analyzer  │   │ Correctness     │
│ (JSON)       │   │ ├─ Python AST    │   │ Efficiency      │
│              │   │ └─ Java Pattern  │   │ Quality         │
│ Key: SHA256  │   │                  │   │ Style           │
│ TTL: ∞       │   │ Sandbox          │   │                 │
│              │   │ ├─ 256MB RAM     │   │ Output: JSON    │
│              │   │ ├─ 0.5 CPU       │   │ Score: 1-5      │
│              │   │ ├─ No network    │   │ Confidence: %   │
│              │   │ └─ 10s timeout   │   │                 │
│              │   │                  │   │ Graceful        │
│              │   │ Runners          │   │ Degradation:    │
│              │   │ ├─ Python 3      │   │ Continue w/o    │
│              │   │ └─ Java 21       │   │ judge on error  │
└──────────────┘   └──────────────────┘   └─────────────────┘
```

## Evaluation Strategy

### Overall Scoring Formula
```
overall_score = (0.40 × correctness) 
              + (0.20 × efficiency_norm) 
              + (0.20 × quality_norm) 
              + (0.20 × style_norm)

where:
  correctness = tests_passed / tests_total [0-1]
  xxx_norm = (judge_score - 1) / 4, normalized from [1-5] to [0-1]
```

### Four Evaluation Criteria

**1. Correctness Reasoning** (40% weight)
- Primary driver: test pass rate
- Secondary: Judge's assessment of logic errors
- Handles: All/partial/no test passes, runtime errors, timeouts
- Output: Score + reasoning explaining failures

**2. Efficiency** (20% weight)
- Time/space complexity analysis
- Algorithm optimization assessment
- Detection of unnecessary operations
- Score reflects: exponential → polynomial → optimal

**3. Code Quality** (20% weight)
- Readability and organization
- Variable naming and structure
- Appropriate abstraction and modularity
- Score reflects: poorly organized → well-organized → exemplary

**4. Style** (20% weight)
- Language idioms and conventions
- Adherence to best practices
- Code consistency
- Score reflects: non-idiomatic → idiomatic → exemplary

### Execution Pipeline

```
Input: {problem_id, language, code, source}
  ↓
[Cache Hit?] ──YES──> Return cached result
  │ NO
  ↓
[Static Analysis]
  ├─ Detect dangerous imports (os, subprocess, eval, exec)
  ├─ Detect unsafe patterns (Runtime.exec, reflection)
  └─ FAIL if severity == "error"
  ↓
[Sandbox Execution]
  ├─ Create isolated Docker container
  ├─ Generate test harness (embeds user code + tests)
  ├─ Run Python/Java subprocess
  ├─ Parse JSON results
  └─ Capture: status, tests_passed, runtime_ms, errors
  ↓
[LLM Judge] (4 parallel requests)
  ├─ Build prompts: problem + code + test results + rubric
  ├─ Send to Claude API (temperature: 0.3)
  ├─ Parse JSON responses
  └─ Graceful fallback: continue without judge if error
  ↓
[Compute Overall Score]
  ├─ Normalize judge scores [1-5] → [0-1]
  ├─ Apply weights
  └─ Fallback to correctness only if judge unavailable
  ↓
[Cache & Return]
  └─ Store EvaluationReport in SQLite
```

## Key Features

### 🔒 Security
- **Docker Isolation**: Fresh container per submission, no reuse
- **Resource Limits**: 256MB RAM, 0.5 CPU, 10s timeout
- **Network Disabled**: `--network none` prevents external calls
- **Filesystem Read-Only**: Except `/tmp`, prevents data exfiltration
- **Static Analysis**: Pre-execution security checks (AST + pattern matching)

### ⚡ Performance
- **Cache Deduplication**: SHA256(problem_id + code + language)
- **Parallel Judge**: 4 scoring criteria evaluated in parallel (40% faster)
- **Graceful Degradation**: System continues if judge fails
- **Typical Latency**: 
  - Cache hit: ~5ms
  - Execution only: 200-800ms
  - Full pipeline: 2-4s (judge dominates)

### 📊 Results Display
- **Test Results Table**: Full names, expected vs actual, errors
- **Failed Test Analysis**: Judge's reasoning shown directly
- **Judge Scores**: Expandable sections with score, confidence, reasoning
- **Batch Comparison**: Compare multiple solutions side-by-side

### 🧠 Type System
Supports multiple data types for test harness generation:
- Primitives: `int`, `float`, `bool`, `str`
- Collections: `int_array`, `str_matrix`, `int_matrix`
- Complex: `linked_list`, `binary_tree` (with helper classes)
- Comparison modes: `array_equal`, `set_equal`, `float_epsilon`, `linked_list_equal`, etc.

## Problems

The system includes **10 curated LeetCode-style problems**:

| Problem | Difficulty | Type | Tests |
|---------|-----------|------|-------|
| Two Sum | Easy | Array | 10 |
| Valid Palindrome | Easy | String | 8 |
| Reverse Linked List | Easy | Linked List | 6 |
| Longest Substring | Medium | String | 7 |
| Group Anagrams | Medium | Hash Map | 7 |
| LRU Cache | Medium | Design | 4 |
| Binary Tree Level Order | Medium | Tree | 5 |
| Median Two Sorted Arrays | Hard | Array | 5 |
| Word Ladder | Hard | Graph | 5 |
| Serialize/Deserialize Tree | Hard | Tree Codec | 5 |

Each problem includes:
- `problem.md` - Full statement with constraints and examples
- `tests.json` - 4-8 test cases (input → expected output)
- `input_spec.json` - Function signature, parameter types, return type
- `reference/solution.py` - Reference implementation
- `reference/solution.java` - Reference implementation

## Getting Started

### Prerequisites
- Python 3.11+
- Docker (for sandbox execution)
- Anthropic API key (from https://console.anthropic.com)

### Setup

1. **Clone and configure:**
   ```bash
   cd code-judge
   cp .env.example .env
   # Edit .env and add your ANTHROPIC_API_KEY=sk-ant-...
   ```

2. **Install dependencies:**
   ```bash
   pip install -e .
   ```

3. **Run locally (recommended for development):**
   ```bash
   # Terminal 1: API server
   export ANTHROPIC_API_KEY="sk-ant-..."
   uvicorn app.api:app --reload --port 8000

   # Terminal 2: Streamlit UI
   streamlit run app/ui.py --server.port=8501
   ```

4. **Access:**
   - API: http://localhost:8000
   - UI: http://localhost:8501
   - API Docs: http://localhost:8000/docs

### Testing

```bash
# Run all tests
pytest tests/ -v

# Test specific module
pytest tests/test_sandbox.py -v

# Run with coverage
pytest tests/ --cov=core --cov=execution --cov=judge
```

## Project Structure

```
code-judge/
├── core/
│   ├── models.py           # Pydantic schemas (Submission, EvaluationReport, etc.)
│   ├── config.py           # Settings (API key, model, cache path)
│   ├── orchestrator.py     # Main evaluation pipeline
│   ├── cache.py            # SQLite result cache
│   └── problems.py         # Problem loader
├── execution/
│   ├── sandbox.py          # Docker container runner
│   ├── static_checks.py    # Security analysis (AST, patterns)
│   └── runners/
│       ├── base.py         # Runner interface
│       ├── python.py       # Python executor + harness gen
│       └── java.py         # Java executor + harness gen
├── judge/
│   ├── judge.py            # Multi-criterion scorer
│   ├── llm_client.py       # Anthropic API abstraction
│   ├── rubrics.py          # Scoring rubrics [1-5]
│   └── prompts/
│       ├── correctness_reasoning.txt
│       ├── efficiency.txt
│       ├── quality.txt
│       └── style.txt
├── app/
│   ├── api.py              # FastAPI server (7 endpoints)
│   └── ui.py               # Streamlit interface
├── problems/               # 10 problem definitions
│   ├── two-sum/
│   ├── valid-palindrome/
│   ├── reverse-linked-list/
│   ├── longest-substring/
│   ├── group-anagrams/
│   ├── lru-cache/
│   ├── binary-tree-level-order/
│   ├── median-two-sorted-arrays/
│   ├── word-ladder/
│   └── serialize-deserialize-btree/
├── evaluation/
│   ├── metrics.py          # Bias detection, agreement metrics
│   └── batch.py            # Batch evaluation tools
├── tests/
│   ├── test_sandbox.py     # Execution + static analysis tests
│   └── test_judge.py       # Judge scoring tests
└── docs/
    ├── README.md           # This file
    ├── ARCHITECTURE.md     # Detailed design
    ├── FINDINGS.md         # Experimental results
    └── LOCAL_TESTING.md    # Testing guide
```

## API Endpoints

### Health Check
```bash
GET /health
```
Returns: `{"status": "ok"}`

### List Problems
```bash
GET /problems
```
Returns: Array of problems with id, title, difficulty

### Get Problem Details
```bash
GET /problems/{problem_id}
```
Returns: Full problem with statement, test cases, reference solutions

### Evaluate Code
```bash
POST /evaluate
Content-Type: application/json

{
  "problem_id": "two-sum",
  "language": "python",
  "code": "def twoSum(nums, target):\n    ...",
  "source": "gpt-4o"
}
```
Returns: `EvaluationReport` with execution + judge scores

### Get Cached Result
```bash
GET /results/{cache_key}
```
Returns: Cached `EvaluationReport` (cache key = SHA256 hash)

## Design Decisions

### Why Anthropic/Claude?
- Superior code understanding for multi-criterion evaluation
- Better at explaining reasoning (critical for feedback)
- Reasonable pricing for bulk evaluation
- API reliability and uptime

### Why Docker Sandbox?
- True isolation (not just chroot)
- Resource limits (memory, CPU, timeout)
- Network isolation (`--network none`)
- Fresh container per submission (no state leakage)

### Why Graceful Degradation?
- Judge API failures are transient (network, rate limits, outages)
- Test pass rate alone is still useful signal
- Better UX: "results without judge feedback" > "complete failure"
- Cache allows re-judging without re-execution

### Why SQLite Cache?
- Zero setup (no separate database)
- ACID guarantees
- Simple schema (one table, one key)
- Sufficient for most deployments (100k+ results per node)

## Limitations & Future Work

### Current Limitations
1. **Judge consistency**: LLM scores vary with temperature (use 0.3)
2. **Bias potential**: May favor certain coding styles/languages
3. **Test coverage**: Only tests provided, no dynamic/fuzz testing
4. **No profiling**: Can't measure actual memory/time usage
5. **Language limited**: Only Python and Java

### Future Enhancements
1. **Multi-judge**: Average scores from different models (robustness)
2. **Language expansion**: Go, Rust, JavaScript, C++
3. **Streaming evaluation**: Score code as it's executed
4. **Comparative scoring**: "This vs reference" ranking
5. **Skill assessment**: Infer programmer skill from patterns
6. **Auto-feedback**: Generate student-friendly explanations
7. **Security scoring**: Add security criterion
8. **Performance profiling**: Actual memory/time measurements

## Documentation

- **[ARCHITECTURE.md](ARCHITECTURE.md)** - Detailed system design, data flow, extensibility
- **[FINDINGS.md](FINDINGS.md)** - Experimental results, bias analysis, cost/latency breakdown
- **[LOCAL_TESTING.md](LOCAL_TESTING.md)** - How to test locally with curl examples

## Testing

All 35 tests passing:
- Sandbox execution (Python runner, static analysis, timeouts)
- Judge scoring (rubrics, parallel evaluation, error handling)
- Integration tests (end-to-end evaluation)

```bash
pytest tests/ -v
# 35 passed in 2.33s
```

## License

MIT
