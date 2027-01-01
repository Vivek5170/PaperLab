"""Canonical ``Answer:`` key rules for ``solution.tex`` (shared by every importer).

Why this exists
---------------
PaperLab's Builder reads keys with ``extractAnswerKeys`` (``frontend/src/lib/paperDress.js``):
the *tag-stripped visible text* of every ``<p>`` is matched against
``^Answer:\\s*[^)]+\\)\\s*(\\S[^<>]*?)\\s*$`` and each hit is one key, **by position**:
the k-th ``Answer:`` paragraph becomes sub-question k of the block. Consequently

* a key written only as math (``\\textbf{Answer: 1)} $6$``) is blank in the key table, and
  ``$5$ m/s`` shows just ``m/s``: the number is lost;
* ``\\textbf{Answer: 5) }`` (space before the closing brace) or an empty key loses the key;
* a passage (``N-M_paragraph``) needs exactly one ``Answer:`` block per sub-question, in order,
  labelled with the real archive numbers N..M; a combined line such as
  ``\\textbf{Answer: 2)} 1-(B), 2-(A)`` gives one wrong key and shifts the rest;
* any other body paragraph that starts ``Answer: ... )`` is read as an extra key.

``answer_errors`` reports these conditions; ``repair_answer_lines`` and
``rebuild_paragraph_solution`` fix the ones that can be fixed without guessing. Nothing
here solves a question or invents text: repairs move, relabel or re-express text that is
already in the file or in the source key, and they refuse (return the input / ``None``)
whenever a boundary or conversion is not certain.
"""
from __future__ import annotations

import re

from key_text import tex_to_plain

ANSWER_TOKEN = "\\textbf{Answer:"
ANSWER_START = re.compile(r"^[ \t]*\\textbf\{Answer:")
CANON_HEADING = re.compile(r"\\underline\{\\textbf\{Solution for\s+([^}]*?)\}\}")
# One line that is only a "Solution for <number>" heading in any of the shapes models write
# (underline/bold/italic wrappers, hyphen, Q prefix, trailing dot/colon). Prose such as
# "Solution for the first part." is NOT a heading.
HEADING_LINE = re.compile(
    r"^[ \t]*(?:\\(?:underline|textbf|textit)\{)*[ \t]*Solution[ -]for[ \t-]+(?:Q\.?[ \t]*)?\d+[ \t]*[.:]?[ \t]*\}*[ \t]*[.:]?[ \t]*$")
# Structural math that plain text cannot show unambiguously: keep the formula after the key.
STRUCTURAL = re.compile(
    r"\\(?:d|t)?frac|\\sqrt|\\sum|\\int|\\vec|\\hat|\\bar|\\overline|\\dot|\\ddot|\\tilde|\\left|\\oplus|\\mathcal")
NOTE_ONLY = "Only the answer key was supplied in the source; no worked solution is present."
# A unit that IS one of the "no worked solution" notes (anchored: prose that merely contains
# those words, e.g. "There is no solution if v < 0", is real solution text).
_NOTE_UNIT = re.compile(
    r"^\s*(?:\\textit\{)?(?:no worked solution|only the answer key|key only|key preserved?|key\s*:|the printed key|"
    r"no solution was supplied|no solution supplied|no solution provided|key as printed|printed key)", re.I)
# a "Solution for 4:" heading glued in front of the note on the same line
_LEADING_HEADING = re.compile(
    r"^\s*(?:\\(?:underline|textbf|textit)\{)*\s*Solution[ -]for[ \t-]+(?:Q\.?[ \t]*)?[\d][\d\-–]*[ \t]*[.:]?[ \t]*\}*[ \t]*[.:]?[ \t]*")
_SUBKEY = re.compile(r"\b\d{1,3}\s*[-–)]\s*\(?[A-Ea-e]\)?(?![A-Za-z])")


# ----------------------------------------------------------------------------- parsing
def _matching_brace(s, open_index):
    depth = 0
    i = open_index
    while i < len(s):
        if s[i] == "\\":
            i += 2
            continue
        if s[i] == "{":
            depth += 1
        elif s[i] == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return None


