"""CLI entry point for evaluation tools."""

import asyncio
import json
import sys
from pathlib import Path

import click

from core.config import Config
from core.orchestrator import Orchestrator
from evaluation.batch import BatchEvaluator
from evaluation.generate_samples import generate_sample_reports
from evaluation.metrics import (
    compute_agreement_metrics,
    detect_position_bias,
    detect_verbosity_bias,
)


@click.group()
def cli():
    """Code Judge Evaluation Tools."""
    pass


@cli.command()
@click.argument("problem_id")
@click.argument("submissions_file", type=click.Path(exists=True))
@click.option("--output", "-o", default=None, help="Output file for results")
def batch(problem_id: str, submissions_file: str, output: str):
    """Run batch evaluation on multiple submissions."""
    click.echo(f"📊 Evaluating {submissions_file} for problem: {problem_id}")

    with open(submissions_file) as f:
        submissions = json.load(f)

    click.echo(f"Found {len(submissions)} submissions")

    # This would run batch evaluation
    click.echo("⚠️  Batch evaluation requires valid Anthropic API key")
    click.echo("   Update .env with ANTHROPIC_API_KEY=sk-ant-... then retry")


@cli.command()
@click.argument("reports_file", type=click.Path(exists=True))
@click.option("--output", "-o", default=None, help="Output file for metrics")
def metrics(reports_file: str, output: str):
    """Compute agreement metrics from evaluation reports."""
    click.echo(f"📈 Computing metrics from: {reports_file}")

    with open(reports_file) as f:
        data = json.load(f)

    # Handle both single report and list of reports
    if isinstance(data, dict):
        reports_data = [data]
    else:
        reports_data = data

    from core.models import EvaluationReport

    reports = [EvaluationReport(**r) for r in reports_data]

    result = compute_agreement_metrics(reports)

    click.echo("\n=== Agreement Metrics ===")
    click.echo(json.dumps(result, indent=2))

    if output:
        Path(output).write_text(json.dumps(result, indent=2))
        click.echo(f"✅ Saved to {output}")


@cli.command()
@click.argument("before_file", type=click.Path(exists=True))
@click.argument("after_file", type=click.Path(exists=True))
@click.option("--output", "-o", default=None, help="Output file for analysis")
def bias_analysis(before_file: str, after_file: str, output: str):
    """Detect biases by comparing before/after evaluations."""
    click.echo("🔍 Analyzing biases...")

    with open(before_file) as f:
        before_data = json.load(f)
    with open(after_file) as f:
        after_data = json.load(f)

    from core.models import EvaluationReport

    if isinstance(before_data, dict):
        before_reports = [EvaluationReport(**before_data)]
    else:
        before_reports = [EvaluationReport(**r) for r in before_data]

    if isinstance(after_data, dict):
        after_reports = [EvaluationReport(**after_data)]
    else:
        after_reports = [EvaluationReport(**r) for r in after_data]

    # Verbosity bias
    verbosity = detect_verbosity_bias(before_reports + after_reports)
    click.echo("\n=== Verbosity Bias ===")
    click.echo(json.dumps(verbosity, indent=2))

    # Position bias
    position = detect_position_bias(before_reports, after_reports)
    click.echo("\n=== Position Bias ===")
    click.echo(json.dumps(position, indent=2))

    result = {"verbosity": verbosity, "position": position}

    if output:
        Path(output).write_text(json.dumps(result, indent=2))
        click.echo(f"✅ Saved to {output}")


@cli.command()
@click.option("--output", "-o", default="sample_reports.json", help="Output file")
@click.option("--count", "-c", default=50, help="Number of sample reports")
def generate_samples(output: str, count: int):
    """Generate sample evaluation reports for testing."""
    click.echo(f"🔧 Generating {count} sample reports...")

    reports = generate_sample_reports(count=count)

    Path(output).write_text(json.dumps([r.model_dump() for r in reports], indent=2))
    click.echo(f"✅ Generated {len(reports)} reports → {output}")
    click.echo(f"\n📊 Use these to test metrics/bias commands:")
    click.echo(f"   python -m evaluation metrics {output}")
    click.echo(f"   python -m evaluation bias-analysis {output} {output}")


@cli.command()
@click.option("--output", "-o", default="dashboard.html", help="Output HTML file")
@click.option("--reports", "-r", default="sample_reports.json", help="Reports JSON file")
def dashboard(output: str, reports: str):
    """Generate interactive HTML dashboard from reports."""
    click.echo(f"📊 Building dashboard from: {reports}")

    if not Path(reports).exists():
        click.echo(f"❌ File not found: {reports}")
        click.echo(f"   First generate samples: python -m evaluation generate-samples")
        sys.exit(1)

    with open(reports) as f:
        reports_data = json.load(f)

    from core.models import EvaluationReport

    if isinstance(reports_data, dict):
        report_list = [EvaluationReport(**reports_data)]
    else:
        report_list = [EvaluationReport(**r) for r in reports_data]

    from evaluation.dashboard import generate_dashboard

    html = generate_dashboard(report_list)

    Path(output).write_text(html)
    click.echo(f"✅ Dashboard saved → {output}")
    click.echo(f"\n🌐 Open in browser: file://{Path(output).absolute()}")


if __name__ == "__main__":
    cli()
