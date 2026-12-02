"""Shared CITYMIND visual design system."""

from html import escape

import streamlit as st

def apply_theme():

    st.markdown("""
    <style>

    .block-container {
        max-width: 1440px;
        padding-top: 2.2rem;
        padding-bottom: 3rem;
    }

    [data-testid="stSidebar"] {
        background: #0D1726;
        border-right: 1px solid #223247;
    }

    [data-testid="stSidebarNav"] {
        display: none;
    }

    h1, h2, h3 {
        letter-spacing: -0.035em;
    }

    [data-testid="stMetric"] {
        background: #111E2E;
        border: 1px solid #26374B;
        border-radius: 14px;
        padding: 18px;
        min-height: 115px;
    }

    [data-testid="stMetricValue"] {
        font-weight: 650;
        font-size: 1.8rem;
    }

    [data-testid="stMetricLabel"] {
        color: #B3C2D5;
    }

    .cm-brand {
        font-size: 1.8rem;
        font-weight: 800;
        letter-spacing: -0.05em;
        color: #F1F5F9;
    }

    .cm-brand span {
        color: #2DD4BF;
    }

    .cm-brand-subtitle {
        font-size: 0.68rem;
        letter-spacing: 0.13em;
        color: #94A3B8;
        margin-bottom: 1.4rem;
    }

    .cm-hero {
        background: linear-gradient(
            120deg, #102C38, #101C30
        );
        border: 1px solid #24505A;
        border-radius: 20px;
        padding: 2rem;
        margin-bottom: 1.5rem;
    }

    .cm-eyebrow {
        color: #5EEAD4;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.13em;
        margin-bottom: 0.8rem;
    }

    .cm-hero-title {
        font-size: clamp(1.8rem, 3vw, 2.8rem);
        font-weight: 750;
        line-height: 1.15;
        letter-spacing: -0.045em;
        color: #F1F5F9;
        margin-bottom: 0.8rem;
    }

    .cm-hero-description {
        font-size: 1rem;
        line-height: 1.7;
        color: #B8CED9;
        max-width: 680px;
    }

    .cm-location {
        color: #94A3B8;
        font-size: 0.8rem;
        margin-top: 1.4rem;
    }

    .cm-empty {
        border: 1px dashed #33465B;
        border-radius: 14px;
        padding: 2.8rem 1.5rem;
        text-align: center;
        background: #0D1726;
        margin: 0.7rem 0;
    }

    .cm-empty-icon {
        color: #5EEAD4;
        font-size: 2rem;
        margin-bottom: 0.8rem;
    }

    .cm-empty-title {
        font-weight: 650;
        font-size: 1.05rem;
        color: #E2E8F0;
        margin-bottom: 0.5rem;
    }

    .cm-empty-description {
        color: #94A3B8;
        font-size: 0.9rem;
        line-height: 1.6;
    }

    .cm-step {
        background: #111E2E;
        border: 1px solid #26374B;
        border-radius: 12px;
        padding: 1.2rem;
        min-height: 150px;
    }

    .cm-step-number {
        color: #2DD4BF;
        font-weight: 700;
        font-size: 0.8rem;
        letter-spacing: 0.1em;
    }

    .cm-step-title {
        color: #F1F5F9;
        font-size: 1.05rem;
        font-weight: 650;
        margin: 0.6rem 0;
    }

    .cm-step-description {
        color: #94A3B8;
        font-size: 0.85rem;
        line-height: 1.5;
    }

    .stButton button {
        border-radius: 10px;
        font-weight: 600;
    }

    .cm-footer {
        border-top: 1px solid #26374B;
        padding-top: 1rem;
        margin-top: 2rem;
        color: #94A3B8;
        font-size: 0.75rem;
    }

    @media (max-width: 768px) {
        .block-container {
            padding-left: 1rem;
            padding-right: 1rem;
        }

        .cm-hero {
            padding: 1.3rem;
        }
    }

    
    /* CITYMIND V3 compact layout */

    .block-container {
        max-width: 1600px;
        padding-top: 1.1rem;
        padding-bottom: 1.5rem;
        padding-left: 1.8rem;
        padding-right: 1.8rem;
    }

    [data-testid="stSidebar"] {
        min-width: 230px;
        max-width: 230px;
    }

    [data-testid="stSidebarUserContent"] {
        padding-top: 1.2rem;
    }

    [data-testid="stVerticalBlock"] {
        gap: 0.7rem;
    }

    .cm-brand {
        font-size: 1.65rem;
    }

    .cm-brand-subtitle {
        font-size: 0.60rem;
        margin-bottom: 0.7rem;
    }

    .cm-hero {
        padding: 1.2rem 1.5rem;
        margin-bottom: 0.5rem;
        border-radius: 14px;
    }

    .cm-eyebrow {
        font-size: 0.68rem;
        margin-bottom: 0.45rem;
    }

    .cm-hero-title {
        font-size: clamp(1.5rem, 2.3vw, 2.1rem);
        margin-bottom: 0.45rem;
    }

    .cm-hero-description {
        font-size: 0.88rem;
        line-height: 1.5;
        max-width: 900px;
    }

    .cm-location {
        margin-top: 0.65rem;
        font-size: 0.75rem;
    }

    [data-testid="stMetric"] {
        padding: 12px 15px;
        min-height: 90px;
        border-radius: 12px;
    }

    [data-testid="stMetricValue"] {
        font-size: 1.65rem;
    }

    .cm-empty {
        padding: 1.5rem 1rem;
        margin: 0.3rem 0;
    }

    .cm-empty-icon {
        font-size: 1.5rem;
        margin-bottom: 0.4rem;
    }

    .cm-step {
        min-height: 110px;
        padding: 0.8rem;
    }

    .cm-step-title {
        font-size: 0.95rem;
        margin: 0.35rem 0;
    }

    .cm-step-description {
        font-size: 0.8rem;
    }

    hr {
        margin: 0.8rem 0 !important;
    }

    @media (max-width: 768px) {
        .block-container {
            padding-left: 1rem;
            padding-right: 1rem;
        }

        .cm-hero {
            padding: 1rem;
        }
    }


    /* CITYMIND navigation contrast */

    [data-testid="stSidebar"] button[kind="primary"] {
        background: #153D43;
        color: #5EEAD4;
        border: 1px solid #2DD4BF;
    }

    [data-testid="stSidebar"] button[kind="primary"] p {
        color: #5EEAD4;
    }

</style>
    """, unsafe_allow_html=True)

