#!/bin/bash

# Code Judge Comprehensive Evaluation Suite
# Runs full evaluation pipeline with metrics, analysis, and reporting

set -e

echo "=================================="
echo "🚀 CODE JUDGE EVALUATION SUITE"
echo "=================================="
echo ""

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Check prerequisites
echo "${BLUE}Checking prerequisites...${NC}"

if ! command -v python &> /dev/null; then
    echo "${RED}❌ Python not found${NC}"
    exit 1
fi

if ! command -v docker &> /dev/null; then
    echo "${RED}❌ Docker not found${NC}"
    exit 1
fi

# Check .env file
if [ ! -f ".env" ]; then
    echo "${RED}❌ .env file not found${NC}"
    echo "   Copy .env.example to .env and fill in ANTHROPIC_API_KEY"
    exit 1
fi

# Check API key
if ! grep -q "ANTHROPIC_API_KEY=sk-ant-" .env; then
    echo "${RED}❌ ANTHROPIC_API_KEY not configured in .env${NC}"
    exit 1
fi

echo "${GREEN}✅ Prerequisites OK${NC}"
echo ""

# Step 1: Run comprehensive evaluation
echo "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo "${BLUE}Step 1: Running Comprehensive Evaluation${NC}"
echo "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""

python -m evaluation.run_comprehensive_eval

# Check if results file was created
if [ ! -f "comprehensive_eval_results.json" ]; then
    echo "${RED}❌ Evaluation failed - no results file${NC}"
    exit 1
fi

echo ""
echo "${GREEN}✅ Evaluation Complete${NC}"
echo ""

# Step 2: Analyze results
echo "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo "${BLUE}Step 2: Analyzing Results & Computing Metrics${NC}"
echo "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""

python -m evaluation.analyze_results

echo ""
echo "${GREEN}✅ Analysis Complete${NC}"
echo ""

# Step 3: Generate dashboard
echo "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo "${BLUE}Step 3: Generating Dashboard${NC}"
echo "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""

python -m evaluation dashboard -r comprehensive_eval_reports.json -o comprehensive_eval_dashboard.html

echo ""
echo "${GREEN}✅ Dashboard Generated${NC}"
echo ""

# Step 4: Summary
echo "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo "${BLUE}📊 EVALUATION COMPLETE${NC}"
echo "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo "📁 Output Files:"
echo "   - comprehensive_eval_results.json      (Full results with reports)"
echo "   - comprehensive_eval_reports.json      (Reports only)"
echo "   - comprehensive_eval_metrics.json      (Computed metrics)"
echo "   - comprehensive_eval_dashboard.html    (Interactive dashboard)"
echo ""
echo "📖 View dashboard:"
echo "   open comprehensive_eval_dashboard.html"
echo ""
echo "✅ Next steps:"
echo "   1. Review comprehensive_eval_metrics.json for key findings"
echo "   2. Open dashboard in browser to visualize results"
echo "   3. Use metrics for LinkedIn article"
echo ""
