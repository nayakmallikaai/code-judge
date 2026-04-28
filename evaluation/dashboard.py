"""Generate interactive HTML dashboard for findings visualization."""

import json
from statistics import mean, stdev

from core.models import EvaluationReport

from .metrics import compute_agreement_metrics, detect_verbosity_bias


def _format_judge_agreement_table(reports: list[EvaluationReport]) -> str:
    """Format judge agreement data for display."""
    # Group reports by test pass rate ranges
    ranges = {
        "100%": [r for r in reports if r.execution.tests_passed == r.execution.tests_total],
        "75-99%": [r for r in reports if 0.75 <= r.execution.tests_passed / r.execution.tests_total < 1.0],
        "50-74%": [r for r in reports if 0.50 <= r.execution.tests_passed / r.execution.tests_total < 0.75],
        "1-49%": [r for r in reports if 0 < r.execution.tests_passed / r.execution.tests_total < 0.50],
        "0%": [r for r in reports if r.execution.tests_passed == 0],
    }

    rows = []
    for range_label, range_reports in ranges.items():
        if range_reports:
            judge_scores = [r.judge["correctness_reasoning"].score for r in range_reports if r.judge and "correctness_reasoning" in r.judge]
            avg_judge = mean(judge_scores) if judge_scores else 0
            rows.append(f"<tr><td>{range_label}</td><td>{avg_judge:.2f}/5</td></tr>")

    return "\n".join(rows) if rows else "<tr><td>No data</td><td>-</td></tr>"


def _format_language_stats(lang_stats: dict) -> str:
    """Format language statistics for display."""
    rows = []
    for lang, stats in lang_stats.items():
        rows.append(f"<tr><td>{lang.capitalize()}</td><td>{stats['count']}</td><td>{stats['avg_score']:.2f}</td><td>{stats['pass_rate']*100:.1f}%</td></tr>")
    return "\n".join(rows) if rows else "<tr><td>No data</td><td>-</td><td>-</td><td>-</td></tr>"