def brand():

    st.markdown("""
    <div class="cm-brand">
        CITY<span>MIND</span>
    </div>
    <div class="cm-brand-subtitle">
        URBAN INTELLIGENCE PLATFORM
    </div>
    """, unsafe_allow_html=True)

def hero():

    st.markdown("""
    <div class="cm-hero">
        <div class="cm-eyebrow">
            AI-POWERED ENVIRONMENTAL INTELLIGENCE
        </div>
        <div class="cm-hero-title">
            Smarter cities.
            Clearer decisions.
        </div>
        <div class="cm-hero-description">
            Monitor environmental signals. Understand risks.
            Make informed decisions.
        </div>
        <div class="cm-location">
            İzmir, Türkiye &nbsp; · &nbsp;
            Environmental monitoring workspace
        </div>
    </div>
    """, unsafe_allow_html=True)

def empty_state(title, description):

    st.markdown(f"""
    <div class="cm-empty">
        <div class="cm-empty-icon">◎</div>
        <div class="cm-empty-title">
            {escape(title)}
        </div>
        <div class="cm-empty-description">
            {escape(description)}
        </div>
    </div>
    """, unsafe_allow_html=True)

def pipeline():

    steps = [
        (
            "01", "Observe",
            "Collect and validate environmental measurements."
        ),
        (
            "02", "Detect",
            "Identify unusual patterns and potential risks."
        ),
        (
            "03", "Investigate",
            "Gather evidence and evaluate possible explanations."
        ),
        (
            "04", "Explain",
            "Produce transparent, evidence-driven findings."
        ),
    ]

    for column, step in zip(st.columns(4), steps):

        number, title, description = step

        with column:
            st.markdown(f"""
            <div class="cm-step">
                <div class="cm-step-number">
                    STEP {escape(number)}
                </div>
                <div class="cm-step-title">
                    {escape(title)}
                </div>
                <div class="cm-step-description">
                    {escape(description)}
                </div>
            </div>
            """, unsafe_allow_html=True)

def footer():

    st.markdown("""
    <div class="cm-footer">
        CITYMIND Intelligence Platform
        &nbsp; · &nbsp; Development Preview
        &nbsp; · &nbsp; Evidence-driven by design
    </div>
    """, unsafe_allow_html=True)
