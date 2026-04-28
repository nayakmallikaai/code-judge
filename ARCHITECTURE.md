# Architecture Overview

## System Design

The Code Judge is a hybrid evaluation system that combines **deterministic sandbox execution** with **LLM-based multi-criterion scoring**:

```
Client (Streamlit UI)
    ↓
FastAPI REST API
    ↓
Orchestrator
    ├→ Static Analyzer (security checks)
    ├→ Sandbox (execution)
    │   ├→ Docker container
    │   ├→ Language-specific runner (Python / Java)
    │   └→ Test harness
    ├→ Judge (LLM scorer)
    │   ├→ Anthropic API
    │   ├→ Rubrics
    │   └→ Prompts
    └→ Cache (SQLite)
```

## Components

### 1. **Sandbox** (`execution/sandbox.py`)
Isolated code execution environment using Docker with strict resource limits:

- **Memory**: 256MB
- **CPU**: 0.5 cores  
- **Network**: Disabled (none)
- **Filesystem**: Read-only (except `/tmp`)
- **Timeout**: 10 seconds per batch

Each submission runs in a fresh container with:
- No network access (prevents external calls)
- Memory limit (prevents infinite loops using memory)
- CPU limit (prevents compute-intensive DoS)
- Read-only filesystem (prevents file system writes)

**Security Violations**: Caught by static analyzer before sandbox execution (imports of `os`, `subprocess`, `eval`, `exec`, Java `Runtime.exec`, etc.)

### 2. **Static Analyzer** (`execution/static_checks.py`)
Pre-execution security validation:

- **Python**: AST-based detection of dangerous imports and function calls
- **Java**: Pattern-based detection of dangerous runtime operations and reflection

Returns list of violations with severity (`error` or `warning`). Errors halt execution.

### 3. **Language Runners** (`execution/runners/`)

#### Python (`python.py`)
- Validates syntax with built-in `compile()`
- Generates test harness that:
  - Embeds user code
  - Calls the solution function with unpacked test inputs
  - Captures results and exceptions
  - Outputs JSON results to stdout
- Subprocess-based local execution (can run in Docker or locally)

#### Java (`java.py`)
- Compiles code with `javac`
- Generates test harness without external dependencies:
  - Embeds test data as Java literals
  - Builds JSON output manually with `StringBuilder`
  - No `org.json.simple` dependency (not in `openjdk:21-slim` image)
- Subprocess-based execution via `java -cp` command

**Test Harness Pattern**:
1. Embed user's code/class
2. Loop over test cases
3. Call solution function/method with test input
4. Capture output, compare with expected
5. Output single JSON array on final line

### 4. **Judge** (`judge/judge.py`)
Claude (Anthropic) LLM-based multi-criterion scorer:

**Four Criteria**:
1. **Correctness Reasoning**: Does it solve the problem correctly?
2. **Efficiency**: Time/space complexity optimization
3. **Quality**: Code readability, organization, clarity
4. **Style**: Language conventions and idioms

**Evaluation Flow**:
1. For each criterion, build a prompt with:
   - Problem statement
   - Solution code
   - Test results
   - Rubric (1-5 point scale with descriptors)
2. Query LLM (parallel requests for all 4 criteria)
3. Parse JSON response: `{criterion, score (1-5), reasoning, confidence (0-1)}`
4. Return dict mapping criterion → JudgeScore
5. **Graceful Degradation**: If judge fails, continue with execution results only

**Prompts** (`judge/prompts/`):
- `correctness_reasoning.txt`: focuses on test results
- `efficiency.txt`: includes problem constraints
- `quality.txt`: code organization and clarity
- `style.txt`: language-specific conventions

**Rubrics** (`judge/rubrics.py`):
```
Score 1: Fundamental issues (compiles, logic errors, poor organization)
Score 2: Major issues (poor efficiency, consistency problems)
Score 3: Acceptable (some issues, edge cases missed)
Score 4: Good (minor optimizations possible, mostly idiomatic)
Score 5: Excellent (optimal or near-optimal, exemplary)
```

### 5. **Cache** (`core/cache.py`)
SQLite-backed persistent cache:

- **Key**: SHA256(problem_id + code + language)
- **Value**: Serialized EvaluationReport
- **Benefit**: Deduplication of identical submissions, reproducibility
- **Table**: `results(key TEXT PRIMARY KEY, report_json TEXT, created_at TEXT)`

### 6. **Orchestrator** (`core/orchestrator.py`)
Ties all components together:

1. Check cache (return early if hit)
2. Run static checks (abort if errors)
3. Execute in sandbox
4. Get judge scores (optional, graceful degradation)
5. Compute overall score:
   ```
   correctness = tests_passed / tests_total
   overall = 0.4*correctness + 0.2*efficiency + 0.2*quality + 0.2*style
   ```
6. Cache result

**Overall Score Formula**:
- 40% weight on test correctness
- 20% each on efficiency, quality, style (normalized from 1-5 to 0-1 scale)
- Falls back to test pass rate if judge unavailable

