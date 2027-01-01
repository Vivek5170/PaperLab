"""Response-format hint from the source's own EJEE tag.

EJEE rows carry a ``qtype`` tag that states the response format for most questions
(``Integer type``, ``Numerical``, ``Single correct``, ``Multiple correct``, ``Matrix match``).
The extractor model used to be told to ignore it and re-derive the type from the image; a
re-conversion of ~17,600 questions showed that is where most qtype errors came from (an
``Integer type`` question read as ``num`` is by far the largest group).

``qtype_hint`` turns the tag into a hint for the model and a cross-check for the run; it never
overrides the model. It returns ``None`` whenever the tag does not determine a PaperLab type
(Subjective / Book problem / Paragraph / passage tags, missing tags, ambiguous cases), so it can
only add information, never invent it.

PaperLab types: ``scq`` one correct option, ``msq`` one or more, ``mtx`` match table,
``num`` numerical entry (decimals allowed), ``int`` signed integer entry, ``nni`` non-negative
integer entry (a 0-9 digit grid or "non-negative integer"). EJEE does not record the sign rule of
an integer question; it follows from the exam: JEE Advanced integer questions use the
non-negative digit grid (``nni``), JEE Main integer questions accept a signed integer (``int``).
"""
from __future__ import annotations

import re


def _option_letters(answer):
    text = re.sub(r"\(see key[^)]*\)", "", answer or "")
    return set(re.findall(r"(?<![A-Za-z])([A-Da-d])(?![A-Za-z])", text))


def qtype_hint(source_qtype, exam="", answer=""):
    """``{'qtype', 'confidence', 'reason'}`` for one EJEE tag, or ``None`` if it decides nothing."""
    tag = (source_qtype or "").strip()
    if tag == "Matrix match":
        return {"qtype": "mtx", "confidence": "high", "reason": "EJEE tag: Matrix match"}
    if tag == "Multiple correct":
        return {"qtype": "msq", "confidence": "high", "reason": "EJEE tag: Multiple correct"}
    if tag == "Numerical":
        return {"qtype": "num", "confidence": "high", "reason": "EJEE tag: Numerical"}
    if tag == "Single correct":
        if len(_option_letters(answer)) > 1:
            return None          # the key lists several options: the tag is probably wrong
        return {"qtype": "scq", "confidence": "high", "reason": "EJEE tag: Single correct"}
    if tag == "Integer type":
        exam = exam or ""
        if re.search(r"\bjadv\b|\bAdvanced\b", exam, re.I):
            return {"qtype": "nni", "confidence": "medium",
                    "reason": "EJEE tag: Integer type, JEE Advanced (non-negative integer digit grid)"}
        if re.search(r"\bjmain\b|\bMain\b", exam, re.I):
            return {"qtype": "int", "confidence": "medium",
                    "reason": "EJEE tag: Integer type, JEE Main (signed integer entry)"}
        return None              # integer response, but the sign rule is unknown: read it from the card
    return None


def item_qtype_hint(question_rows):
    """Hint for a mapped item (one EJEE row); merged passages and untagged items return ``None``."""
    rows = [r for r in question_rows if r.get("qtype")]
    if len(question_rows) != 1 or not rows:
        return None
    row = rows[0]
    exam = f"{row.get('exam') or ''} {row.get('type') or ''}"
    return qtype_hint(row["qtype"], exam, row.get("answer") or "")
