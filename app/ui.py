"""Streamlit UI for the code judge system."""

import os
import requests
import streamlit as st
import json

API_URL = os.getenv("API_URL", "http://localhost:8000")

st.set_page_config(page_title="Code Judge", page_icon="⚖️", layout="wide", initial_sidebar_state="collapsed")

st.markdown("<h2 style='margin-top:0;margin-bottom:10px;'>⚖️ Code Judge</h2>", unsafe_allow_html=True)

tab1, tab2 = st.tabs(["Evaluate", "Batch"])

# ==================== Tab 1: Evaluate ====================
with tab1:
    col1, col2 = st.columns([1, 1])

    with col1:
        try:
            response = requests.get(f"{API_URL}/problems", timeout=5)
            problems = response.json()
            problem_options = {p["id"]: f"{p['title']} ({p['difficulty'].upper()})" for p in problems}
        except:
            problem_options = {}

        problem_id = st.selectbox("Problem", list(problem_options.keys()), format_func=lambda x: problem_options.get(x, x), key="prob")

    with col2:
        lang = st.radio("Language", ["python", "java"], horizontal=True, label_visibility="collapsed")

    # Problem details
    if problem_id:
        try:
            r = requests.get(f"{API_URL}/problems/{problem_id}", timeout=5)
            prob = r.json()
            with st.expander("📖 Problem", expanded=False):
                st.markdown(prob["statement"])
            with st.expander("🧪 Tests (" + str(prob["test_count"]) + ")", expanded=False):
                for test in prob["tests"][:2]:
                    st.caption(f"**{test['name']}**: {test['input']} → {test['expected']}")
                if len(prob["tests"]) > 2:
                    st.caption(f"... +{len(prob['tests']) - 2} more")
        except:
            pass

    # Code input
    code = st.text_area("Code", height=200, placeholder="Paste code...")

    col1, col2 = st.columns([1, 4])
    with col1:
        eval_btn = st.button("🚀 Evaluate", use_container_width=True)
    with col2:
        st.empty()

    # Results
    if eval_btn:
        if not code.strip():
            st.error("Enter code")
        elif not problem_id:
            st.error("Select problem")
        else:
            with st.spinner("Evaluating..."):
                try:
                    r = requests.post(
                        f"{API_URL}/evaluate",
                        json={"problem_id": problem_id, "language": lang, "code": code, "source": "ui"},
                        timeout=30,
                    )
                    if r.status_code == 200:
                        report = r.json()

                        # Metrics
                        m1, m2, m3, m4 = st.columns(4)
                        exec_data = report.get("execution", {})

                        with m1:
                            st.metric("Score", f"{report.get('overall_score', 0):.0%}", label_visibility="collapsed")
                        with m2:
                            st.metric("Tests", f"{exec_data.get('tests_passed', 0)}/{exec_data.get('tests_total', 0)}", label_visibility="collapsed")
                        with m3:
                            st.metric("Status", exec_data.get("status", "?").upper(), label_visibility="collapsed")
                        with m4:
                            rt = exec_data.get("runtime_ms")
                            st.metric("Time", f"{rt:.0f}ms" if rt else "—", label_visibility="collapsed")

                        # Test results with judge analysis
                        if exec_data.get("test_results"):
                            st.markdown("**Test Results:**")
                            results_data = []
                            for test in exec_data["test_results"]:
                                icon = "✅ PASS" if test["passed"] else "❌ FAIL"
                                row = {
                                    "Status": icon,
                                    "Test": test["test_name"],
                                    "Expected": str(test.get("expected", "—"))[:50],
                                }
                                if not test["passed"]:
                                    row["Actual"] = str(test.get("actual", "—"))[:50]
                                    if test.get("error"):
                                        row["Error"] = test["error"][:50]
                                results_data.append(row)

                            # Show passed tests normally, failed tests in red
                            passed = [r for r in results_data if "PASS" in r["Status"]]
                            failed = [r for r in results_data if "FAIL" in r["Status"]]

                            if passed:
                                with st.expander(f"✅ Passed ({len(passed)})"):
                                    st.dataframe(passed, use_container_width=True, hide_index=True)

                            if failed:
                                with st.expander(f"❌ Failed ({len(failed)})", expanded=True):
                                    st.dataframe(failed, use_container_width=True, hide_index=True)

                                    # Show judge's analysis of failures
                                    judge = report.get("judge")
                                    if judge and "correctness_reasoning" in judge:
                                        correctness = judge["correctness_reasoning"]
                                        st.markdown("**Judge Analysis:**")
                                        st.write(f"*{correctness.get('reasoning', 'No analysis available')}*")
                                        st.caption(f"Confidence: {correctness.get('confidence', 0):.0%}")

                        # Judge scores with reasoning
                        judge = report.get("judge")
                        if judge:
                            st.markdown("**Judge Evaluation:**")
                            criteria = ["correctness_reasoning", "efficiency", "quality", "style"]
                            criterion_labels = ["Correctness", "Efficiency", "Quality", "Style"]

                            for criterion, label in zip(criteria, criterion_labels):
                                if criterion in judge:
                                    score = judge[criterion].get("score", 0)
                                    conf = judge[criterion].get("confidence", 0)
                                    reasoning = judge[criterion].get("reasoning", "—")

                                    with st.expander(f"**{label}**: {score}/5 ({conf:.0%} confidence)"):
                                        st.write(reasoning)
                    else:
                        st.error(f"Error: {r.text[:200]}")
                except Exception as e:
                    st.error(f"Error: {str(e)[:200]}")

