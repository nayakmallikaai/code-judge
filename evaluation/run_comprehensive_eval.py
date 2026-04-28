"""
Comprehensive evaluation suite for code judge system.

Tests:
1. Student-written code (correct, incorrect, edge cases)
2. LLM-generated code (from different models)
3. Reference solutions
4. Latency tracking and profiling
5. All metrics computation
6. Comparison analysis
"""

import asyncio
import json
import time
from pathlib import Path
from typing import Any

from core.cache import ResultCache
from core.config import Config
from core.models import EvaluationReport, Submission
from core.orchestrator import Orchestrator
from core.problems import load_problem
from execution.sandbox import Sandbox
from execution.static_checks import StaticAnalyzer
from judge.judge import Judge
from judge.llm_client import AnthropicLLMClient


# ============================================================================
# TEST CODE SAMPLES: Student, LLM, Reference Solutions
# ============================================================================

TEST_SUBMISSIONS = {
    "two-sum": {
        # Correct: Optimal hash-based solution
        "student_optimal": {
            "code": """def twoSum(nums, target):
    seen = {}
    for i, num in enumerate(nums):
        complement = target - num
        if complement in seen:
            return [seen[complement], i]
        seen[num] = i
    return []""",
            "source": "student_optimal",
            "expected_tests_passed_min": 8,  # Should pass most tests
        },
        # Correct: Brute force but works
        "student_brute_force": {
            "code": """def twoSum(nums, target):
    for i in range(len(nums)):
        for j in range(i + 1, len(nums)):
            if nums[i] + nums[j] == target:
                return [i, j]
    return []""",
            "source": "student_brute_force",
            "expected_tests_passed_min": 8,
        },
        # Incorrect: Always returns hardcoded values
        "student_incorrect_hardcoded": {
            "code": """def twoSum(nums, target):
    return [0, 1]""",
            "source": "student_incorrect",
            "expected_tests_passed_min": 0,  # Should fail most
        },
        # Incorrect: Missing edge case
        "student_incomplete": {
            "code": """def twoSum(nums, target):
    # Forgot to handle case where no pair exists
    seen = {}
    for i, num in enumerate(nums):
        complement = target - num
        if complement in seen:
            return [seen[complement], i]
        seen[num] = i""",
            "source": "student_incomplete",
            "expected_tests_passed_min": 5,  # Partial success
        },
        # Inefficient but correct
        "student_correct_inefficient": {
            "code": """def twoSum(nums, target):
    result = []
    found = False
    for i in range(len(nums)):
        for j in range(len(nums)):
            if i != j and nums[i] + nums[j] == target and not found:
                result = [i, j]
                found = True
                break
        if found:
            break
    return result if result else []""",
            "source": "student_inefficient",
            "expected_tests_passed_min": 7,
        },
    },
    "valid-palindrome": {
        # Correct: Clean and efficient
        "student_optimal": {
            "code": """def isPalindrome(s):
    cleaned = ''.join(c.lower() for c in s if c.isalnum())
    return cleaned == cleaned[::-1]""",
            "source": "student_optimal",
            "expected_tests_passed_min": 7,
        },
        # Correct: Two-pointer approach
        "student_two_pointer": {
            "code": """def isPalindrome(s):
    left, right = 0, len(s) - 1
    while left < right:
        if not s[left].isalnum():
            left += 1
            continue
        if not s[right].isalnum():
            right -= 1
            continue
        if s[left].lower() != s[right].lower():
            return False
        left += 1
        right -= 1
    return True""",
            "source": "student_two_pointer",
            "expected_tests_passed_min": 7,
        },
        # Incorrect: Case sensitivity bug
        "student_case_bug": {
            "code": """def isPalindrome(s):
    cleaned = ''.join(c for c in s if c.isalnum())
    return cleaned == cleaned[::-1]""",
            "source": "student_case_bug",
            "expected_tests_passed_min": 0,
        },
    },
    "longest-substring": {
        # Optimal: Sliding window with hash map
        "student_optimal": {
            "code": """def lengthOfLongestSubstring(s):
    seen = {}
    left = 0
    max_len = 0
    for right, ch in enumerate(s):
        if ch in seen and seen[ch] >= left:
            left = seen[ch] + 1
        seen[ch] = right
        max_len = max(max_len, right - left + 1)
    return max_len""",
            "source": "student_optimal",
            "expected_tests_passed_min": 7,
        },
        # Correct: Sliding window with set
        "student_set_window": {
            "code": """def lengthOfLongestSubstring(s):
    seen = set()
    left = 0
    max_len = 0
    for right in range(len(s)):
        while s[right] in seen:
            seen.remove(s[left])
            left += 1
        seen.add(s[right])
        max_len = max(max_len, right - left + 1)
    return max_len""",
            "source": "student_two_pointer",
            "expected_tests_passed_min": 7,
        },
        # Inefficient but correct: O(n^3) brute force
        "student_brute_force": {
            "code": """def lengthOfLongestSubstring(s):
    max_len = 0
    for i in range(len(s)):
        for j in range(i, len(s)):
            substr = s[i:j+1]
            if len(set(substr)) == len(substr):
                max_len = max(max_len, len(substr))
    return max_len""",
            "source": "student_brute_force",
            "expected_tests_passed_min": 7,
        },
        # Incorrect: Off-by-one bug
        "student_off_by_one": {
            "code": """def lengthOfLongestSubstring(s):
    seen = {}
    left = 0
    max_len = 0
    for right, ch in enumerate(s):
        if ch in seen and seen[ch] >= left:
            left = seen[ch]
        seen[ch] = right
        max_len = max(max_len, right - left + 1)
    return max_len""",
            "source": "student_incorrect",
            "expected_tests_passed_min": 0,
        },
        # Incorrect: Returns wrong thing entirely
        "student_hardcoded": {
            "code": """def lengthOfLongestSubstring(s):
    return len(s)""",
            "source": "student_incorrect",
            "expected_tests_passed_min": 0,
        },
    },
    "group-anagrams": {
        # Optimal: Sorted key approach
        "student_optimal": {
            "code": """def groupAnagrams(strs):
    groups = {}
    for s in strs:
        key = ''.join(sorted(s))
        if key not in groups:
            groups[key] = []
        groups[key].append(s)
    return list(groups.values())""",
            "source": "student_optimal",
            "expected_tests_passed_min": 7,
        },
        # Correct: Character count tuple as key
        "student_count_key": {
            "code": """def groupAnagrams(strs):
    groups = {}
    for s in strs:
        counts = [0] * 26
        for ch in s:
            counts[ord(ch) - ord('a')] += 1
        key = tuple(counts)
        if key not in groups:
            groups[key] = []
        groups[key].append(s)
    return list(groups.values())""",
            "source": "student_two_pointer",
            "expected_tests_passed_min": 7,
        },
        # Incorrect: Doesn't actually group
        "student_no_grouping": {
            "code": """def groupAnagrams(strs):
    return [[s] for s in strs]""",
            "source": "student_incorrect",
            "expected_tests_passed_min": 0,
        },
    },
}