def visible_text(tex):
    """What the key table sees: text outside math, commands and braces."""
    s = re.sub(r"\$\$.*?\$\$", " ", tex, flags=re.S)
    s = re.sub(r"\$.*?\$", " ", s, flags=re.S)
    s = re.sub(r"\\\(.*?\\\)", " ", s, flags=re.S)
    s = re.sub(r"\\\[.*?\\\]", " ", s, flags=re.S)
    s = re.sub(r"\\[A-Za-z]+\*?(?:\[[^\]]*\])?", " ", s)
    return s.replace("{", " ").replace("}", " ").strip()


def parse_answer_line(line):
    """Split one ``\\textbf{Answer: L) key} remainder`` line.

    Returns ``dict(label, key, remainder, content)`` or ``None`` when the line is not a
    well-formed Answer block (no closing brace, no ``)`` after the label).
    """
    text = line.strip()
    if not text.startswith(ANSWER_TOKEN):
        return None
    close = _matching_brace(text, text.find("{"))
    if close is None:
        return None
    content = text[text.find("{") + 1:close]
    m = re.match(r"^Answer:\s*([^)]*?)\)(.*)$", content, re.S)
    if not m:
        return None
    return {"label": m.group(1).strip(), "key": m.group(2).strip(),
            "remainder": text[close + 1:].strip(), "content": content}


def starts_with_answer(tex):
    first = next((ln for ln in tex.split("\n") if ln.strip()), "")
    return bool(ANSWER_START.match(first))


def _number_only_in_math(key, remainder):
    """``\\textbf{Answer: 1)} $5$ m/s``: the digits live only in math, so the key table shows ``m/s``."""
    if key:
        return False
    spans = re.findall(r"\$[^$]+\$", remainder)
    return bool(spans) and bool(re.search(r"\d", " ".join(spans))) and not re.search(r"\d", visible_text(remainder))


# ----------------------------------------------------------------------------- source key
def _letters(text):
    return ", ".join(x.upper() for x in re.findall(r"[A-Da-d]", text))


def parse_source_paragraph_key(answer, a, b):
    """Per-sub keys from the source (EJEE) answer of a passage, or ``None`` if not clean.

    Accepts absolute numbering ``3-(A), 4-(C)`` (also ``40-(ACD), 41-(C)``) and
    passage-relative numbering ``1) c · 2) d``. Anything else returns ``None``.
    """
    count = b - a + 1
    s = (answer or "").strip()
    if not s:
        return None
    items = re.findall(r"(\d+)\s*-\s*\(([A-Da-d, ]+)\)", s)
    if len(items) == count and [int(n) for n, _ in items] == list(range(a, b + 1)):
        return [_letters(v) for _, v in items]
    parts = [p.strip() for p in re.split(r"\s*[·•|]\s*", s) if p.strip()]
    relative = []
    for part in parts:
        m = re.fullmatch(r"(\d+)\)\s*([A-Da-d](?:\s*,\s*[A-Da-d])*)", part)
        if not m:
            return None
        relative.append((int(m.group(1)), m.group(2)))
    if len(relative) == count and [n for n, _ in relative] == list(range(1, count + 1)):
        return [_letters(v) for _, v in relative]
    return None


def option_letters_key(answer):
    """``(B)`` / ``A, C`` / ``(A, C)`` -> ``'B'`` / ``'A, C'``; ``None`` if not plainly option letters."""
    m = re.fullmatch(r"\s*\(?\s*([A-Da-d](?:\s*[,;&]\s*[A-Da-d])*)\s*\)?\s*", answer or "")
    return _letters(m.group(1)) if m else None


