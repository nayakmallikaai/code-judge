# Local Testing Guide

## Prerequisites

```bash
# Install dependencies
pip install -e .

# Ensure you have Docker running
docker ps  # Should work without errors

# Set up environment
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY
```

## 1. Run Tests

```bash
# Run full test suite
pytest tests/ -v

# Run specific test file
pytest tests/test_sandbox.py -v

# Run specific test
pytest tests/test_sandbox.py::TestPythonRunner::test_passing_solution -v

# Run with coverage
pytest tests/ --cov=core --cov=execution --cov=judge
```

## 2. Start the API Server

### Option A: Development Mode (with auto-reload)
```bash
# Terminal 1
cd /Users/mallikanayak/AI_WORK/code-judge
export ANTHROPIC_API_KEY="sk-ant-your-key-here"
uvicorn app.api:app --reload --port 8000
```

### Option B: Docker Container
```bash
docker-compose up api
```

**Verify API is running:**
```bash
curl http://localhost:8000/health
# Should return: {"status":"ok"}
```

## 3. Start the Streamlit UI

```bash
# Terminal 2
cd /Users/mallikanayak/AI_WORK/code-judge
export API_URL="http://localhost:8000"
streamlit run app/ui.py --server.port=8501
```

Then open: http://localhost:8501

## 4. Test API Endpoints

### 4a. List All Problems
```bash
curl http://localhost:8000/problems | jq .
```

Expected output:
```json
[
  {
    "id": "two-sum",
    "title": "Two Sum",
    "difficulty": "easy"
  },
  ...
]
```

### 4b. Get Problem Details
```bash
curl http://localhost:8000/problems/two-sum | jq .
```

### 4c. Evaluate Python Code (Simple Solution)
```bash
curl -X POST http://localhost:8000/evaluate \
  -H "Content-Type: application/json" \
  -d '{
    "problem_id": "two-sum",
    "language": "python",
    "code": "def twoSum(nums, target):\n    seen = {}\n    for i, num in enumerate(nums):\n        complement = target - num\n        if complement in seen:\n            return [seen[complement], i]\n        seen[num] = i\n    return []",
    "source": "user"
  }' | jq .
```

### 4d. Evaluate Incorrect Code (Should fail tests)
```bash
curl -X POST http://localhost:8000/evaluate \
  -H "Content-Type: application/json" \
  -d '{
    "problem_id": "two-sum",
    "language": "python",
    "code": "def twoSum(nums, target):\n    return [0, 1]  # Wrong!",
    "source": "test"
  }' | jq .
```

### 4e. Evaluate Java Code
```bash
curl -X POST http://localhost:8000/evaluate \
  -H "Content-Type: application/json" \
  -d '{
    "problem_id": "two-sum",
    "language": "java",
    "code": "class Solution {\n    public int[] twoSum(int[] nums, int target) {\n        java.util.Map<Integer, Integer> seen = new java.util.HashMap<>();\n        for (int i = 0; i < nums.length; i++) {\n            int complement = target - nums[i];\n            if (seen.containsKey(complement)) {\n                return new int[]{seen.get(complement), i};\n            }\n            seen.put(nums[i], i);\n        }\n        return new int[]{};\n    }\n}",
    "source": "test"
  }' | jq .
```

### 4f. Get Cached Result
After running an evaluation, get the cache key and retrieve it:
```bash
# Cache key is SHA256(problem_id + code + language)
# Example key (would be computed from your submission)
curl http://localhost:8000/results/abc123... | jq .
```

## 5. Test Individual Components

### 5a. Test Problem Loading
```python
from core.problems import load_problem, list_problems

# List all problems
problems = list_problems()
print(f"Found {len(problems)} problems")

# Load a specific problem
problem = load_problem("two-sum")
print(f"Problem: {problem.title}")
print(f"Tests: {len(problem.tests)}")
print(f"First test: {problem.tests[0]}")
```

### 5b. Test Python Runner
```python
from execution.runners.python import PythonRunner
from core.models import TestCase
from pathlib import Path
import tempfile

runner = PythonRunner()

code = """
def twoSum(nums, target):
    seen = {}
    for i, num in enumerate(nums):
        complement = target - num
        if complement in seen:
            return [seen[complement], i]
        seen[num] = i
    return []
"""

test_cases = [
    TestCase(name="test1", input={"nums": [2, 7, 11, 15], "target": 9}, expected=[0, 1]),
    TestCase(name="test2", input={"nums": [3, 2, 4], "target": 6}, expected=[1, 2]),
]

with tempfile.TemporaryDirectory() as tmpdir:
    result = runner.run(code, test_cases, Path(tmpdir), timeout_sec=5, function_name="twoSum")
    print(f"Status: {result.status}")
    print(f"Tests passed: {result.tests_passed}/{result.tests_total}")
    for test_result in result.test_results:
        print(f"  {test_result.test_name}: {test_result.passed}")
```

