"""Answer-key rules: what the Builder's key parser reads, and the repairs that need no guessing."""
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import answer_key as ak
from importer import normalize_rendering, validate_item

# The Builder (frontend/src/lib/paperDress.js extractAnswerKeys) reads the tag-stripped text of
# each paragraph with this pattern; the tests use the same rule as an independent oracle.
BUILDER_KEY = re.compile(r"^Answer:\s*[^)]+\)\s*(\S[^<>]*?)\s*$")


def builder_keys(tex):
    keys = []
    for paragraph in re.split(r"\n\s*\n", tex):
        text = re.sub(r"\s+", " ", ak.visible_text(re.sub(r"\\textbf\{([^{}]*)\}", r"\1", paragraph)))
        m = BUILDER_KEY.match(text)
        if m:
            keys.append(m.group(1).strip())
    return keys


# ----------------------------------------------------------------------------- parsing
def test_visible_text_ignores_math_and_commands():
    assert ak.visible_text(r"$6$") == ""
    assert ak.visible_text(r"\textbf{Answer: 1) 6} $6$").split() == ["Answer:", "1)", "6"]


def test_parse_answer_line_parts():
    info = ak.parse_answer_line(r"\textbf{Answer: 3) B} $v=2$")
    assert (info["label"], info["key"], info["remainder"]) == ("3", "B", "$v=2$")
    info = ak.parse_answer_line(r"\textbf{Answer: 1)} 6")
    assert (info["label"], info["key"], info["remainder"]) == ("1", "", "6")
    assert ak.parse_answer_line(r"\textbf{Answer: 1) 6") is None       # unbalanced brace
    assert ak.parse_answer_line("Answer: 1) 6") is None


def test_source_paragraph_key_accepts_absolute_and_relative_numbering():
    assert ak.parse_source_paragraph_key("3-(A), 4-(C), 5-(A)", 3, 5) == ["A", "C", "A"]
    assert ak.parse_source_paragraph_key("40-(ACD), 41-(C)", 40, 41) == ["A, C, D", "C"]
    assert ak.parse_source_paragraph_key("1) c · 2) d", 21, 22) == ["C", "D"]
    assert ak.parse_source_paragraph_key("1) b, d · 2) b", 30, 31) == ["B, D", "B"]
    for bad in ("", "15.00", "(A)", "3-(A)", "1-(B), 5-(A)", "a, b, c, d"):
        assert ak.parse_source_paragraph_key(bad, 3, 4) is None


def test_option_letters_key():
    assert ak.option_letters_key("(B)") == "B"
    assert ak.option_letters_key("A, C") == "A, C"
    assert ak.option_letters_key("(A,C)") == "A, C"
    assert ak.option_letters_key("2.5") is None
    assert ak.option_letters_key("") is None


# ----------------------------------------------------------------------------- checks
GOOD = "\\textbf{Answer: 3) 2.5 m/s}\n\n\\underline{\\textbf{Solution for 3}}\n\nWorking."


def test_valid_single_key_has_no_errors():
    assert ak.answer_errors(GOOD, "3") == []
    assert ak.answer_errors("\\textbf{Answer: 3)} (B)\n\nNo worked solution was supplied.", "3") == []
    assert ak.answer_errors("\\textbf{Answer: 3) B} $\\frac{a}{b}$\n\nx", "3") == []
    assert ak.answer_errors("\\textbf{Answer: 3) Not explicitly stated in source.}\n\nx", "3") == []


@pytest.mark.parametrize("line, fragment", [
    (r"\textbf{Answer: 1)} $6$", "no visible plain-text key"),
    (r"\textbf{Answer: 1)}", "no visible plain-text key"),
    (r"\textbf{Answer: 5) } (c) Between B and C", "space before the closing brace"),
    (r"\textbf{Answer: 6) [UNREADABLE]}", "[UNREADABLE]"),
    (r"\textbf{Answer: 6) 4} \textbf{Answer: 7) 5}", "two Answer blocks on one line"),
])
def test_single_key_defects_are_reported(line, fragment):
    errors = ak.answer_errors(line + "\n\nbody", "1")
    assert any(fragment in e for e in errors), errors


