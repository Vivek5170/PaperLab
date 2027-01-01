"""Deterministic TeX -> plain Unicode text for short answer keys.

PaperLab's key table shows only the *visible text* of an ``Answer:`` paragraph.
Math spans (``$...$``) render but carry no text, so a key written only as math
shows up blank in the builder. ``tex_to_plain`` turns a short TeX key into text
the key table can display (``\\dfrac{\\mu_0 I}{2r}`` -> ``(μ₀ I)/2r``).

It is intentionally conservative: anything it does not fully understand (an
unknown command, an unbalanced group, a superscript it cannot express) makes it
return ``None``. Callers must then keep the original text or ask for a rewrite,
never guess.

Output rules (they match what the importer's Answer-line check allows):
* no ``$``, ``{``, ``}``, ``^`` and no backslash command;
* ``\\_``, ``\\%``, ``\\&`` and ``\\#`` are the only backslashes kept;
* letter subscripts without a Unicode form are written ``v\\_B``.
"""
from __future__ import annotations

import re
import unicodedata

GREEK = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "varepsilon": "ε",
    "zeta": "ζ", "eta": "η", "theta": "θ", "vartheta": "θ", "iota": "ι", "kappa": "κ",
    "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ", "pi": "π", "rho": "ρ", "varrho": "ρ",
    "sigma": "σ", "tau": "τ", "upsilon": "υ", "phi": "φ", "varphi": "φ", "chi": "χ",
    "psi": "ψ", "omega": "ω", "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ",
    "Xi": "Ξ", "Pi": "Π", "Sigma": "Σ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω",
    "hbar": "ħ", "ell": "ℓ",
}
# Binary/relational symbols are padded with spaces so "a\times b" reads "a × b".
SPACED = {
    "times": "×", "cdot": "·", "approx": "≈", "simeq": "≈", "sim": "∼", "le": "≤", "leq": "≤",
    "leqslant": "≤", "ge": "≥", "geq": "≥", "geqslant": "≥", "ne": "≠", "neq": "≠", "pm": "±",
    "mp": "∓", "rightarrow": "→", "to": "→", "Rightarrow": "⇒", "leftarrow": "←",
    "propto": "∝", "equiv": "≡", "therefore": "∴", "gg": "≫", "ll": "≪",
}
SYMBOLS = {
    "uparrow": "↑", "downarrow": "↓", "searrow": "↘", "nearrow": "↗", "swarrow": "↙",
    "nwarrow": "↖", "infty": "∞", "circ": "°", "degree": "°", "angle": "∠",
    "measuredangle": "∠", "perp": "⊥", "parallel": "∥", "ldots": "...", "dots": "...",
    "cdots": "...", "partial": "∂", "nabla": "∇", "int": "∫", "sum": "Σ", "langle": "⟨",
    "rangle": "⟩", "oplus": "⊕", "imath": "i", "jmath": "j", "prime": "′", "AA": "Å",
}
FUNCTIONS = {
    "sin", "cos", "tan", "cot", "sec", "csc", "ln", "log", "exp", "max", "min",
    "arcsin", "arccos", "arctan", "sinh", "cosh", "tanh", "lim",
}
# Commands that only change the font/style: keep their argument, drop the command.
STYLE = {"text", "mathrm", "textrm", "mathbf", "textbf", "boldsymbol", "mathit", "textit",
         "boxed", "mathbb", "operatorname", "mathcal", "mathscr"}
# Accents change the meaning (velocity vs position, vector vs scalar): they become Unicode combining
# marks on a single character (x with dot above); anything longer is not certain.
ACCENT = {"vec": "\u20d7", "hat": "\u0302", "bar": "\u0304", "overline": "\u0304",
          "dot": "\u0307", "ddot": "\u0308", "tilde": "\u0303"}
SPACE = {"quad", "qquad", "enspace", "thinspace", "left", "right", "big", "Big", "bigg", "Bigg",
         "displaystyle", "textstyle", "limits", "nolimits"}
