import io
from html import escape

import streamlit as st
from reportlab.lib.pagesizes import letter
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from preprocess import parse_section_block
from retriever import LegalRetriever


@st.cache_resource
def get_retriever():
    return LegalRetriever()

def inject_custom_styles():
    st.markdown(
        """
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

            :root {
                --bg: #0b1020;
                --panel: rgba(17, 24, 39, 0.82);
                --panel-border: rgba(255, 255, 255, 0.10);
                --text: #e5e7eb;
                --muted: #9ca3af;
                --accent: #7c3aed;
                --accent-2: #06b6d4;
            }

            html, body, [class*="css"] {
                font-family: 'Inter', sans-serif;
            }

            .stApp {
                background:
                    radial-gradient(circle at top left, rgba(124, 58, 237, 0.20), transparent 30%),
                    radial-gradient(circle at top right, rgba(6, 182, 212, 0.18), transparent 28%),
                    linear-gradient(180deg, #050816 0%, #0b1020 55%, #0f172a 100%);
                color: var(--text);
            }

            section[data-testid="stSidebar"] {
                background: rgba(8, 12, 24, 0.86);
                border-right: 1px solid rgba(255, 255, 255, 0.08);
            }

            .hero {
                padding: 2rem 2rem 1.5rem;
                border: 1px solid var(--panel-border);
                border-radius: 28px;
                background: linear-gradient(135deg, rgba(17, 24, 39, 0.92), rgba(15, 23, 42, 0.70));
                box-shadow: 0 20px 60px rgba(0, 0, 0, 0.28);
                margin-bottom: 1.25rem;
            }

            .hero-kicker {
                text-transform: uppercase;
                letter-spacing: 0.18em;
                font-size: 0.72rem;
                color: #c4b5fd;
                margin-bottom: 0.6rem;
                font-weight: 700;
            }

            .hero h1 {
                font-size: clamp(2rem, 4vw, 3.6rem);
                line-height: 1.05;
                margin: 0;
                color: #ffffff;
                font-weight: 800;
            }

            .hero p {
                margin: 0.9rem 0 0;
                max-width: 780px;
                color: rgba(229, 231, 235, 0.82);
                font-size: 1.02rem;
                line-height: 1.7;
            }

            .search-panel {
                border: 1px solid var(--panel-border);
                border-radius: 24px;
                background: rgba(15, 23, 42, 0.72);
                padding: 1.35rem;
                box-shadow: 0 18px 42px rgba(0, 0, 0, 0.18);
                margin-bottom: 1.25rem;
            }

            .section-label {
                color: #cbd5e1;
                font-size: 0.9rem;
                font-weight: 600;
                margin-bottom: 0.5rem;
                letter-spacing: 0.02em;
            }

            .result-card {
                border: 1px solid rgba(255, 255, 255, 0.09);
                border-radius: 22px;
                background: rgba(15, 23, 42, 0.78);
                padding: 1.15rem 1.2rem;
                margin-bottom: 1rem;
                box-shadow: 0 14px 40px rgba(0, 0, 0, 0.18);
            }

            .result-card h3 {
                margin: 0.25rem 0 0;
                color: #ffffff;
                font-size: 1.12rem;
            }

            .card-topline {
                display: flex;
                align-items: center;
                justify-content: space-between;
                gap: 0.8rem;
                flex-wrap: wrap;
            }

            .chip-row {
                display: flex;
                gap: 0.45rem;
                flex-wrap: wrap;
            }

            .chip {
                display: inline-flex;
                align-items: center;
                padding: 0.34rem 0.7rem;
                border-radius: 999px;
                background: rgba(124, 58, 237, 0.15);
                border: 1px solid rgba(124, 58, 237, 0.28);
                color: #e9d5ff;
                font-size: 0.76rem;
                font-weight: 700;
                letter-spacing: 0.02em;
            }

            .chip.secondary {
                background: rgba(6, 182, 212, 0.12);
                border-color: rgba(6, 182, 212, 0.28);
                color: #cffafe;
            }

            .card-preview {
                margin-top: 0.9rem;
                color: rgba(229, 231, 235, 0.85);
                line-height: 1.65;
                font-size: 0.95rem;
            }

            .meta-grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
                gap: 0.8rem;
                margin-top: 0.9rem;
            }

            .meta-box {
                padding: 0.85rem 0.9rem;
                border-radius: 16px;
                background: rgba(255, 255, 255, 0.03);
                border: 1px solid rgba(255, 255, 255, 0.06);
            }

            .meta-label {
                color: #94a3b8;
                text-transform: uppercase;
                letter-spacing: 0.12em;
                font-size: 0.67rem;
                margin-bottom: 0.35rem;
                font-weight: 700;
            }

            .meta-value {
                color: #f8fafc;
                line-height: 1.6;
                font-size: 0.92rem;
                white-space: pre-wrap;
            }

            .empty-state {
                border: 1px solid rgba(255, 255, 255, 0.09);
                border-radius: 24px;
                background: rgba(15, 23, 42, 0.76);
                padding: 1.5rem;
                color: #e2e8f0;
                text-align: center;
                box-shadow: 0 14px 40px rgba(0, 0, 0, 0.18);
            }

            .empty-state h3 {
                margin: 0 0 0.5rem;
                color: #ffffff;
            }

            .metrics-row {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
                gap: 0.8rem;
                margin: 1rem 0 1.25rem;
            }

            .metric-card {
                padding: 0.95rem 1rem;
                border-radius: 18px;
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.07);
            }

            .metric-label {
                color: #94a3b8;
                font-size: 0.72rem;
                text-transform: uppercase;
                letter-spacing: 0.12em;
                font-weight: 700;
            }

            .metric-value {
                color: #ffffff;
                margin-top: 0.25rem;
                font-size: 1.1rem;
                font-weight: 700;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def truncate(text, limit=220):
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def render_result_card(result, rank):
    parsed = parse_section_block(result["text"])
    origin = "Local match" if result.get("origin") == "local" else "API match"
    source = result.get("source", "Unknown")

    section = escape(parsed.get("section") or "Unknown section")
    title = escape(parsed.get("title") or "Not specified")
    preview = escape(truncate(parsed.get("legal_provision") or parsed.get("applicable_scenarios") or parsed.get("charges_action") or result.get("text", ""), 260))

    return f"""
    <div class="result-card">
        <div class="card-topline">
            <div>
                <div class="section-label">Match {rank}</div>
                <h3>{section}</h3>
            </div>
            <div class="chip-row">
                <span class="chip">{escape(origin)}</span>
                <span class="chip secondary">{escape(source)}</span>
            </div>
        </div>
        <div class="card-preview">{preview}</div>
        <div class="meta-grid">
            <div class="meta-box">
                <div class="meta-label">Title</div>
                <div class="meta-value">{title}</div>
            </div>
        </div>
    </div>
    """


def render_detail_block(result):
    parsed = parse_section_block(result["text"])
    rows = [
        ("Section", parsed.get("section")),
        ("Title", parsed.get("title")),
        ("Legal Provision", parsed.get("legal_provision")),
        ("Applicable Scenarios", parsed.get("applicable_scenarios")),
        ("Landmark Case Law", parsed.get("landmark_case_law")),
        ("Charges / Action", parsed.get("charges_action")),
    ]

    blocks = []
    for label, value in rows:
        blocks.append(
            f"<div class='meta-box'><div class='meta-label'>{escape(label)}</div><div class='meta-value'>{escape(value or 'Not specified')}</div></div>"
        )

    return "<div class='meta-grid'>" + "".join(blocks) + "</div>"

def generate_pdf(query, results):
    """Generates a downloadable PDF Legal Advisory Report."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle('TitleStyle', parent=styles['Heading1'], fontSize=15, leading=18, spaceAfter=10)
    sub_style = ParagraphStyle('SubStyle', parent=styles['Normal'], fontSize=10, textColor='#555555', spaceAfter=12)
    heading_style = ParagraphStyle('HeadStyle', parent=styles['Heading2'], fontSize=11, leading=14, spaceBefore=8, spaceAfter=4)
    body_style = ParagraphStyle('BodyStyle', parent=styles['Normal'], fontSize=9.5, leading=13, spaceAfter=6)

    story = [
        Paragraph("LEGAL ADVISORY & STATUTE ANALYSIS REPORT", title_style),
        Paragraph(f"<b>Incident Description:</b> {escape(query)}", sub_style),
        Spacer(1, 8)
    ]
    
    for i, res in enumerate(results, 1):
        parsed = parse_section_block(res["text"])
        story.append(Paragraph(f"<b>{i}. {escape(parsed.get('section') or 'Unknown section')}</b>", heading_style))

        clean_pdf_text = "<br/>".join([
            f"<b>Title:</b> {escape(parsed.get('title') or 'Not specified')}",
            f"<b>Legal Provision:</b> {escape(parsed.get('legal_provision') or 'Not specified')}",
            f"<b>Applicable Scenarios:</b> {escape(parsed.get('applicable_scenarios') or 'Not specified')}",
            f"<b>Landmark Case Law:</b> {escape(parsed.get('landmark_case_law') or 'Not specified')}",
            f"<b>Charges / Action:</b> {escape(parsed.get('charges_action') or 'Not specified')}",
        ])
        story.append(Paragraph(clean_pdf_text, body_style))
        story.append(Spacer(1, 8))
    
    doc.build(story)
    buffer.seek(0)
    return buffer

st.set_page_config(page_title="Legal Document Retrieval", page_icon="L", layout="wide")

inject_custom_styles()

st.markdown(
    """
    <div class="hero">
        <div class="hero-kicker">Leagal Document Retrieval</div>
        <h1>Legal Document Retrieval System</h1>
        <p>Describe the incident in plain language and retrieve matching sections, provisions, and action points from the local legal database.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

retriever = get_retriever()

with st.sidebar:
    st.markdown("### Search settings")
    st.caption("Local ChromaDB search is used first.")
    if retriever.api_client.enabled:
        st.success("External API fallback enabled")
        st.caption("API results are only shown when they still match the query.")
    else:
        st.info("External API fallback is disabled")
        st.caption("Set LEGAL_API_URL to enable a free/legal API fallback.")

    st.markdown("### Tips")
    st.caption("Add the core incident, key facts, dates, amounts, and the suspected action.")

with st.form("incident_analysis_form"):
    st.markdown('<div class="search-panel">', unsafe_allow_html=True)
    query = st.text_area(
        "Describe the incident or scenario",
        placeholder="For example: Paid an advance for land, signed an agreement, and the owner later sold the property to someone else.",
        height=120,
        label_visibility="visible",
    )
    submitted = st.form_submit_button("Analyze query")
    st.markdown('</div>', unsafe_allow_html=True)

if submitted:
    if not query.strip():
        st.warning("Please enter an incident description first.")
    else:
        with st.spinner("Analyzing the query against the legal database..."):
            results = retriever.search(query, top_k=3)

        if not results:
            st.markdown(
                """
                <div class="empty-state">
                    <h3>No matching data found</h3>
                    <p>Try rewriting the incident with a few more concrete details such as the act, amount, location, or timeline.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f"""
                <div class="metrics-row">
                    <div class="metric-card">
                        <div class="metric-label">Matching sections</div>
                        <div class="metric-value">{len(results)}</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-label">Mode</div>
                        <div class="metric-value">Semantic + keyword</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-label">Status</div>
                        <div class="metric-value">Ready</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            pdf_data = generate_pdf(query, results)
            st.download_button(
                label="Download full legal analysis report",
                data=pdf_data,
                file_name="Legal_Section_Analysis_Report.pdf",
                mime="application/pdf",
            )

            st.markdown("### Matched sections")
            for i, res in enumerate(results, 1):
                st.markdown(render_result_card(res, i), unsafe_allow_html=True)
                with st.expander("Open full details", expanded=False):
                    st.markdown(render_detail_block(res), unsafe_allow_html=True)