def test_single_question_must_have_exactly_one_answer_line():
    tex = "\\textbf{Answer: 7) 8.97 s}\n\n\\textbf{Answer: 7) 9.92 s}\n\nbody"
    assert any("Answer lines for a single question" in e for e in ak.answer_errors(tex, "7"))


def test_body_paragraph_starting_with_answer_is_a_key_leak():
    tex = GOOD + "\n\nAnswer: 3) the speed is 2.5 m/s"
    assert any("extra key" in e for e in ak.answer_errors(tex, "3"))
    assert ak.answer_errors(GOOD + "\n\nAnswer: x times", "3") == []          # no "N)": not read as a key


PASSAGE = ("\\textbf{Answer: 13) B}\n\n\\underline{\\textbf{Solution for 13}}\n\nfirst\n\n"
           "\\textbf{Answer: 14) D}\n\n\\underline{\\textbf{Solution for 14}}\n\nsecond\n")


def test_valid_passage_has_no_errors_and_builder_sees_one_key_per_sub():
    assert ak.answer_errors(PASSAGE, "13-14_paragraph", (13, 14)) == []
    assert builder_keys(PASSAGE) == ["B", "D"]


@pytest.mark.parametrize("tex", [
    "\\textbf{Answer: 2)} 1-(B), 2-(A)\n\n\\underline{\\textbf{Solution for 2}}\n\nx",
    "\\textbf{Answer: 3), 4-(C), 5-(A)}\n\n\\underline{\\textbf{Solution for 3}}\n\nx",
    "\\textbf{Answer: 13-14)} (B), (D)\n\n\\underline{\\textbf{Solution for 13}}\n\nx",
])
def test_combined_or_misnumbered_passage_keys_are_rejected(tex):
    assert ak.answer_errors(tex, "13-14_paragraph", (13, 14))


def test_passage_blocks_must_be_in_order_with_headings():
    swapped = PASSAGE.replace("Answer: 13)", "Answer: X)").replace("Answer: 14)", "Answer: 13)").replace("Answer: X)", "Answer: 14)")
    assert any("expected labels" in e for e in ak.answer_errors(swapped, "13-14_paragraph", (13, 14)))
    no_heading = PASSAGE.replace("\\underline{\\textbf{Solution for 14}}", "Solution for 14")
    assert any("Solution for N" in e for e in ak.answer_errors(no_heading, "13-14_paragraph", (13, 14)))
    local = PASSAGE.replace("Answer: 13)", "Answer: 1)").replace("Answer: 14)", "Answer: 2)")
    assert any("expected labels" in e for e in ak.answer_errors(local, "13-14_paragraph", (13, 14)))


def test_passage_stems_need_real_numbers():
    assert ak.paragraph_stem_errors("Passage.\n\n\\textbf{48.} a\n\n\\textbf{49.} b", 48, 49) == []
    assert ak.paragraph_stem_errors("Passage.\n\n48. a\n\n49. b", 48, 49) == []
    errors = ak.paragraph_stem_errors("Passage.\n\n\\textbf{1)} a\n\n\\textbf{2)} b", 48, 49)
    assert errors and "48, 49" in errors[0]


# ----------------------------------------------------------------------------- repairs
def test_repair_leaves_valid_lines_alone_and_is_idempotent():
    for tex in (GOOD, "\\textbf{Answer: 3)} (B)\n\nx", "\\textbf{Answer: 3) B} $\\frac{a}{b}$\n\nx"):
        assert ak.repair_answer_lines(tex, "3", "(B)") == tex


def test_repair_removes_space_before_closing_brace():
    fixed = ak.repair_answer_lines("\\textbf{Answer: 5) } (c) Between mark-B and mark-C\n\nx", "5")
    assert fixed.startswith("\\textbf{Answer: 5)} (c) Between mark-B and mark-C")
    assert builder_keys(fixed) == ["(c) Between mark-B and mark-C"]
    assert ak.repair_answer_lines(fixed, "5") == fixed