# ----------------------------------------------------------------------------- checks
def passage_structure_errors(tex, prange, require_headings=True):
    """Problems with the per-sub block structure of a passage solution (what a rebuild can fix)."""
    a, b = prange
    expected = [str(n) for n in range(a, b + 1)]
    errors = []
    labels = []
    for line in tex.split("\n"):
        if ANSWER_TOKEN not in line:
            continue
        info = parse_answer_line(line) if ANSWER_START.match(line) else None
        if info is None:
            continue
        labels.append(info["label"])
        if _SUBKEY.search(visible_text(info["key"] + " " + info["remainder"])):
            errors.append(f"Answer {info['label']}) holds several sub-keys; write one "
                          "\\textbf{Answer: N) key} block per sub-question")
    if labels != expected:
        errors.append(f"passage needs one Answer block per sub-question in order with the real numbers: "
                      f"expected labels {expected}, got {labels}")
    if require_headings:
        headings = [m.group(1).strip() for m in CANON_HEADING.finditer(tex)]
        if headings != expected:
            errors.append("passage needs \\underline{\\textbf{Solution for N}} for each sub-question in order "
                          f"(expected {expected}, got {headings})")
    return errors


def answer_errors(tex, number, prange=None, require_headings=True):
    """Problems the Builder would turn into a missing or wrong key. ``[]`` when fine.

    ``prange`` is ``(a, b)`` for a passage id (``a-b_paragraph``), else ``None``.
    ``require_headings`` may be turned off for key-only passages (no worked solution).
    Only meaningful for a solution that opens with an Answer line.
    """
    errors = []
    answer_lines = [ln for ln in tex.split("\n") if ANSWER_TOKEN in ln]
    for line in answer_lines:
        if not ANSWER_START.match(line):
            errors.append("each \\textbf{Answer: N) ...} block must start its own line")
            continue
        if line.count(ANSWER_TOKEN) > 1:
            errors.append("two Answer blocks on one line: put each on its own line")
        info = parse_answer_line(line)
        if info is None:
            errors.append("malformed Answer line (needs \\textbf{Answer: N) key} with a closing brace)")
            continue
        label = info["label"]
        if info["content"] != info["content"].rstrip():
            errors.append(f"Answer {label}) has a space before the closing brace: the Markdown bridge then "
                          "loses the bold and the key; write \\textbf{Answer: N) key} or \\textbf{Answer: N)} key")
        if "[UNREADABLE" in line:
            errors.append(f"Answer {label}) contains [UNREADABLE]; a key must be plain readable text "
                          "(write Not explicitly stated in source. if the source gives no conclusion)")
        shown = visible_text(info["key"] + " " + info["remainder"])
        if not re.search(r"[^\s(){}\[\],.;:$\\]", shown):
            errors.append(f"Answer {label}) has no visible plain-text key: the key table ignores math. "
                          "Write the key as text inside the bold braces, e.g. \\textbf{Answer: 3) 2.5 m/s} "
                          "and put any TeX formula after the closing brace")
        elif _number_only_in_math(info["key"], info["remainder"]):
            errors.append(f"Answer {label}) keeps its number only inside math, so the key table shows just "
                          f"{shown!r}: write the whole key as text inside the bold braces")
    if prange is None:
        if len(answer_lines) > 1:
            errors.append(f"{len(answer_lines)} Answer lines for a single question: keep exactly one and merge "
                          "multi-part answers into its key, e.g. \\textbf{Answer: 6) (a) 5 m/s, (b) 7 m/s}")
    else:
        errors.extend(passage_structure_errors(tex, prange, require_headings))
    # Any other paragraph starting "Answer: ... )" is read by the Builder as an extra key.
    for paragraph in re.split(r"\n\s*\n", tex):
        if ANSWER_TOKEN in paragraph or not paragraph.strip():
            continue
        if re.match(r"Answer:\s*[^)]+\)", re.sub(r"\s+", " ", visible_text(paragraph))):
            errors.append("a body paragraph starting 'Answer: ...)' is read as an extra key; reword it")
            break
    return errors


