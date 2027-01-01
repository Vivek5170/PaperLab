import re
import sys
import unicodedata
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from key_text import tex_to_plain


@pytest.mark.parametrize("tex, plain", [
    (r"$t = 42 \text{ min}$", "t = 42 min"),
    (r"$\dfrac{\mu_0 I}{2r}$", "(μ₀ I)/2r"),
    (r"$\sqrt{\dfrac{4\pi^2 m a^3}{kQq}}$", "√((4π² m a³)/kQq)"),
    (r"$1.73 \times 10^{-4}$ C", "1.73 × 10⁻⁴ C"),
    (r"$Q_{AB} = -2100R$", r"Q\_AB = -2100R"),
    (r"$m/M = 15.4\%$", r"m/M = 15.4\%"),
    (r"$a = 2 \; \text{m/s}^2$", "a = 2 m/s²"),
    (r"$\vec{r}_1 - \vec{r}_2$", "r\u20d7\u2081 - r\u20d7\u2082"),     # the vector arrow is kept, not dropped
    (r"$\theta = 26.6^\circ \searrow$", "θ = 26.6° ↘"),
    (r"$\sin\theta < 1$", "sin θ less than 1"),
    (r"$151 \text{ eV and } 0.5 \text{ \AA}$", "151 eV and 0.5 Å"),
    (r"$\sqrt[3]{12}R_0$", "∛12R₀"),
])
def test_known_conversions(tex, plain):
    assert tex_to_plain(tex) == plain


@pytest.mark.parametrize("tex", [
    r"$\binom{n}{2}$",                  # unknown command: never guess
    r"$x^{1/2}$",                       # exponent with no plain form
    r"$a \\ b$",                        # row break is not a key
    r"$\frac{a}{b$",                    # unbalanced group
    r"$\frac{a}$",                      # missing argument
    r"$\sqrt[5]{x}$",                   # root index we cannot write
    "",
])
def test_uncertain_input_returns_none(tex):
    assert tex_to_plain(tex) is None


def test_output_never_contains_tex_syntax():
    for tex in [r"$\dfrac{a_1}{b^2}+\frac{\pi}{2}$", r"$v_{\text{esc}}=\sqrt{2gR}$", r"$\Delta T = 5\,\mathrm{K}$"]:
        plain = tex_to_plain(tex)
        assert plain and not re.search(r"[${}^]", plain)
        assert not re.search(r"\\[A-Za-z]", plain)


@pytest.mark.parametrize("tex, plain", [
    (r"$\dot{x}$", "x\u0307"),                       # velocity is not position
    (r"$\ddot{x} = 0$", "x\u0308 = 0"),
    (r"$\tilde{x}$", "x\u0303"),
    (r"$\hat{i} + \hat{j}$", "\u00ee + \u0135"),
    (r"$\frac{1}{2}mv^2$", "(1/2)mv\u00b2"),        # "1/2mv" would read 1/(2mv)
    (r"$\frac{a}{b} + c$", "a/b + c"),
    (r"$\left. x \right|$", "x |"),
    (r"$\lambda_{max}$", "\u03bb\\_max"),
])
def test_accents_fractions_and_delimiters_are_kept_unambiguous(tex, plain):
    assert tex_to_plain(tex) == unicodedata.normalize("NFC", plain)


@pytest.mark.parametrize("tex", [
    r"$\vec{AB}$",                  # accent over several characters: not certain
    r"$2\frac{1}{2}$",              # mixed number or product?
    "$a}$", "${x$",                  # unbalanced braces
    r"$\$5$",                       # a literal dollar cannot sit inside \textbf{...}
    r"$a_{b c}$",                    # a subscript with a space would lose the space
    r"$\lim_{x\to 0} f$",
])
def test_more_uncertain_input_returns_none(tex):
    assert tex_to_plain(tex) is None