def test_repair_turns_math_only_key_into_visible_text():
    fixed = ak.repair_answer_lines("\\textbf{Answer: 1)} $v_2 = 7.65\\ \\text{m/s}$\n\nx", "1")
    assert fixed.startswith("\\textbf{Answer: 1) v₂ = 7.65 m/s}")
    assert builder_keys(fixed) == ["v₂ = 7.65 m/s"]
    structural = ak.repair_answer_lines("\\textbf{Answer: 1)} $\\sqrt{\\dfrac{3gl}{20}}$\n\nx", "1")
    assert structural.startswith("\\textbf{Answer: 1) √(3gl/20)} $\\sqrt{\\dfrac{3gl}{20}}$")
    assert builder_keys(structural) == ["√(3gl/20)"]
    several = ak.repair_answer_lines("\\textbf{Answer: 2)} $x = 1$, $y = 2$\n\nx", "2")
    assert several.startswith("\\textbf{Answer: 2) x = 1, y = 2}")


def test_repair_skips_math_it_cannot_convert_with_certainty():
    tex = "\\textbf{Answer: 1)} $\\binom{n}{2}$\n\nx"
    assert ak.repair_answer_lines(tex, "1") == tex
    tex = "\\textbf{Answer: 1)} $x$ and then prose\n\nx"
    assert ak.repair_answer_lines(tex, "1") == tex


def test_repair_fills_empty_key_only_from_plain_option_letters():
    assert ak.repair_answer_lines("\\textbf{Answer: 4)}\n\nx", "4", "(C)").startswith("\\textbf{Answer: 4) C}")
    assert ak.repair_answer_lines("\\textbf{Answer: 4)}\n\nx", "4", "A, C").startswith("\\textbf{Answer: 4) A, C}")
    for source in ("", None, "2.5", "(see key image on card)", "3-(A), 4-(C)"):
        tex = "\\textbf{Answer: 4)}\n\nx"
        assert ak.repair_answer_lines(tex, "4", source) == tex


def test_repair_ignores_text_without_an_answer_line():
    assert ak.repair_answer_lines("plain stem text", "1", "(B)") == "plain stem text"


# ----------------------------------------------------------------------------- passage rebuild
MALFORMED_MARKERS = (
    "\\textbf{Answer: 2)} 1-(B), 2-(A)\n\n\\underline{\\textbf{Solution for 2}}\n\n"
    "\\textbf{1.} Energy is conserved.\n\n$$E = mgh$$\n\n\\includegraphics[width=\\linewidth]{figures/sfig1.png}\n\n"
    "\\textbf{2.} Hence the speed is $v$.\n")


def test_rebuild_splits_combined_key_at_the_sub_markers():
    built = ak.rebuild_paragraph_solution(MALFORMED_MARKERS, 1, 2, "1-(B), 2-(A)")
    assert ak.answer_errors(built, "1-2_paragraph", (1, 2)) == []
    assert builder_keys(built) == ["B", "A"]
    assert built.startswith("\\textbf{Answer: 1) B}\n\n\\underline{\\textbf{Solution for 1}}\n\nEnergy is conserved.")
    assert "\\textbf{1.}" not in built and "\\textbf{2.}" not in built           # stale markers removed
    assert "$$E = mgh$$" in built and "figures/sfig1.png" in built               # body kept verbatim
    assert built.index("Hence the speed") > built.index("Answer: 2) A")


def test_rebuild_uses_the_files_own_headings_when_there_are_no_markers():
    tex = ("\\textbf{Answer: 3), 4-(C), 5-(A)}\n\n\\underline{\\textbf{Solution for 3}}\n\nalpha\n\n"
           "\\underline{\\textbf{Solution for 3}}\n\nbeta\n\n\\underline{Solution-for-5}\n\ngamma\n")
    built = ak.rebuild_paragraph_solution(tex, 3, 5, "3-(A), 4-(C), 5-(A)")
    assert builder_keys(built) == ["A", "C", "A"]
    assert [m.group(1) for m in ak.CANON_HEADING.finditer(built)] == ["3", "4", "5"]
    assert built.index("alpha") < built.index("beta") < built.index("gamma")


