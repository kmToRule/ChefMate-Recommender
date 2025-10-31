import streamlit as st

class SessionState:
    def __init__(self, **kwargs):
        for key, val in kwargs.items():
            setattr(self, key, val)

def get(**kwargs):
    """Gets a SessionState object for the current session."""
    return st.session_state if hasattr(st, "session_state") else SessionState(**kwargs)