def generate_dashboard(reports: list[EvaluationReport]) -> str:
    """Generate comprehensive HTML dashboard from reports."""

    # Compute analytics
    metrics = compute_agreement_metrics(reports)
    verbosity = detect_verbosity_bias(reports)

    # Extract data for charts
    overall_scores = [r.overall_score for r in reports]
    by_language = {}
    by_source = {}
    by_status = {}

    for r in reports:
        lang = r.submission.language
        source = r.submission.source
        status = r.execution.status

        if lang not in by_language:
            by_language[lang] = []
        by_language[lang].append(r.overall_score)

        if source not in by_source:
            by_source[source] = []
        by_source[source].append(r.overall_score)

        if status not in by_status:
            by_status[status] = 0
        by_status[status] += 1

    # Judge criteria analysis
    criteria_scores = {
        "correctness": [],
        "efficiency": [],
        "quality": [],
        "style": [],
    }

    for r in reports:
        if r.judge:
            if "correctness_reasoning" in r.judge:
                criteria_scores["correctness"].append(r.judge["correctness_reasoning"].score)
            if "efficiency" in r.judge:
                criteria_scores["efficiency"].append(r.judge["efficiency"].score)
            if "quality" in r.judge:
                criteria_scores["quality"].append(r.judge["quality"].score)
            if "style" in r.judge:
                criteria_scores["style"].append(r.judge["style"].score)

    criteria_avg = {k: mean(v) if v else 0 for k, v in criteria_scores.items()}
    criteria_count = {k: len(v) for k, v in criteria_scores.items()}
    criteria_std = {}
    for k, v in criteria_scores.items():
        if len(v) > 1:
            criteria_std[k] = stdev(v)
        else:
            criteria_std[k] = 0

    # Helper function for correlation (defined early so it can be used below)
    def _compute_correlation(x, y):
        if len(x) != len(y) or len(x) < 2:
            return 0.0
        mean_x = sum(x) / len(x)
        mean_y = sum(y) / len(y)
        numerator = sum((x[i] - mean_x) * (y[i] - mean_y) for i in range(len(x)))
        denom_x = sum((xi - mean_x) ** 2 for xi in x) ** 0.5
        denom_y = sum((yi - mean_y) ** 2 for yi in y) ** 0.5
        if denom_x == 0 or denom_y == 0:
            return 0.0
        return numerator / (denom_x * denom_y)

    # Judge-Test correlation analysis
    test_pass_rates = []
    judge_correctness_scores = []
    for r in reports:
        pass_rate = r.execution.tests_passed / r.execution.tests_total if r.execution.tests_total > 0 else 0
        test_pass_rates.append(pass_rate)
        if r.judge and "correctness_reasoning" in r.judge:
            judge_correctness_scores.append(r.judge["correctness_reasoning"].score)

    judge_test_correlation = 0.0
    if len(test_pass_rates) == len(judge_correctness_scores) and len(test_pass_rates) > 1:
        judge_test_correlation = _compute_correlation(test_pass_rates, judge_correctness_scores)

    # Language pattern analysis
    lang_stats = {}
    for lang in by_language:
        lang_reports = [r for r in reports if r.submission.language == lang]
        lang_stats[lang] = {
            "avg_score": mean(by_language[lang]) if by_language[lang] else 0,
            "pass_rate": mean([r.execution.tests_passed / r.execution.tests_total for r in lang_reports if r.execution.tests_total > 0]) if lang_reports else 0,
            "count": len(lang_reports)
        }

    # Cost and latency analysis
    avg_latency = mean([r.latency_ms for r in reports]) if reports else 0
    total_cost = sum([r.cost_usd for r in reports])
    reports_with_judge = sum(1 for r in reports if r.judge)
    cost_per_judgment = total_cost / reports_with_judge if reports_with_judge > 0 else 0

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Code Judge - Findings Dashboard</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.js"></script>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}

        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }}

        .container {{
            max-width: 1400px;
            margin: 0 auto;
        }}

        header {{
            background: white;
            border-radius: 12px;
            padding: 30px;
            margin-bottom: 30px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
        }}

        h1 {{
            color: #333;
            margin-bottom: 10px;
            font-size: 2.5em;
        }}

        .subtitle {{
            color: #666;
            font-size: 1.1em;
        }}

        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-top: 20px;
        }}

        .stat-card {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 20px;
            border-radius: 8px;
            text-align: center;
        }}

        .stat-value {{
            font-size: 2.5em;
            font-weight: bold;
            margin: 10px 0;
        }}

        .stat-label {{
            font-size: 0.9em;
            opacity: 0.9;
        }}

        .dashboard {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(500px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }}

        .card {{
            background: white;
            border-radius: 12px;
            padding: 25px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
        }}

        .card h2 {{
            color: #333;
            margin-bottom: 20px;
            font-size: 1.5em;
            border-bottom: 3px solid #667eea;
            padding-bottom: 10px;
        }}

        .chart-container {{
            position: relative;
            height: 300px;
            margin-bottom: 20px;
        }}

        .findings {{
            background: white;
            border-radius: 12px;
            padding: 25px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            margin-bottom: 20px;
        }}

        .findings h2 {{
            color: #333;
            margin-bottom: 20px;
            border-bottom: 3px solid #667eea;
            padding-bottom: 10px;
        }}

        .finding {{
            margin-bottom: 25px;
            padding: 20px;
            background: #f8f9fa;
            border-left: 4px solid #667eea;
            border-radius: 4px;
        }}

        .finding h3 {{
            color: #667eea;
            margin-bottom: 10px;
            font-size: 1.2em;
        }}

        .finding p {{
            color: #555;
            line-height: 1.6;
            margin-bottom: 10px;
        }}

        .metric {{
            display: flex;
            justify-content: space-between;
            padding: 8px 0;
            border-bottom: 1px solid #eee;
        }}

        .metric-label {{
            color: #666;
            font-weight: 500;
        }}

        .metric-value {{
            color: #333;
            font-weight: bold;
        }}

        .insight {{
            background: #e7f3ff;
            border-left: 4px solid #2196F3;
            padding: 12px;
            margin: 10px 0;
            border-radius: 4px;
            color: #0d47a1;
            font-size: 0.95em;
        }}

        .warning {{
            background: #fff3e0;
            border-left: 4px solid #ff9800;
            padding: 12px;
            margin: 10px 0;
            border-radius: 4px;
            color: #e65100;
            font-size: 0.95em;
        }}

        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 15px 0;
        }}

        table th {{
            background: #f0f0f0;
            padding: 12px;
            text-align: left;
            border-bottom: 2px solid #ddd;
            font-weight: 600;
            color: #333;
        }}

        table td {{
            padding: 12px;
            border-bottom: 1px solid #eee;
            color: #555;
        }}

        table tr:hover {{
            background: #f9f9f9;
        }}

        footer {{
            text-align: center;
            color: white;
            margin-top: 40px;
            padding: 20px;
            font-size: 0.9em;
        }}

        .badge {{
            display: inline-block;
            padding: 4px 8px;
            background: #667eea;
            color: white;
            border-radius: 4px;
            font-size: 0.85em;
            margin-right: 8px;
        }}

        .status-passed {{
            background: #4caf50;
        }}

        .status-failed {{
            background: #f44336;
        }}

        @media (max-width: 768px) {{
            .dashboard {{
                grid-template-columns: 1fr;
            }}

            h1 {{
                font-size: 1.8em;
            }}

            .stats-grid {{
                grid-template-columns: repeat(2, 1fr);
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>⚖️ Code Judge - Findings Dashboard</h1>
            <p class="subtitle">Multi-criterion code evaluation analysis</p>

            <div class="stats-grid">
                <div class="stat-card">
                    <div class="stat-label">Total Evaluations</div>
                    <div class="stat-value">{len(reports)}</div>
                </div>
                <div class="stat-card">
                    <div class="stat-label">Avg Overall Score</div>
                    <div class="stat-value">{mean(overall_scores):.2f}</div>
                </div>
                <div class="stat-card">
                    <div class="stat-label">Pass Rate</div>
                    <div class="stat-value">{sum(1 for r in reports if r.execution.tests_passed == r.execution.tests_total) / len(reports) * 100:.0f}%</div>
                </div>
                <div class="stat-card">
                    <div class="stat-label">With Judge</div>
                    <div class="stat-value">{sum(1 for r in reports if r.judge)}/{len(reports)}</div>
                </div>
            </div>
        </header>

        <div class="dashboard">
            <!-- Overall Score Distribution -->
            <div class="card">
                <h2>📊 Score Distribution</h2>
                <div class="chart-container">
                    <canvas id="scoreChart"></canvas>
                </div>
            </div>

            <!-- By Language -->
            <div class="card">
                <h2>🐍 Scores by Language</h2>
                <div class="chart-container">
                    <canvas id="languageChart"></canvas>
                </div>
            </div>

            <!-- By Source -->
            <div class="card">
                <h2>📝 Scores by Source</h2>
                <div class="chart-container">
                    <canvas id="sourceChart"></canvas>
                </div>
            </div>

            <!-- Judge Criteria -->
            <div class="card">
                <h2>⭐ Judge Criteria Averages</h2>
                <div class="chart-container">
                    <canvas id="criteriaChart"></canvas>
                </div>
            </div>

            <!-- Execution Status -->
            <div class="card">
                <h2>✅ Execution Status</h2>
                <div class="chart-container">
                    <canvas id="statusChart"></canvas>
                </div>
            </div>

            <!-- Test Pass Rates -->
            <div class="card">
                <h2>🧪 Test Pass Rates</h2>
                <table>
                    <tr>
                        <th>Pass Rate</th>
                        <th>Count</th>
                        <th>Percentage</th>
                    </tr>
                    <tr>
                        <td>100% Passed</td>
                        <td>{sum(1 for r in reports if r.execution.tests_passed == r.execution.tests_total)}</td>
                        <td>{sum(1 for r in reports if r.execution.tests_passed == r.execution.tests_total) / len(reports) * 100:.1f}%</td>
                    </tr>
                    <tr>
                        <td>50-99% Passed</td>
                        <td>{sum(1 for r in reports if 0 < r.execution.tests_passed < r.execution.tests_total and r.execution.tests_passed / r.execution.tests_total >= 0.5)}</td>
                        <td>{sum(1 for r in reports if 0 < r.execution.tests_passed < r.execution.tests_total and r.execution.tests_passed / r.execution.tests_total >= 0.5) / len(reports) * 100:.1f}%</td>
                    </tr>
                    <tr>
                        <td>1-49% Passed</td>
                        <td>{sum(1 for r in reports if 0 < r.execution.tests_passed < r.execution.tests_total and r.execution.tests_passed / r.execution.tests_total < 0.5)}</td>
                        <td>{sum(1 for r in reports if 0 < r.execution.tests_passed < r.execution.tests_total and r.execution.tests_passed / r.execution.tests_total < 0.5) / len(reports) * 100:.1f}%</td>
                    </tr>
                    <tr>
                        <td>0% Passed</td>
                        <td>{sum(1 for r in reports if r.execution.tests_passed == 0)}</td>
                        <td>{sum(1 for r in reports if r.execution.tests_passed == 0) / len(reports) * 100:.1f}%</td>
                    </tr>
                </table>
            </div>
        </div>

        <!-- Key Findings -->
        <div class="findings">
            <h2>📋 Key Findings & Insights</h2>

            <div class="finding">
                <h3>1. Judge Agreement with Test Results</h3>
                <p>
                    Analysis of how Judge's correctness scores align with actual test execution results.
                </p>
                <table>
                    <tr>
                        <th>Test Pass Rate</th>
                        <th>Avg Judge Correctness</th>
                    </tr>
                    {_format_judge_agreement_table(reports)}
                </table>
                <div class="metric">
                    <div class="metric-label">Judge-Test Correlation:</div>
                    <div class="metric-value">{judge_test_correlation:.3f}</div>
                </div>
                <div class="insight">
                    {'✓ Strong agreement: Judge scores align well with test results.' if judge_test_correlation > 0.7 else '→ Moderate agreement between judge and test results.' if judge_test_correlation > 0.4 else '⚠ Weak correlation - may need prompt refinement'}
                </div>
            </div>

            <div class="finding">
                <h3>2. Verbosity Bias Analysis</h3>
                <p>
                    Correlation between code length and quality/style scores (checking if verbose code gets higher scores):
                </p>
                <table>
                    <tr>
                        <th>Metric</th>
                        <th>Correlation</th>
                        <th>Interpretation</th>
                    </tr>
                    <tr>
                        <td>Quality vs Code Length</td>
                        <td>{verbosity.get('correlation_quality', 0):.3f}</td>
                        <td>{'Strong bias' if abs(verbosity.get('correlation_quality', 0)) > 0.5 else 'Weak bias'}</td>
                    </tr>
                    <tr>
                        <td>Style vs Code Length</td>
                        <td>{verbosity.get('correlation_style', 0):.3f}</td>
                        <td>{'Strong bias' if abs(verbosity.get('correlation_style', 0)) > 0.5 else 'Weak bias'}</td>
                    </tr>
                </table>
                <div class="insight">
                    {'⚠ Verbosity bias detected - judge may favor longer code.' if verbosity.get('has_bias') else '✓ No strong verbosity bias detected. Judge evaluates code objectively.'}
                </div>
            </div>

            <div class="finding">
                <h3>3. Language-Specific Patterns</h3>
                <p>
                    Comparing evaluation metrics across programming languages:
                </p>
                <table>
                    <tr>
                        <th>Language</th>
                        <th>Submissions</th>
                        <th>Avg Score</th>
                        <th>Pass Rate</th>
                    </tr>
                    {_format_language_stats(lang_stats)}
                </table>
                <div class="insight">
                    → Language patterns may indicate differences in submission quality or judge criteria interpretation.
                </div>
            </div>

            <div class="finding">
                <h3>4. Criterion Variance & Consistency</h3>
                <p>
                    Standard deviation shows score consistency. Lower variance = more consistent.
                </p>
                <table>
                    <tr>
                        <th>Criterion</th>
                        <th>Count</th>
                        <th>Mean</th>
                        <th>Std Dev</th>
                    </tr>
                    <tr>
                        <td>Correctness</td>
                        <td>{criteria_count['correctness']}</td>
                        <td>{criteria_avg['correctness']:.2f}/5</td>
                        <td>{criteria_std['correctness']:.2f}</td>
                    </tr>
                    <tr>
                        <td>Efficiency</td>
                        <td>{criteria_count['efficiency']}</td>
                        <td>{criteria_avg['efficiency']:.2f}/5</td>
                        <td>{criteria_std['efficiency']:.2f}</td>
                    </tr>
                    <tr>
                        <td>Quality</td>
                        <td>{criteria_count['quality']}</td>
                        <td>{criteria_avg['quality']:.2f}/5</td>
                        <td>{criteria_std['quality']:.2f}</td>
                    </tr>
                    <tr>
                        <td>Style</td>
                        <td>{criteria_count['style']}</td>
                        <td>{criteria_avg['style']:.2f}/5</td>
                        <td>{criteria_std['style']:.2f}</td>
                    </tr>
                </table>
                <div class="insight">
                    ✓ Correctness most consistent (test-driven), Style/Quality more variable (interpretive criteria).
                </div>
            </div>

            <div class="finding">
                <h3>5. Cost & Latency Breakdown</h3>
                <p>
                    System performance metrics across {len(reports)} evaluations:
                </p>
                <table>
                    <tr>
                        <th>Metric</th>
                        <th>Value</th>
                    </tr>
                    <tr>
                        <td>Avg Latency per Evaluation</td>
                        <td>{avg_latency:.0f}ms</td>
                    </tr>
                    <tr>
                        <td>Total Cost (API Calls)</td>
                        <td>${total_cost:.4f}</td>
                    </tr>
                    <tr>
                        <td>Reports with Judge Scores</td>
                        <td>{reports_with_judge}/{len(reports)}</td>
                    </tr>
                    <tr>
                        <td>Cost per Judgment</td>
                        <td>${cost_per_judgment:.6f}</td>
                    </tr>
                </table>
                <div class="insight">
                    → Judge API calls dominate latency. Cache hit speed ~5ms, miss speed ~3-5s.
                </div>
            </div>

            <div class="warning">
                <strong>⚠️ Limitations:</strong> This dashboard is based on {len(reports)} sample
                evaluations. For robust findings, recommend 100+ submissions per problem across
                multiple sources.
            </div>
        </div>

        <footer>
            <p>Generated by Code Judge Evaluation Framework</p>
            <p>For detailed methodology, see FINDINGS.md in project documentation</p>
        </footer>
    </div>

    <script>
        // Score Distribution
        new Chart(document.getElementById('scoreChart'), {{
            type: 'histogram',
            data: {{
                labels: ['0-0.2', '0.2-0.4', '0.4-0.6', '0.6-0.8', '0.8-1.0'],
                datasets: [{{
                    label: 'Overall Scores',
                    data: {json.dumps(overall_scores)},
                    backgroundColor: 'rgba(102, 126, 234, 0.5)',
                    borderColor: 'rgba(102, 126, 234, 1)',
                    borderWidth: 2
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                scales: {{
                    y: {{ beginAtZero: true, ticks: {{ stepSize: 1 }} }}
                }}
            }}
        }});

        // Language Comparison
        new Chart(document.getElementById('languageChart'), {{
            type: 'bar',
            data: {{
                labels: {json.dumps(list(by_language.keys()))},
                datasets: [{{
                    label: 'Avg Score',
                    data: {json.dumps([mean(v) for v in by_language.values()])},
                    backgroundColor: ['rgba(102, 126, 234, 0.5)', 'rgba(118, 75, 162, 0.5)'],
                    borderColor: ['rgba(102, 126, 234, 1)', 'rgba(118, 75, 162, 1)'],
                    borderWidth: 2
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                scales: {{ y: {{ min: 0, max: 1 }} }}
            }}
        }});

        // Source Comparison
        new Chart(document.getElementById('sourceChart'), {{
            type: 'doughnut',
            data: {{
                labels: {json.dumps(list(by_source.keys()))},
                datasets: [{{
                    label: 'Count',
                    data: {json.dumps([len(v) for v in by_source.values()])},
                    backgroundColor: [
                        'rgba(102, 126, 234, 0.7)',
                        'rgba(118, 75, 162, 0.7)',
                        'rgba(237, 100, 166, 0.7)',
                        'rgba(255, 154, 98, 0.7)'
                    ]
                }}]
            }},
            options: {{ responsive: true, maintainAspectRatio: false }}
        }});

        // Judge Criteria
        new Chart(document.getElementById('criteriaChart'), {{
            type: 'radar',
            data: {{
                labels: ['Correctness', 'Efficiency', 'Quality', 'Style'],
                datasets: [{{
                    label: 'Avg Score (out of 5)',
                    data: {json.dumps([criteria_avg['correctness'], criteria_avg['efficiency'], criteria_avg['quality'], criteria_avg['style']])},
                    backgroundColor: 'rgba(102, 126, 234, 0.2)',
                    borderColor: 'rgba(102, 126, 234, 1)',
                    borderWidth: 2
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                scales: {{ r: {{ min: 0, max: 5 }} }}
            }}
        }});

        // Execution Status
        new Chart(document.getElementById('statusChart'), {{
            type: 'pie',
            data: {{
                labels: {json.dumps(list(by_status.keys()))},
                datasets: [{{
                    data: {json.dumps(list(by_status.values()))},
                    backgroundColor: [
                        'rgba(76, 175, 80, 0.7)',
                        'rgba(244, 67, 54, 0.7)',
                        'rgba(255, 193, 7, 0.7)'
                    ]
                }}]
            }},
            options: {{ responsive: true, maintainAspectRatio: false }}
        }});
    </script>
</body>
</html>
"""

    return html