def test_rebuild_of_key_only_passage_uses_the_note():
    tex = ("\\textbf{Answer: 10) (A), 18) (D)}\n\n\\underline{\\textbf{Solution for 10}}\n\n"
           "No worked solution was supplied in source. The printed keys are (A) and (D).\n")
    built = ak.rebuild_paragraph_solution(tex, 17, 18, "(A)") or ak.rebuild_paragraph_solution(tex, 17, 18, "17-(A), 18-(D)")
    assert builder_keys(built) == ["A", "D"]
    assert built.count(ak.NOTE_ONLY) == 2


def test_rebuild_refuses_when_boundaries_or_keys_are_not_derivable():
    no_boundaries = "\\textbf{Answer: 2)} 1-(B), 2-(A)\n\nOne long undivided solution text.\n"
    assert ak.rebuild_paragraph_solution(no_boundaries, 1, 2, "1-(B), 2-(A)") is None
    assert ak.rebuild_paragraph_solution(MALFORMED_MARKERS, 1, 2, "") is None
    assert ak.rebuild_paragraph_solution(MALFORMED_MARKERS, 1, 2, "15.00") is None


def test_rebuild_is_idempotent_on_canonical_text():
    built = ak.rebuild_paragraph_solution(MALFORMED_MARKERS, 1, 2, "1-(B), 2-(A)")
    assert ak.rebuild_paragraph_solution(built, 1, 2, "1-(B), 2-(A)") == built


# ----------------------------------------------------------------------------- importer integration
def test_normalize_rendering_rebuilds_a_malformed_passage_solution():
    out = normalize_rendering(MALFORMED_MARKERS, "1-2_paragraph", "1-(B), 2-(A)")
    assert ak.answer_errors(out, "1-2_paragraph", (1, 2)) == []
    assert normalize_rendering(out, "1-2_paragraph", "1-(B), 2-(A)") == out
    # without the source key nothing can be derived: text is left for validation to reject
    assert normalize_rendering(MALFORMED_MARKERS, "1-2_paragraph") == MALFORMED_MARKERS


def test_normalize_rendering_repairs_single_question_keys_only_when_broken():
    out = normalize_rendering("\\textbf{Answer: 1)} $v = 2\\ \\text{m/s}$\n\nx", "1")
    assert out.startswith("\\textbf{Answer: 1) v = 2 m/s}")
    assert normalize_rendering("\\textbf{Answer: 4)}\n\nx", "4", "(C)").startswith("\\textbf{Answer: 4) C}")
    untouched = "\\textbf{Answer: 5)} (B)"
    assert normalize_rendering(untouched, "5") == untouched


def _folder(tmp_path, monkeypatch, question, solution):
    (tmp_path / "figures").mkdir(exist_ok=True)
    (tmp_path / "question.tex").write_text(question, encoding="utf-8")
    (tmp_path / "solution.tex").write_text(solution, encoding="utf-8")
    monkeypatch.setitem(sys.modules, "directory_manager", SimpleNamespace(get_question_dir=lambda *a: tmp_path))


def test_validate_item_rejects_what_the_builder_cannot_read(tmp_path, monkeypatch):
    _folder(tmp_path, monkeypatch, "Question", "\\textbf{Answer: 1)} $6$\n\n\\underline{\\textbf{Solution for 1}}\n\nWork " + "x" * 60)
    assert any("no visible plain-text key" in e for e in validate_item(1, "1", True))
    _folder(tmp_path, monkeypatch, "Question", "\\textbf{Answer: 1) 6}\n\n\\underline{\\textbf{Solution for 1}}\n\nWork " + "x" * 60)
    assert validate_item(1, "1", True) == []