def paragraph_stem_errors(question_tex, a, b):
    """Sub-question stems of a passage must carry the real archive numbers (``\\textbf{48.}``)."""
    missing = []
    for n in range(a, b + 1):
        bold = r"\\textbf\{\s*(?:Q\.?\s*)?%d\s*[.)]?\s*\}" % n
        plain = r"(?m)^\s*\(?%d[.)]\s" % n
        if not (re.search(bold, question_tex) or re.search(plain, question_tex)):
            missing.append(str(n))
    if missing:
        return [f"passage sub-question stems {', '.join(missing)} missing: number each stem with its real "
                f"archive number ({a}..{b}), e.g. \\textbf{{{a}.}}, not 1) 2) 3)"]
    return []


# ----------------------------------------------------------------------------- repairs
def repair_answer_lines(tex, number=None, source_answer=None):
    """Fix broken Answer lines that need no guessing. Valid lines are returned untouched.

    * trailing space before the closing brace (``\\textbf{Answer: 5) }``): the Markdown bridge
      does not treat ``**...**`` with inner trailing space as bold, so the key is lost -> the
      space is removed (``\\textbf{Answer: 5)} (c) text`` and ``\\textbf{Answer: 1) B}`` are
      both valid and stay as they are);
    * key only in math (``\\textbf{Answer: 1)} $v = 2$ m/s``, ``$5$ m/s``) -> the whole text
      converted by ``tex_to_plain`` and written inside the braces (skipped when it is not
      certain); a structural formula (fraction, root, sum, vector) stays after the braces;
    * empty key and a source key that is plainly option letters -> those letters.
    """
    if not starts_with_answer(tex):
        return tex
    lines = tex.split("\n")
    for i, line in enumerate(lines):
        if not ANSWER_START.match(line) or line.count(ANSWER_TOKEN) != 1:
            continue
        info = parse_answer_line(line)
        if info is None or "[UNREADABLE" in line or re.search(r"[$\\]", info["key"]):
            continue                      # math/commands inside the braces is handled by the caller
        label, key, rest = info["label"], info["key"], info["remainder"]
        changed = info["content"] != info["content"].rstrip()
        if not key:
            spans = re.findall(r"\$[^$]+\$", rest)
            leftover = re.sub(r"\$[^$]+\$", "", rest)
            if not rest:
                letters = option_letters_key(source_answer) if source_answer else None
                if letters:
                    key, changed = letters, True
            elif spans and (not re.search(r"[A-Za-z0-9]", leftover) or _number_only_in_math(key, rest)):
                plain = tex_to_plain(rest)
                if plain:
                    key = plain
                    rest = " ".join(span for span in spans if STRUCTURAL.search(span))
                    changed = True
        if changed:
            head = f"\\textbf{{Answer: {label}) {key}}}" if key else f"\\textbf{{Answer: {label})}}"
            lines[i] = head + (" " + rest if rest else "")
    return "\n".join(lines)


# ---- passage solutions: one canonical block per sub-question ----------------------------
_HEAD = "\x00HEADING\x00"


def _marker(n):
    """A sub-question marker at the start of a unit: ``\\textbf{N.}``, ``N.`` or ``(N)``.

    A decimal such as ``3.5 m/s`` is not a marker: the separator must be followed by
    whitespace or the end of the text.
    """
    return re.compile(r"^\s*(?:\\textbf\{\s*%d\s*[.)]?\s*\}|\(?%d[.)](?=\s|$))[ \t]*" % (n, n))


def _balanced(text):
    """True when no ``$$`` display or ``\\begin`` environment is left open in ``text``."""
    return text.count("$$") % 2 == 0 and len(re.findall(r"\\begin\{", text)) == len(re.findall(r"\\end\{", text))


def _blocks(solution):
    """Body units of a solution: Answer lines are dropped, heading lines become a sentinel unit,
    everything else keeps its blank-line structure. -> list of [text, separator]."""
    lines = []
    for line in solution.strip("\n").split("\n"):
        if ANSWER_TOKEN in line and ANSWER_START.match(line):
            continue                                   # only the Answer LINE goes, never its neighbours
        lines.append(_HEAD if HEADING_LINE.match(line) else line)
    text = "\n".join(lines)
    text = re.sub(re.escape(_HEAD), "\n\n" + _HEAD + "\n\n", text)
    parts = re.split(r"(\n\s*\n)", text.strip("\n"))
    units = []
    for i in range(0, len(parts), 2):
        if parts[i].strip():
            units.append([parts[i], parts[i + 1] if i + 1 < len(parts) else ""])
    return units