SUPERSCRIPT = dict(zip("0123456789+-−()ni", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁻⁽⁾ⁿⁱ"))
SUBSCRIPT = dict(zip("0123456789+-−()", "₀₁₂₃₄₅₆₇₈₉₊₋₋₍₎"))

_ESCAPES = {"\\%": "\x01", "\\&": "\x02", "\\#": "\x03", "\\_": "\x04"}
_RESTORE = {"\x01": "\\%", "\x02": "\\&", "\x03": "\\#", "\x04": "\\_"}


def _group(s, i):
    """``s[i] == '{'`` -> (content, index after the matching ``}``) or (None, i)."""
    depth = 0
    j = i
    while j < len(s):
        if s[j] == "\\":
            j += 2
            continue
        if s[j] == "{":
            depth += 1
        elif s[j] == "}":
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
        j += 1
    return None, i


def _atomic(text):
    return bool(re.fullmatch(r"[\w.μπθαβγδλρσωΩ°]+", text))


def _skip_spaces(s, i):
    while i < len(s) and s[i] == " ":
        i += 1
    return i


def _argument(s, i):
    """Read one TeX argument (a ``{group}`` or a single token) -> (text, next_index) or (None, i)."""
    i = _skip_spaces(s, i)
    if i >= len(s):
        return None, i
    if s[i] == "{":
        return _group(s, i)
    m = re.match(r"\\[A-Za-z]+", s[i:])
    if m:
        return m.group(0), i + len(m.group(0))
    return s[i], i + 1


def _convert(s):
    out = []
    i, n = 0, len(s)
    while i < n:
        c = s[i]
        if c == "\\":
            m = re.match(r"\\([A-Za-z]+)", s[i:])
            if not m:
                nxt = s[i + 1] if i + 1 < n else ""
                if nxt in ",;:! ":
                    out.append(" ")
                    i += 2
                    continue
                return None                      # \\ (row break), \{ ... : not a key
            name = m.group(1)
            i += len(m.group(0))
            if name in STYLE or name in ACCENT:
                arg, i2 = _argument(s, i)
                if arg is None:
                    return None
                inner = _convert(arg)
                if inner is None:
                    return None
                if name in ACCENT:
                    inner = inner.strip()
                    if len(inner) != 1:
                        return None              # \vec{AB}, \dot{x}_1 as one unit: not certain
                    inner = unicodedata.normalize("NFC", inner + ACCENT[name])
                out.append(inner)
                i = i2
                continue
            if name in ("frac", "dfrac", "tfrac"):
                num, i = _argument(s, i)
                den, i = _argument(s, i)
                if num is None or den is None:
                    return None
                num, den = _convert(num), _convert(den)
                if num is None or den is None:
                    return None
                num, den = num.strip(), den.strip()
                before = "".join(out)[-1:]
                if before.isalnum():
                    return None                  # 2\frac{1}{2}: a mixed number or a product? not certain
                text = (num if _atomic(num) else f"({num})") + "/" + (den if _atomic(den) else f"({den})")
                after = s[i:i + 1]
                out.append(f"({text})" if after and (after.isalnum() or after in "\\(") else text)
                continue
            if name == "sqrt":
                root = ""
                if i < n and s[i] == "[":
                    j = s.find("]", i)
                    if j < 0:
                        return None
                    root, i = s[i + 1:j], j + 1
                arg, i = _argument(s, i)
                if arg is None:
                    return None
                body = _convert(arg)
                if body is None:
                    return None
                body = body.strip()
                sign = {"": "√", "2": "√", "3": "∛", "4": "∜"}.get(root)
                if sign is None:
                    return None
                out.append(sign + (body if _atomic(body) else f"({body})"))
                continue
            if name in GREEK:
                out.append(GREEK[name])
            elif name in SPACED:
                out.append(f" {SPACED[name]} ")
            elif name in SYMBOLS:
                out.append(SYMBOLS[name])
            elif name in FUNCTIONS:
                out.append(name + " ")
            elif name in SPACE:
                out.append(" ")
                if name in ("left", "right") and s[i:i + 1] == ".":
                    i += 1                       # \left. / \right.: invisible delimiter
            else:
                return None                      # unknown command: never guess
            continue
        if c in "^_":
            i += 1
            arg, i = _argument(s, i)
            if arg is None:
                return None
            inner = _convert(arg)
            if inner is None:
                return None
            inner = inner.strip()
            table = SUPERSCRIPT if c == "^" else SUBSCRIPT
            if c == "^" and inner in ("°", "′"):
                out.append(inner)                # 26.6^\circ, f^\prime: the mark itself is the exponent
            elif inner and all(ch in table for ch in inner):
                out.append("".join(table[ch] for ch in inner))
            elif c == "_" and inner and " " not in inner:
                out.append("\x04" + inner)                   # v_B -> v\_B
            else:
                return None                      # e.g. x^{1/2}: leave for a human/model to word
            continue
        if c == "{":
            group, i2 = _group(s, i)
            inner = _convert(group) if group is not None else None
            if inner is None:
                return None
            out.append(inner)
            i = i2
            continue
        if c == "}":
            return None
        if c == "~":
            out.append(" ")
        elif c == "<":
            out.append(" less than ")
        elif c == ">":
            out.append(" greater than ")
        elif c == "*":
            out.append("×")
        else:
            out.append(c)
        i += 1
    return "".join(out)


def tex_to_plain(tex):
    """Plain Unicode text for a short TeX key, or ``None`` when not certain."""
    if "\\$" in tex:
        return None                              # a literal dollar sign cannot sit inside \textbf{...}
    s = tex.replace("$$", " ").replace("$", " ")
    for raw, token in _ESCAPES.items():
        s = s.replace(raw, token)
    text = _convert(s)
    if text is None:
        return None
    for token, raw in _RESTORE.items():
        text = text.replace(token, raw)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([,.;:)])", r"\1", text)
    text = unicodedata.normalize("NFC", text)
    return text or None