def test_validate_item_checks_every_sub_block_of_a_passage(tmp_path, monkeypatch):
    bad = "\\textbf{Answer: 4)} 3-(B), 4-(A)\n\n\\underline{\\textbf{Solution for 4}}\n\n" + "x" * 80
    stems = "Passage.\n\n\\textbf{3.} a\n\n\\textbf{4.} b"
    _folder(tmp_path, monkeypatch, stems, bad)
    errors = validate_item(1, "3-4_paragraph", True)
    assert any("expected labels" in e for e in errors), errors
    good = ("\\textbf{Answer: 3) B}\n\n\\underline{\\textbf{Solution for 3}}\n\n" + "a" * 60 + "\n\n"
            "\\textbf{Answer: 4) A}\n\n\\underline{\\textbf{Solution for 4}}\n\n" + "b" * 60)
    _folder(tmp_path, monkeypatch, stems, good)
    assert validate_item(1, "3-4_paragraph", True) == []
    # local stems 1) 2) in a passage that is really 3-4: the Builder cannot relabel them
    _folder(tmp_path, monkeypatch, "Passage.\n\n\\textbf{1)} a\n\n\\textbf{2)} b", good)
    assert any("stems 3, 4 missing" in e for e in validate_item(1, "3-4_paragraph", True))


def test_validate_item_treats_described_unreadable_markers_as_unreadable(tmp_path, monkeypatch):
    _folder(tmp_path, monkeypatch, "Stem [UNREADABLE - image truncated]", "\\textbf{Answer: 1) B}\n\nNo worked solution supplied in source.")
    assert any("unreadable content requires review" in e for e in validate_item(1, "1", False, has_key=True))


# ----------------------------------------------------------------------------- regressions from review
HEAD4 = "\\underline{\\textbf{Solution for 4}}"


def test_rebuild_keeps_text_that_follows_an_answer_line_without_a_blank_line():
    tex = ("\\textbf{Answer: 4) A}\nFirst line of body kept?\n\n" + HEAD4 + "\n\n\\textbf{4.} Use energy.\n\n"
           "\\textbf{Answer: 5) B} $v=\\frac12$\n\n\\textbf{5.} Use momentum.\n")
    built = ak.rebuild_paragraph_solution(tex, 4, 5, "4-(A), 5-(B)")
    assert "First line of body kept?" in built and "Use energy." in built and "Use momentum." in built
    assert ak.answer_errors(built, "4-5_paragraph", (4, 5)) == []


def test_a_decimal_at_the_start_of_a_unit_is_not_a_sub_marker():
    tex = ("\\textbf{Answer: 3)} 3-(A), 4-(B)\n\n\\underline{\\textbf{Solution for 3}}\n\n\\textbf{3.} Start.\n\n"
           "3.5 m/s is the speed.\n\n\\textbf{4.} Next sub gives 7.\n")
    built = ak.rebuild_paragraph_solution(tex, 3, 4, "3-(A), 4-(B)")
    assert "3.5 m/s is the speed." in built
    assert built.index("3.5 m/s") < built.index("Answer: 4)")


def test_no_split_inside_an_open_display_or_environment():
    tex = ("\\textbf{Answer: 3)} 3-(A), 4-(B)\n\n\\textbf{3.} Energy: $$\nE=1\n4) $$ wait\n\n\\textbf{4.} Then.\n")
    built = ak.rebuild_paragraph_solution(tex, 3, 4, "3-(A), 4-(B)")
    assert "Energy: $$\nE=1\n4) $$ wait" in built


def test_real_solution_text_that_mentions_no_solution_is_not_replaced_by_the_note():
    tex = ("\\textbf{Answer: 4)} 4-(A), 5-(B)\n\n\\textbf{4.} There is no solution if $v<0$, so take $v=2$.\n\n"
           "\\textbf{5.} Use momentum.\n")
    built = ak.rebuild_paragraph_solution(tex, 4, 5, "4-(A), 5-(B)")
    assert "There is no solution if" in built and ak.NOTE_ONLY not in built