### 5c. Test Static Analyzer
```python
from execution.static_checks import StaticAnalyzer

analyzer = StaticAnalyzer()

# Safe code
safe_code = "def twoSum(nums, target): return [0, 1]"
violations = analyzer.check(safe_code, "python")
print(f"Safe code violations: {len(violations)}")

# Dangerous code
dangerous_code = "import os\nos.system('rm -rf /')"
violations = analyzer.check(dangerous_code, "python")
print(f"Dangerous code violations: {len(violations)}")
for v in violations:
    print(f"  {v.severity}: {v.message}")
```

### 5d. Test Judge Scoring
```python
import asyncio
from judge.judge import Judge
from judge.llm_client import MockLLMClient
from core.models import ExecutionResult, Submission, TestResult
import json
from pathlib import Path

async def test_judge():
    # Use mock client for testing without API calls
    responses = {
        "CORRECTNESS": json.dumps({
            "criterion": "correctness_reasoning",
            "score": 5,
            "reasoning": "All tests pass",
            "confidence": 0.95,
        }),
        "EFFICIENCY": json.dumps({
            "criterion": "efficiency",
            "score": 4,
            "reasoning": "O(n) solution, optimal",
            "confidence": 0.9,
        }),
        "QUALITY": json.dumps({
            "criterion": "quality",
            "score": 4,
            "reasoning": "Clear and well-organized",
            "confidence": 0.85,
        }),
        "STYLE": json.dumps({
            "criterion": "style",
            "score": 5,
            "reasoning": "Follows Python conventions",
            "confidence": 0.92,
        }),
    }
    
    mock_client = MockLLMClient(responses)
    judge = Judge(mock_client, prompts_dir=Path("judge/prompts"))
    
    execution = ExecutionResult(
        status="passed",
        tests_passed=4,
        tests_total=4,
        test_results=[
            TestResult(test_name="t1", passed=True, expected=1, actual=1),
            TestResult(test_name="t2", passed=True, expected=2, actual=2),
        ],
        runtime_ms=5.0,
    )
    
    submission = Submission(
        problem_id="two-sum",
        language="python",
        code="def twoSum(nums, target): return [0, 1]",
    )
    
    scores = await judge.judge(submission, execution, "Find two numbers that sum to target")
    for criterion, score in scores.items():
        print(f"{criterion}: {score.score}/5 (confidence: {score.confidence})")

asyncio.run(test_judge())
```

### 5e. Test Cache
```python
from core.cache import ResultCache
from core.models import Submission, EvaluationReport, ExecutionResult
from pathlib import Path

cache = ResultCache(Path("./test_cache.db"))

# Create a test submission
submission = Submission(
    problem_id="two-sum",
    language="python",
    code="def twoSum(nums, target): return [0, 1]",
)

# Create cache key
key = cache.make_key(submission)
print(f"Cache key: {key}")

# Create a test report
report = EvaluationReport(
    submission=submission,
    execution=ExecutionResult(
        status="passed",
        tests_passed=2,
        tests_total=2,
        test_results=[],
    ),
    judge=None,
    overall_score=1.0,
    cost_usd=0.0,
    latency_ms=100,
)

# Store in cache
cache.store(key, report)
print("Stored in cache")

# Retrieve from cache
retrieved = cache.get(key)
print(f"Retrieved from cache: {retrieved.overall_score}")

# Clean up
cache.clear()
```

### 5f. Test Orchestrator
```python
import asyncio
from core.orchestrator import Orchestrator
from core.problems import load_problem
from core.models import Submission
from core.cache import ResultCache
from execution.sandbox import Sandbox
from judge.judge import Judge
from judge.llm_client import MockLLMClient
from pathlib import Path
import json

async def test_orchestrator():
    # Set up components
    sandbox = Sandbox()
    responses = {
        "CORRECTNESS": json.dumps({"criterion": "correctness_reasoning", "score": 5, "reasoning": "Test", "confidence": 0.9}),
        "EFFICIENCY": json.dumps({"criterion": "efficiency", "score": 4, "reasoning": "Test", "confidence": 0.9}),
        "QUALITY": json.dumps({"criterion": "quality", "score": 4, "reasoning": "Test", "confidence": 0.9}),
        "STYLE": json.dumps({"criterion": "style", "score": 5, "reasoning": "Test", "confidence": 0.9}),
    }
    judge = Judge(MockLLMClient(responses))
    cache = ResultCache(Path("./test_eval.db"))
    
    orchestrator = Orchestrator(sandbox, judge, cache)
    
    # Test evaluation
    problem = load_problem("two-sum")
    submission = Submission(
        problem_id="two-sum",
        language="python",
        code="def twoSum(nums, target):\n    seen = {}\n    for i, num in enumerate(nums):\n        complement = target - num\n        if complement in seen:\n            return [seen[complement], i]\n        seen[num] = i\n    return []",
    )
    
    report = await orchestrator.evaluate(submission, problem)
    print(f"Overall score: {report.overall_score}")
    print(f"Tests passed: {report.execution.tests_passed}/{report.execution.tests_total}")
    print(f"Judge scores: {list(report.judge.keys()) if report.judge else 'None'}")

asyncio.run(test_orchestrator())
```

