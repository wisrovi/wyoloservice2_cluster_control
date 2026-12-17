"""Custom theme applicator for NeuralForge Cluster Control Streamlit UI."""

import os
import streamlit as st


def apply_custom_theme() -> None:
    """Injects high-density dark IDE theme styling into the Streamlit app.

    Returns:
        None.
    """
    css_path = os.path.join(os.path.dirname(__file__), "theme.css")
    if os.path.exists(css_path):
        with open(css_path, "r", encoding="utf-8") as f:
            css_content = f.read()
    else:
        css_content = "/* Default fallback theme */"

    st.markdown(f"<style>{css_content}</style>", unsafe_allow_html=True)
