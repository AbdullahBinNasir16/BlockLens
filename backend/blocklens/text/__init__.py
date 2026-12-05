"""The AI text layer (DECISIONS.md, 2026-12-04).

Reads what a project says about itself on its own website, has a language
model list the checkable claims with the sentence each came from, and checks
every claim against GoPlus with fixed rules. The model reads; it never
judges, and nothing here feeds the risk model.

    fetch.py    the website, as plain text, safely
    extract.py  the model call: claims and their quotes
    check.py    the verdicts, by fixed rules
    service.py  the three together, cached and budgeted
"""