def _split_unit(unit, a, b):
    """Split one unit at lines that start a sub-question marker (never inside an open ``$$``/``\\begin``)."""
    pieces, current = [], []
    for ln in unit.split("\n"):
        if current and _balanced("\n".join(current)) and any(_marker(n).match(ln) for n in range(a, b + 1)):
            pieces.append("\n".join(current))
            current = []
        current.append(ln)
    pieces.append("\n".join(current))
    return pieces


def _body_units(solution, a, b):
    """Body units without headings; a unit holding several sub-markers is split at them."""
    out = []
    for unit, sep in _blocks(solution):
        if unit.strip() == _HEAD:
            continue
        pieces = _split_unit(unit, a, b)
        out.extend([piece, "\n\n"] for piece in pieces[:-1])
        out.append([pieces[-1], sep])
    return out


def _marker_starts(body, a, b):
    """{sub: unit index} when the units carry the sub-question markers in order, else None."""
    starts, nxt = {}, a
    if body:
        for n in range(a, b + 1):
            if _marker(n).match(body[0][0]):
                nxt = n          # the solution may open with a later sub (earlier subs have no text)
                break
    for i, (unit, _) in enumerate(body):
        if nxt <= b and _marker(nxt).match(unit):
            starts[nxt] = i
            nxt += 1
    return starts if starts and nxt == b + 1 else None


def _heading_starts(solution, a, b):
    """{sub: unit index} from the file's own ``Solution for`` heading lines, when there is one per sub."""
    positions, body_count = [], 0
    for unit, _ in _blocks(solution):
        if unit.strip() == _HEAD:
            positions.append(body_count)
        else:
            body_count += len(_split_unit(unit, a, b))      # same indexes as _body_units
    if len(positions) != b - a + 1 or positions != sorted(set(positions)):
        return None
    return {a + k: p for k, p in enumerate(positions)}


def _is_note_only(body):
    """True when every unit is just one of the 'no worked solution' notes (ignoring a glued heading)."""
    texts = [_LEADING_HEADING.sub("", u, count=1) for u, _ in body]
    return all(not t.strip() or (_NOTE_UNIT.match(t) and len(t) < 300) for t in texts)


def rebuild_paragraph_solution(solution, a, b, source_answer):
    """Canonical per-sub blocks for a passage solution, or ``None`` when not derivable.

    Keys come from the source answer (``parse_source_paragraph_key``); the solution text is
    re-assembled from the original blocks only (nothing is retyped), split where the text
    itself marks each sub-question (``\\textbf{N.}`` markers or its own headings). If neither
    boundary exists the caller keeps the original and validation reports the problem.
    """
    keys = parse_source_paragraph_key(source_answer, a, b)
    if not keys:
        return None
    body = _body_units(solution, a, b)
    order = list(range(a, b + 1))
    if _is_note_only(body):
        starts = {}
        note_only = True
    else:
        note_only = False
        starts = _marker_starts(body, a, b) or _heading_starts(solution, a, b)
        if not starts or max(starts.values()) >= len(body):
            return None
    blocks = []
    for k, n in enumerate(order):
        head = "\\textbf{Answer: %d) %s}\n\n\\underline{\\textbf{Solution for %d}}\n\n" % (n, keys[k], n)
        if note_only or n not in starts:
            blocks.append(head + NOTE_ONLY)
            continue
        lo = 0 if n == a else starts[n]
        later = [starts[x] for x in order[k + 1:] if x in starts]
        hi = later[0] if later else len(body)
        text = ""
        for j, (unit, sep) in enumerate(body[lo:hi]):
            if lo + j == starts[n]:
                unit = _marker(n).sub("", unit, count=1)
            text += unit + (sep if j < hi - lo - 1 else "")
        blocks.append(head + (text.strip("\n") or NOTE_ONLY))
    return "\n\n".join(blocks) + "\n"
