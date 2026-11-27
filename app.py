from __future__ import annotations

import pandas as pd
import streamlit as st

from failure_tree import figure_to_png_bytes, render_failure_tree_figure
from pdf_report import generate_rca_pdf_bytes
from scoring_engine import (
    aggregate_confirmatory_tests,
    collect_evidence_options,
    filter_candidate_rules,
    load_knowledge_base,
    load_rules_dataframe,
    score_root_causes,
)

st.set_page_config(
    page_title="Prostho Failure Forensics",
    page_icon="🦷",
    layout="wide",
    initial_sidebar_state="expanded",
)

@st.cache_data
def get_kb():
    return load_knowledge_base()

@st.cache_data
def get_rules_df():
    return load_rules_dataframe()

kb = get_kb()
rules_df = get_rules_df()

# Sidebar: Language & Case Inputs
with st.sidebar:
    lang = st.radio("Language / اللغة", ["English", "العربية"], horizontal=True)
    is_ar = lang == "العربية"

    st.markdown("### " + ("بيانات الحالة (Case Inputs)" if is_ar else "Case Profile & Inputs"))
    case_id = st.text_input("رقم الحالة / Case ID" if is_ar else "Case / Patient Reference", value="CASE-001")
    tooth_site = st.text_input("السن / الموقع (Tooth / Site)" if is_ar else "Tooth / Arch Site", value="#16 (Maxillary First Molar)")
    service_duration = st.selectbox(
        "مدة الاستخدام قبل الفشل" if is_ar else "Time in Service",
        ["< 1 month (Early)", "1–12 months", "1–3 years", "3–5 years", "> 5 years"],
        index=2,
    )

    rest_options = {"ANY": "All / Any Restoration Type"} | {
        r["id"]: r["name"] for r in kb["restoration_types"]
    }
    selected_rest_id = st.selectbox(
        "نوع التركيبة (Restoration Type)" if is_ar else "Restoration Type",
        options=list(rest_options.keys()),
        format_func=lambda k: rest_options[k],
        index=1,
    )

    mat_options = {"ANY": "All / Any Material Class"} | {
        m["id"]: m["name"] for m in kb["materials"]
    }
    selected_mat_id = st.selectbox(
        "نوع المادة (Material Class)" if is_ar else "Restorative Material",
        options=list(mat_options.keys()),
        format_func=lambda k: mat_options[k],
        index=1,
    )

    fm_options = {fm["id"]: f"{fm['name']} [{fm['domain']}]" for fm in kb["failure_modes"]}
    selected_fm_id = st.selectbox(
        "نوع الفشل (Observed Failure Mode)" if is_ar else "Observed Failure Mode",
        options=list(fm_options.keys()),
        format_func=lambda k: fm_options[k],
        index=0,
    )

# Lookup selected metadata
rest_info = next((r for r in kb["restoration_types"] if r["id"] == selected_rest_id), None)
mat_info = next((m for m in kb["materials"] if m["id"] == selected_mat_id), None)
fm_info = next(fm for fm in kb["failure_modes"] if fm["id"] == selected_fm_id)

# Header
st.title("🦷 Prostho Failure Forensics" + (" — نظام التحقيق العلمي لفشل التركيبات" if is_ar else " — Root Cause Analysis System"))
st.caption(
    "قاعدة معرفة طبية موثّقة من 56 مرجعاً علمياً محكّماً (PubMed Central) | 10 أنواع تركيبات • 11 فئة مواد • 13 نوع فشل • 38 قاعدة موزونة"
    if is_ar
    else "Evidence-based prosthodontic root-cause engine grounded in 56 peer-reviewed PubMed Central studies | 10 Restorations • 11 Materials • 13 Failure Modes • 38 Weighted Rules"
)

# Material & Restoration Benchmark Strip
with st.expander("📋 " + ("المواصفات القياسية للمادة والتركيبة المختارة" if is_ar else "Verified Material & Restoration Design Benchmarks"), expanded=False):
    c1, c2 = st.columns(2)
    with c1:
        if mat_info:
            st.markdown(f"**{mat_info['name']}**")
            st.write(f"- **Flexural Strength:** {mat_info['flexural_strength_mpa']}")
            st.write(f"- **Fracture Toughness:** {mat_info['fracture_toughness_mpa_m05']}")
            st.write(f"- **Minimum Thickness / Spec:** {mat_info['min_thickness_mm']}")
            st.write(f"- **Bonding Protocol:** {mat_info['bonding_protocol']}")
            st.write(f"- **Primary Vulnerability:** {mat_info['primary_vulnerabilities']}")
        else:
            st.info("Select a specific material class in the sidebar to view mechanical benchmarks.")
    with c2:
        if rest_info:
            st.markdown(f"**{rest_info['name']}**")
            st.write(f"- **Category:** {rest_info['category']}")
            st.write(f"- **Design Thresholds:** {rest_info['key_design_specs']}")
            st.write(f"- **Sources:** {', '.join(rest_info['source_ids'])}")
        else:
            st.info("Select a specific restoration type in the sidebar to view design thresholds.")

# Filter candidate rules & build dynamic evidence checklists
candidates = filter_candidate_rules(kb, selected_fm_id, selected_rest_id, selected_mat_id)
supp_signals, refu_signals = collect_evidence_options(candidates)