### 7. **API** (`app/api.py`)
FastAPI REST server:

- `GET /health` - health check
- `GET /problems` - list all problems
- `GET /problems/{problem_id}` - get problem details  
- `POST /evaluate` - evaluate code submission
- `GET /results/{cache_key}` - retrieve cached result

### 8. **UI** (`app/ui.py`)
Streamlit web interface:

- **Submit Tab**: Single problem evaluation with results visualization
- **Batch Tab**: Compare multiple solutions across sources/languages

## Data Flow

### Typical Evaluation Request

```
POST /evaluate
{
  "problem_id": "two-sum",
  "language": "python",
  "code": "...",
  "source": "gpt-4o"
}
    ↓
Orchestrator.evaluate()
    ├→ Check cache → (hit) return early
    ├→ StaticAnalyzer.check() → (pass) continue
    ├→ Sandbox.execute() 
    │   ├→ Load problem tests
    │   ├→ PythonRunner.run()
    │   │   ├→ Compile check
    │   │   ├→ Generate harness
    │   │   ├→ Execute via subprocess
    │   │   └→ Parse JSON results
    │   └→ return ExecutionResult
    ├→ Judge.judge()
    │   ├→ Build 4 prompts (parallel)
    │   ├→ Call OpenAI API for each
    │   └→ return dict[criterion → JudgeScore]
    ├→ Compute overall_score
    └→ Store in cache + return EvaluationReport
```

### Failure Paths

**Static Check Fails** → Return 0.0 overall score, no execution
**Sandbox Fails** → ExecutionResult with error status, judge still runs if enabled
**Judge Fails** → Continue with execution-only evaluation, graceful degradation
**Cache Write Fails** → Silently continue (cache is optimization, not critical)

## Problem Definition

Each problem directory contains:

- `problem.md` - Problem statement (markdown)
- `tests.json` - Test cases with inputs and expected outputs
- `input_spec.json` - Metadata for harness generation:
  - `function_name`: Name of solution function/method
  - `params`: List of parameters with types
  - `return_type`: Output type
  - `compare_mode`: How to compare results (`array_equal`, `float_epsilon`, etc.)
- `reference/solution.py` - Python reference solution
- `reference/solution.java` - Java reference solution

**Type System**:
- Primitive: `int`, `float`, `bool`, `str`
- Collections: `int_array`, `float_array`, `str_array`, `int_matrix`, `str_matrix`
- Complex: `linked_list`, `binary_tree` (array-represented with nulls)

## Deployment

### Docker Compose
```yaml
api:          FastAPI server (port 8000)
              - Connects to Docker daemon for sandbox
              - Mounts cache volume
              
ui:           Streamlit server (port 8501)
              - Calls API server
              - Mounts cache volume
              
(Requires ANTHROPIC_API_KEY environment variable)
```

### Local Development
```bash
# Terminal 1: API
uvicorn app.api:app --reload --port 8000

# Terminal 2: UI
streamlit run app/ui.py --server.port=8501
```

## Testing

- `tests/test_sandbox.py` - Sandbox execution tests (Python runner, static analysis)
- `tests/test_judge.py` - Judge scoring, rubric formatting, parallel evaluation

All test use `MockLLMClient` to avoid API calls. Run with:
```bash
pytest tests/ -v
```

## Extensibility

### Add a New Problem
1. Create `problems/{problem_id}/` directory
2. Add `problem.md`, `tests.json`, `input_spec.json`
3. Add reference solutions in `reference/solution.{py,java}`
4. System automatically loads via `core/problems.py`

### Add a New Language
1. Create `execution/runners/{language}.py` extending `Runner`
2. Implement `compile()` and `run()` methods
3. Implement `_generate_harness()` to handle test data
4. Update `core/orchestrator.py` to dispatch to new runner
5. Update `StaticAnalyzer` to check for unsafe patterns in that language

### Swap LLM Provider
1. Create new `LLMClient` subclass in `judge/llm_client.py`
2. Implement `complete(prompt, temperature)` and `get_cost_usd()`
3. Update config to use new provider
4. Works seamlessly with rest of system

## Performance Considerations

- **Cache Hit** (~5ms): Database lookup + deserialization
- **Execution Only** (~500-2000ms): Sandbox + test harness
- **Full Pipeline** (~3-5s): Execution + Judge (3-4 parallel API calls @ 1-2s each)
- **Parallel Judgment**: 4 criteria evaluated in parallel, not sequentially

## Security Notes

1. **Sandbox Isolation**: Docker + resource limits + network disabled
2. **Static Analysis**: Pre-execution checks catch obvious attacks
3. **Read-only FS**: User code cannot write files outside `/tmp`
4. **Memory Limit**: Prevents malloc-bombs
5. **CPU Limit**: Prevents infinite loops from consuming resources
6. **Timeout**: 10s per batch prevents indefinite hangs

Limitations:
- Doesn't prevent clever timing attacks
- Side-channel attacks possible with timing measurements
- Requires Docker for isolation; not suitable for untrusted users on shared systems
