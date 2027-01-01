import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qtype_hint import item_qtype_hint, qtype_hint


@pytest.mark.parametrize("tag, exam, answer, qtype, confidence", [
    ("Single correct", "", "(B)", "scq", "high"),
    ("Multiple correct", "", "A, C", "msq", "high"),
    ("Matrix match", "", "A-P, B-Q", "mtx", "high"),
    ("Numerical", "", "2.50", "num", "high"),
    ("Integer type", "jadv", "7", "nni", "medium"),
    ("Integer type", "JEE Advanced", "7", "nni", "medium"),
    ("Integer type", "jmain", "-3", "int", "medium"),
    ("Integer type", "JEE Main 2021", "-3", "int", "medium"),
])
def test_tag_states_the_response_format(tag, exam, answer, qtype, confidence):
    hint = qtype_hint(tag, exam, answer)
    assert (hint["qtype"], hint["confidence"]) == (qtype, confidence)
    assert tag in hint["reason"]


@pytest.mark.parametrize("tag, exam, answer", [
    ("Integer type", "", "7"),                 # integer response, but the sign rule is not recorded
    ("Integer type", "some book", "7"),
    ("Integer type", "Domain of physics", "7"),        # "Main" inside another word is not JEE Main
    ("Integer type", "Advancement", "7"),
    ("Single correct", "", "A, C"),            # key lists several options: the tag is probably wrong
    ("Subjective", "", "2.5"),                 # no response format
    ("Book problem (as printed)", "", ""),
    ("Paragraph", "", "3-(A), 4-(C)"),
    ("Passage – numerical", "", "1) 5 · 2) 7"),
    ("", "jadv", "7"),
    (None, "jadv", "7"),
])
def test_no_hint_when_the_tag_does_not_decide_the_type(tag, exam, answer):
    assert qtype_hint(tag, exam, answer) is None


def test_single_correct_with_an_image_key_still_hints_scq():
    assert qtype_hint("Single correct", "", "(see key image on card)")["qtype"] == "scq"


def test_item_hint_uses_the_single_mapped_row_only():
    row = {"qtype": "Integer type", "exam": "JEE Advanced", "type": "jadv", "answer": "4"}
    assert item_qtype_hint([row])["qtype"] == "nni"
    assert item_qtype_hint([row, dict(row)]) is None          # merged passage: never hinted
    assert item_qtype_hint([{"qtype": None, "exam": None, "type": None, "answer": None}]) is None
    assert item_qtype_hint([]) is None