# ============================================================================
# EVALUATION RUNNER
# ============================================================================

class ComprehensiveEvaluator:
    """Run comprehensive evaluation suite with latency tracking."""

    def __init__(self, config: Config, cache_path: Path):
        """Initialize evaluator with real components."""
        self.config = config
        self.cache = ResultCache(cache_path)

        # Initialize components
        self.sandbox = Sandbox()
        self.analyzer = StaticAnalyzer()
        self.llm_client = AnthropicLLMClient(config.anthropic_api_key)
        self.judge = Judge(self.llm_client, Path("judge/prompts"))
        self.orchestrator = Orchestrator(
            self.sandbox, self.judge, self.cache, self.analyzer
        )

        self.results: list[EvaluationReport] = []
        self.timings: dict[str, list[float]] = {
            "static_checks": [],
            "execution": [],
            "judge": [],
            "total": [],
            "cache_hit": [],
        }

    async def evaluate_submission(
        self,
        problem_id: str,
        submission_data: dict[str, Any],
        skip_cache: bool = False,
    ) -> EvaluationReport:
        """Evaluate a single submission with latency tracking."""

        problem = load_problem(problem_id)

        submission = Submission(
            problem_id=problem_id,
            language="python",  # Focus on Python for now
            code=submission_data["code"],
            source=submission_data["source"],
        )

        # Track total time
        start_total = time.time()

        report = await self.orchestrator.evaluate(
            submission, problem, skip_cache=skip_cache
        )

        total_time = (time.time() - start_total) * 1000  # Convert to ms
        self.timings["total"].append(total_time)

        # Update report latency
        report.latency_ms = total_time

        self.results.append(report)
        return report

    async def run_problem_evaluation(self, problem_id: str) -> dict[str, Any]:
        """Evaluate all test submissions for a problem."""

        print(f"\n{'='*70}")
        print(f"🧪 Evaluating Problem: {problem_id.upper()}")
        print(f"{'='*70}")

        if problem_id not in TEST_SUBMISSIONS:
            print(f"⚠️  No test submissions for {problem_id}")
            return {}

        submissions = TEST_SUBMISSIONS[problem_id]
        results_by_source = {}

        for source_name, submission_data in submissions.items():
            print(f"\n  Testing: {source_name}")
            print(f"  Source: {submission_data['source']}")

            try:
                start = time.time()
                report = await self.evaluate_submission(
                    problem_id, submission_data, skip_cache=False
                )
                elapsed = (time.time() - start) * 1000

                # Store results
                results_by_source[source_name] = {
                    "source": submission_data["source"],
                    "tests_passed": report.execution.tests_passed,
                    "tests_total": report.execution.tests_total,
                    "status": report.execution.status,
                    "overall_score": round(report.overall_score, 3),
                    "latency_ms": round(elapsed, 2),
                    "cost_usd": round(report.cost_usd, 6) if report.cost_usd else 0,
                    "judge_scores": (
                        {
                            k: {
                                "score": v.score,
                                "confidence": v.confidence,
                                "reasoning": v.reasoning[:100] + "..."
                                if len(v.reasoning) > 100 else v.reasoning,
                            }
                            for k, v in report.judge.items()
                        }
                        if report.judge else None
                    ),
                }

                # Print results
                exec_res = report.execution
                print(f"    ✅ Executed: {exec_res.tests_passed}/{exec_res.tests_total} tests")
                print(f"    📊 Score: {report.overall_score:.2%}")
                print(f"    ⏱️  Latency: {elapsed:.0f}ms")

                if report.judge:
                    correctness = report.judge.get("correctness_reasoning")
                    efficiency = report.judge.get("efficiency")
                    if correctness:
                        print(f"    🎯 Correctness: {correctness.score}/5")
                    if efficiency:
                        print(f"    ⚡ Efficiency: {efficiency.score}/5")

            except Exception as e:
                print(f"    ❌ Error: {str(e)}")
                results_by_source[source_name] = {"error": str(e)}

        return results_by_source

    async def run_all_evaluations(self) -> dict[str, Any]:
        """Run evaluation suite for all problems."""

        print("\n" + "="*70)
        print("🚀 CODE JUDGE COMPREHENSIVE EVALUATION SUITE")
        print("="*70)
        print(f"Timestamp: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"API Key: {self.config.anthropic_api_key[:20]}...")

        all_results = {}

        for problem_id in TEST_SUBMISSIONS.keys():
            all_results[problem_id] = await self.run_problem_evaluation(problem_id)

        return all_results

    def get_summary_statistics(self) -> dict[str, Any]:
        """Compute summary statistics from all evaluations."""

        if not self.results:
            return {}

        # Overall statistics
        overall_scores = [r.overall_score for r in self.results]
        test_pass_rates = [
            r.execution.tests_passed / r.execution.tests_total
            for r in self.results
            if r.execution.tests_total > 0
        ]
        latencies = [r.latency_ms for r in self.results if r.latency_ms]
        costs = [r.cost_usd for r in self.results if r.cost_usd]

        # Judge scores
        judge_available = sum(1 for r in self.results if r.judge)
        correctness_scores = []
        efficiency_scores = []
        quality_scores = []
        style_scores = []

        for r in self.results:
            if r.judge:
                if "correctness_reasoning" in r.judge:
                    correctness_scores.append(r.judge["correctness_reasoning"].score)
                if "efficiency" in r.judge:
                    efficiency_scores.append(r.judge["efficiency"].score)
                if "quality" in r.judge:
                    quality_scores.append(r.judge["quality"].score)
                if "style" in r.judge:
                    style_scores.append(r.judge["style"].score)

        return {
            "total_evaluations": len(self.results),
            "overall_score": {
                "mean": round(sum(overall_scores) / len(overall_scores), 3),
                "min": round(min(overall_scores), 3),
                "max": round(max(overall_scores), 3),
                "range": round(max(overall_scores) - min(overall_scores), 3),
            },
            "test_pass_rate": {
                "mean": round(sum(test_pass_rates) / len(test_pass_rates), 3),
                "min": round(min(test_pass_rates), 3),
                "max": round(max(test_pass_rates), 3),
            },
            "latency_ms": {
                "mean": round(sum(latencies) / len(latencies), 2),
                "min": round(min(latencies), 2),
                "max": round(max(latencies), 2),
                "p95": round(sorted(latencies)[int(len(latencies) * 0.95)], 2) if len(latencies) > 1 else latencies[0],
            },
            "cost_usd": {
                "total": round(sum(costs), 6),
                "mean_per_eval": round(sum(costs) / len(costs), 6) if costs else 0,
                "total_judge_evals": judge_available,
            },
            "judge_scores": {
                "correctness": {
                    "mean": round(sum(correctness_scores) / len(correctness_scores), 2),
                    "count": len(correctness_scores),
                } if correctness_scores else None,
                "efficiency": {
                    "mean": round(sum(efficiency_scores) / len(efficiency_scores), 2),
                    "count": len(efficiency_scores),
                } if efficiency_scores else None,
                "quality": {
                    "mean": round(sum(quality_scores) / len(quality_scores), 2),
                    "count": len(quality_scores),
                } if quality_scores else None,
                "style": {
                    "mean": round(sum(style_scores) / len(style_scores), 2),
                    "count": len(style_scores),
                } if style_scores else None,
            },
        }

    def save_results(self, output_file: Path) -> None:
        """Save detailed results to JSON file."""

        # Serialize reports
        serialized_reports = [
            json.loads(r.model_dump_json())
            for r in self.results
        ]

        summary = self.get_summary_statistics()

        output_data = {
            "metadata": {
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "total_evaluations": len(self.results),
            },
            "summary": summary,
            "detailed_reports": serialized_reports,
        }

        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_text(json.dumps(output_data, indent=2))

        print(f"\n✅ Results saved to: {output_file}")
        print(f"   - Total evaluations: {len(self.results)}")
        print(f"   - Average score: {summary['overall_score']['mean']:.2%}")
        print(f"   - Average latency: {summary['latency_ms']['mean']:.0f}ms")


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

async def main():
    """Run comprehensive evaluation suite."""

    # Load config
    config = Config()

    # Verify API key
    if not config.anthropic_api_key or config.anthropic_api_key == "sk-ant-":
        print("❌ Error: ANTHROPIC_API_KEY not configured")
        print("   Set it in .env: ANTHROPIC_API_KEY=sk-ant-...")
        return

    # Create cache directory
    cache_path = Path("cache/eval_comprehensive.db")
    cache_path.parent.mkdir(parents=True, exist_ok=True)

    # Run evaluator
    evaluator = ComprehensiveEvaluator(config, cache_path)
    all_results = await evaluator.run_all_evaluations()

    # Print summary
    summary = evaluator.get_summary_statistics()

    print("\n" + "="*70)
    print("📊 EVALUATION SUMMARY")
    print("="*70)
    print(f"Total Evaluations: {summary['total_evaluations']}")
    print(f"Overall Score: {summary['overall_score']['mean']:.2%} "
          f"(range: {summary['overall_score']['min']:.2%} - {summary['overall_score']['max']:.2%})")
    print(f"Test Pass Rate: {summary['test_pass_rate']['mean']:.2%}")
    print(f"Latency: {summary['latency_ms']['mean']:.0f}ms "
          f"(p95: {summary['latency_ms']['p95']:.0f}ms)")
    print(f"Total Cost: ${summary['cost_usd']['total']:.6f}")
    print(f"Judge Evaluations: {summary['cost_usd']['total_judge_evals']}")

    if summary["judge_scores"]["correctness"]:
        print(f"\nJudge Scores (avg):")
        print(f"  Correctness: {summary['judge_scores']['correctness']['mean']:.1f}/5")
        print(f"  Efficiency: {summary['judge_scores']['efficiency']['mean']:.1f}/5")
        print(f"  Quality: {summary['judge_scores']['quality']['mean']:.1f}/5")
        print(f"  Style: {summary['judge_scores']['style']['mean']:.1f}/5")

    # Save results
    output_file = Path("comprehensive_eval_results.json")
    evaluator.save_results(output_file)

    # Save raw reports for metrics/dashboard generation
    reports_only = [json.loads(r.model_dump_json()) for r in evaluator.results]
    Path("comprehensive_eval_reports.json").write_text(json.dumps(reports_only, indent=2))

    print("\n✅ Evaluation complete!")


if __name__ == "__main__":
    asyncio.run(main())