# ==================== Tab 2: Batch ====================
with tab2:
    st.markdown("<p style='font-size:12px; color:gray;'>Paste JSON array of submissions to compare</p>", unsafe_allow_html=True)

    batch_input = st.text_area(
        "Submissions",
        height=150,
        placeholder='[{"problem_id":"two-sum","language":"python","code":"...","source":"gpt"}]',
        label_visibility="collapsed"
    )

    if st.button("📈 Analyze", use_container_width=True):
        if not batch_input.strip():
            st.error("Paste JSON")
        else:
            try:
                subs = json.loads(batch_input)
                if not isinstance(subs, list):
                    st.error("Must be JSON array")
                else:
                    results = []
                    pbar = st.progress(0)

                    for i, sub in enumerate(subs):
                        try:
                            r = requests.post(f"{API_URL}/evaluate", json=sub, timeout=30)
                            if r.status_code == 200:
                                results.append({"src": sub.get("source", "?"), "report": r.json()})
                        except:
                            pass
                        pbar.progress((i + 1) / len(subs))

                    if results:
                        st.success(f"Analyzed {len(results)}/{len(subs)}")

                        # Comparison table
                        data = []
                        for res in results:
                            rep = res["report"]
                            ex = rep.get("execution", {})
                            judge = rep.get("judge", {})

                            avg_judge = 0
                            if judge:
                                scores = [j.get("score", 0) for j in judge.values()]
                                avg_judge = sum(scores) / len(scores) if scores else 0

                            data.append({
                                "Source": res["src"],
                                "Overall": f"{rep.get('overall_score', 0):.0%}",
                                "Tests": f"{ex.get('tests_passed', 0)}/{ex.get('tests_total', 0)}",
                                "Correctness": f"{judge.get('correctness_reasoning', {}).get('score', '—')}/5" if judge else "—",
                                "Efficiency": f"{judge.get('efficiency', {}).get('score', '—')}/5" if judge else "—",
                                "Quality": f"{judge.get('quality', {}).get('score', '—')}/5" if judge else "—",
                                "Style": f"{judge.get('style', {}).get('score', '—')}/5" if judge else "—",
                            })

                        st.dataframe(data, use_container_width=True, hide_index=True)

                        # Detailed breakdown for each solution
                        for res in results:
                            rep = res["report"]
                            ex = rep.get("execution", {})
                            judge = rep.get("judge", {})

                            with st.expander(f"📊 {res['src']} — {rep.get('overall_score', 0):.0%}"):
                                col1, col2 = st.columns(2)
                                with col1:
                                    st.write("**Execution**")
                                    st.write(f"• Tests: {ex.get('tests_passed', 0)}/{ex.get('tests_total', 0)}")
                                    st.write(f"• Status: {ex.get('status', '?').upper()}")
                                    if ex.get('runtime_ms'):
                                        st.write(f"• Runtime: {ex.get('runtime_ms'):.0f}ms")

                                with col2:
                                    if judge:
                                        st.write("**Judge Scores**")
                                        for criterion in ["correctness_reasoning", "efficiency", "quality", "style"]:
                                            if criterion in judge:
                                                score = judge[criterion].get("score", 0)
                                                conf = judge[criterion].get("confidence", 0)
                                                label = criterion.replace("_reasoning", "").title()
                                                st.write(f"• {label}: {score}/5 ({conf:.0%})")
            except json.JSONDecodeError:
                st.error("Invalid JSON")
            except Exception as e:
                st.error(f"Error: {str(e)[:100]}")

# Footer
st.markdown("<hr style='margin-top:30px;'/>", unsafe_allow_html=True)
st.markdown("<p style='font-size:11px; color:gray; margin:0;'>⚖️ Code Judge | API: " + API_URL + "</p>", unsafe_allow_html=True)