def test_prose_starting_with_solution_for_is_not_a_heading():
    for prose in ("Solution for the first part.", "Solution for case 1 is simple", "Solution for 2\nv = 3"):
        assert not any(ak.HEADING_LINE.match(line) for line in prose.split("\n")[:1]) or prose.startswith("Solution for 2")
    assert not ak.HEADING_LINE.match("Solution for the first part.")
    assert not ak.HEADING_LINE.match("Solution for case 1")
    for heading in ("\\underline{\\textbf{Solution for 4}}", "\\underline{Solution-for 5}", "\\underline{\\textit{Solution for 4.}}",
                    "Solution for Q.10", "\\underline{Solution for 7:}"):
        assert ak.HEADING_LINE.match(heading), heading
    tex = ("\\textbf{Answer: 4)} 4-(A), 5-(B)\n\n\\textbf{4.} Start.\n\nSolution for the first part.\n\n\\textbf{5.} Next.\n")
    assert "Solution for the first part." in ak.rebuild_paragraph_solution(tex, 4, 5, "4-(A), 5-(B)")


def test_repair_keeps_separators_between_math_spans():
    assert ak.repair_answer_lines("\\textbf{Answer: 1)} $3$ -- $5$\n\nx", "1").startswith("\\textbf{Answer: 1) 3 -- 5}")
    assert ak.repair_answer_lines("\\textbf{Answer: 1)} $3$ = $5$\n\nx", "1").startswith("\\textbf{Answer: 1) 3 = 5}")


def test_a_number_only_inside_math_is_reported_and_repaired():
    tex = "\\textbf{Answer: 1)} $5$ m/s\n\nbody"
    assert any("only inside math" in e for e in ak.answer_errors(tex, "1"))
    fixed = ak.repair_answer_lines(tex, "1")
    assert fixed.startswith("\\textbf{Answer: 1) 5 m/s}") and builder_keys(fixed) == ["5 m/s"]
    assert ak.answer_errors(fixed, "1") == []
    assert ak.repair_answer_lines("\\textbf{Answer: 1)} $x$ and then prose\n\nx", "1") == "\\textbf{Answer: 1)} $x$ and then prose\n\nx"


def test_keys_that_merely_contain_digit_dash_letter_are_not_combined_keys():
    tex = "\\textbf{Answer: 32) 2-electron}\n\n" + "\\underline{\\textbf{Solution for 32}}\n\nbody"
    errors = ak.answer_errors(tex, "31-32_paragraph", (31, 32))
    assert not any("several sub-keys" in e for e in errors)
    assert ak.answer_errors("\\textbf{Answer: 31) 1-(B), 2-(A)}\n\nx", "31-32_paragraph", (31, 32))


def test_key_only_passage_does_not_need_headings_but_a_solved_one_does():
    tex = "\\textbf{Answer: 31) B}\n\n\\textbf{Answer: 32) C}\n"
    assert ak.answer_errors(tex, "31-32_paragraph", (31, 32), require_headings=False) == []
    assert any("Solution for N" in e for e in ak.answer_errors(tex, "31-32_paragraph", (31, 32)))


def test_stem_numbers_in_common_forms_are_accepted():
    for stems in ("\\textbf{Q.48} a\n\n\\textbf{Q.49} b", "\\textbf{48} a\n\n\\textbf{49} b", "(48) a\n\n(49) b", "48. a\n\n49. b"):
        assert ak.paragraph_stem_errors(stems, 48, 49) == [], stems
    assert ak.paragraph_stem_errors("48. a only", 48, 49)


def test_normalize_rendering_never_overwrites_a_structurally_correct_passage():
    good = ("\\textbf{Answer: 3) B}\n\n\\underline{\\textbf{Solution for 3}}\n\nfirst\n\n"
            "\\textbf{Answer: 4) D}\n\n\\underline{\\textbf{Solution for 4}}\n\nsecond\n\nAnswer: 4) extra stray key\n")
    # the model's own (different) keys and text are kept; the stray paragraph is left for validation to reject
    assert normalize_rendering(good, "3-4_paragraph", "3-(A), 4-(C)") == good