st.subheader("1. " + ("إدخال الأدلة الإكلينيكية والمعملية (Evidence Selection)" if is_ar else "Clinical & Laboratory Evidence Selection"))
col_s, col_r = st.columns(2)
with col_s:
    st.markdown("**" + ("أدلة تدعم أسباباً معينة (Supporting Evidence — ترفع الاحتمال)" if is_ar else "Supporting Evidence (Increases Likelihood)") + "**")
    selected_supp = set(
        st.multiselect(
            "اختر الأدلة الموجودة في الحالة:" if is_ar else "Select observed supporting findings:",
            options=supp_signals,
            default=[],
            key=f"supp_{selected_fm_id}_{selected_rest_id}_{selected_mat_id}",
        )
    )
with col_r:
    st.markdown("**" + ("أدلة تستبعد أو تضعف أسباباً (Refuting / Exclusion Evidence — تقلل الاحتمال)" if is_ar else "Refuting / Exclusion Evidence (Decreases Likelihood)") + "**")
    selected_refu = set(
        st.multiselect(
            "اختر الأدلة التي تستبعد سبباً معيناً:" if is_ar else "Select observed refuting / ruling-out findings:",
            options=refu_signals,
            default=[],
            key=f"refu_{selected_fm_id}_{selected_rest_id}_{selected_mat_id}",
        )
    )

# Run Weighted Scoring Engine
ranked_causes = score_root_causes(candidates, selected_supp, selected_refu)
confirmatory_tests = aggregate_confirmatory_tests(ranked_causes, top_n=3)

# Tabs for Analysis, Failure Tree, Confirmatory Tests, and Knowledge Base Explorer
tab1, tab2, tab3, tab4 = st.tabs(
    [
        "📊 " + ("ترتيب الأسباب الجذرية" if is_ar else "Ranked Root Causes"),
        "🌳 " + ("شجرة الفشل (Failure Tree)" if is_ar else "Failure Tree (NetworkX)"),
        "🔬 " + ("الاختبارات التأكيدية" if is_ar else "Confirmatory Tests"),
        "📚 " + ("قاعدة البيانات الكاملة" if is_ar else "Knowledge Base Explorer"),
    ]
)

with tab1:
    st.subheader("Ranked Root Cause Analysis")
    for idx, item in enumerate(ranked_causes, start=1):
        pct = item["probability_pct"]
        badge = "🚫 EXCLUDED" if item["hard_excluded"] else f"**{pct:.1f}%** (Score: {item['raw_score']:.0f})"
        with st.container(border=True):
            top_l, top_r = st.columns([4, 1])
            with top_l:
                st.markdown(f"#### #{idx} · {item['cause']}")
                st.caption(f"Branch: `{item['branch']}` · Rule ID: `{item['rule_id']}` · Source: [{item['source_id']}]({item['source_url']})")
            with top_r:
                st.markdown(badge)
            st.progress(min(1.0, pct / 100.0))
            st.write(f"**Mechanism:** {item['mechanism']}")
            if item["matched_supporting"]:
                st.success("**Matched Supporting Evidence:** " + "; ".join(f"{e['signal']} (+{e['delta']})" for e in item["matched_supporting"]))
            if item["matched_refuting"]:
                st.warning("**Matched Refuting Evidence:** " + "; ".join(f"{e['signal']} ({e['delta']})" for e in item["matched_refuting"]))

with tab2:
    st.subheader("Directed Failure Tree (Root → Branches → Ranked Leaves)")
    fig = render_failure_tree_figure(fm_info["name"], ranked_causes)
    tree_png_bytes = figure_to_png_bytes(fig)
    st.image(tree_png_bytes, use_container_width=True)

with tab3:
    st.subheader("Prioritized Clinical & Laboratory Confirmatory Tests")
    if confirmatory_tests:
        for i, t in enumerate(confirmatory_tests, start=1):
            st.markdown(
                f"{i}. **{t['test']}**  \n"
                f"   ↳ Targets: *{t['target_cause']}* ({t['probability_pct']}) — [{t['source_id']}]({t['source_url']})"
            )
    else:
        st.info("No active candidate causes remaining.")

    st.divider()
    st.markdown("#### Full Forensic Test Reference Catalog")
    st.dataframe(pd.DataFrame(kb["confirmatory_test_catalog"])[["test_id", "category", "name", "detects", "source_id"]], use_container_width=True, hide_index=True)

with tab4:
    st.subheader("Complete 38-Rule Pandas Knowledge Base")
    st.dataframe(rules_df, use_container_width=True, hide_index=True)

# PDF Download Section
st.divider()
case_meta = {
    "case_id": case_id,
    "tooth_site": tooth_site,
    "service_duration": service_duration,
    "restoration_name": rest_options[selected_rest_id],
    "material_name": mat_options[selected_mat_id],
    "failure_mode_name": fm_info["name"],
}
pdf_bytes = generate_rca_pdf_bytes(
    case_metadata=case_meta,
    restoration_info=rest_info,
    material_info=mat_info,
    ranked_causes=ranked_causes,
    confirmatory_tests=confirmatory_tests,
    tree_png_bytes=tree_png_bytes,
)

st.download_button(
    label="📄 " + ("تحميل تقرير التحليل الجنائي (Root Cause Analysis PDF)" if is_ar else "Download Root Cause Analysis PDF Report"),
    data=pdf_bytes,
    file_name=f"RCA_{case_id}_{selected_fm_id}.pdf",
    mime="application/pdf",
    type="primary",
    use_container_width=True,
)