## 6. Full End-to-End Test

```bash
# In one terminal, start the API
export OPENAI_API_KEY="sk-..."
uvicorn app.api:app --reload --port 8000

# In another terminal, run this Python script
python << 'EOF'
import requests
import time

api_url = "http://localhost:8000"

# 1. Get problems
print("1. Fetching problems...")
response = requests.get(f"{api_url}/problems")
problems = response.json()
print(f"   Found {len(problems)} problems: {[p['id'] for p in problems]}")

# 2. Get problem details
print("\n2. Getting problem details...")
response = requests.get(f"{api_url}/problems/two-sum")
problem = response.json()
print(f"   Problem: {problem['title']}")
print(f"   Tests: {problem['test_count']}")

# 3. Evaluate correct solution
print("\n3. Evaluating correct Python solution...")
code = """def twoSum(nums, target):
    seen = {}
    for i, num in enumerate(nums):
        complement = target - num
        if complement in seen:
            return [seen[complement], i]
        seen[num] = i
    return []"""

response = requests.post(
    f"{api_url}/evaluate",
    json={
        "problem_id": "two-sum",
        "language": "python",
        "code": code,
        "source": "test",
    },
)
report = response.json()
print(f"   Overall score: {report['overall_score']:.1%}")
print(f"   Tests: {report['execution']['tests_passed']}/{report['execution']['tests_total']}")

# 4. Evaluate incorrect solution
print("\n4. Evaluating incorrect solution...")
code = "def twoSum(nums, target): return [0, 0]"
response = requests.post(
    f"{api_url}/evaluate",
    json={
        "problem_id": "two-sum",
        "language": "python",
        "code": code,
        "source": "test",
    },
)
report = response.json()
print(f"   Overall score: {report['overall_score']:.1%}")
print(f"   Tests: {report['execution']['tests_passed']}/{report['execution']['tests_total']}")

# 5. Evaluate Java solution
print("\n5. Evaluating Java solution...")
code = """class Solution {
    public int[] twoSum(int[] nums, int target) {
        java.util.Map<Integer, Integer> seen = new java.util.HashMap<>();
        for (int i = 0; i < nums.length; i++) {
            int complement = target - nums[i];
            if (seen.containsKey(complement)) {
                return new int[]{seen.get(complement), i};
            }
            seen.put(nums[i], i);
        }
        return new int[]{};
    }
}"""
response = requests.post(
    f"{api_url}/evaluate",
    json={
        "problem_id": "two-sum",
        "language": "java",
        "code": code,
        "source": "test",
    },
)
if response.status_code == 200:
    report = response.json()
    print(f"   Overall score: {report['overall_score']:.1%}")
    print(f"   Tests: {report['execution']['tests_passed']}/{report['execution']['tests_total']}")
else:
    print(f"   Error: {response.text}")

print("\n✅ All tests completed!")
EOF
```

## 7. Troubleshooting

### API won't start
```bash
# Check if port 8000 is in use
lsof -i :8000

# Check if Docker is running
docker ps

# Check environment variable
echo $OPENAI_API_KEY
```

### Java execution fails
```bash
# Make sure javac is in PATH
which javac

# Check Java version
java -version
```

### Tests fail
```bash
# Run with verbose output
pytest tests/ -vv -s

# Run single test
pytest tests/test_sandbox.py::TestPythonRunner::test_passing_solution -vv -s
```

### Slow evaluations
- First evaluation will call OpenAI API (~3-5 seconds)
- Subsequent identical submissions will use cache (~5ms)
- Use MockLLMClient for testing to avoid API calls

## Next Steps

1. **Try the UI**: Open http://localhost:8501 and submit code
2. **Add more problems**: Create new directories in `problems/`
3. **Customize scoring**: Edit `orchestrator._compute_overall_score()`
4. **Run batch analysis**: Use `evaluation/batch.py` for multiple submissions
