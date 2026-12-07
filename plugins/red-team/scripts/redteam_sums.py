"""Works out again a sum a review point rests on, from the document's own figures.

A sum is written as the point says it: the document's figures on the left, the result on the right, such as
"240 + 135 + 85 = 460" or "(£7.2m - £3.2m) * 15% = £0.6m". Figures may carry a currency sign, commas, and k, m,
bn, % or the words thousand, million or billion; the signs are + - * / (x, × and ÷ too) and brackets. Nothing is
passed to Python's eval: the sum is read by a small parser here.

A sum passes when every figure on the left stands in the document as written (a small whole number, up to 100, may
be a count of its own, such as 12 months), the left side comes to the right side at the precision the right
side is given to, and the result appears in the point's own words, so the list says exactly what was checked.

Standard library only (Python 3.9 or later).
"""
import re
from dataclasses import dataclass

UNITS = {"": 1.0, "k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6, "bn": 1e9, "billion": 1e9, "%": 0.01}
NUMBER = r"(?:\d[\d,]*(?:\.\d+)?|\.\d+)"
UNIT = r"(?:\s?(?:thousand|million|billion)\b|bn\b|k\b|m\b|%)?"
FIGURE = re.compile(rf"([£$€]?)({NUMBER})({UNIT})", re.I)
TOKEN = re.compile(rf"\s*(?:(?P<figure>[£$€]?{NUMBER}{UNIT})|(?P<sign>[-+*/x×÷()]))", re.I)
COUNT_UP_TO = 100
TIMES = ("*", "x", "X", "×")
DIVIDE = ("/", "÷")


class SumError(ValueError):
    pass


@dataclass
class Figure:
    value: float
    places: int
    scale: float
    digits: str


def figure(text):
    found = FIGURE.fullmatch(text.strip())
    if not found:
        raise SumError(f"{text!r} isn't a figure")
    digits, unit = found.group(2), found.group(3).strip().lower()
    places = len(digits.split(".", 1)[1]) if "." in digits else 0
    scale = UNITS[unit]
    return Figure(float(digits.replace(",", "")) * scale, places, scale, digits)


def _tokens(text):
    out, at, text = [], 0, text.strip()
    while at < len(text):
        found = TOKEN.match(text, at)
        if not found or found.end() == at:
            raise SumError(f"can't read {text[at:]!r}")
        out.append(("figure", found.group("figure").strip()) if found.group("figure")
                   else ("sign", found.group("sign")))
        at = found.end()
        while at < len(text) and text[at].isspace():
            at += 1
    return out


def evaluate(text):
    """(what the left side of a sum comes to, the figures in it as written)."""
    tokens, figures, at = _tokens(text), [], [0]

    def peek():
        return tokens[at[0]] if at[0] < len(tokens) else (None, None)

    def take():
        if at[0] >= len(tokens):
            raise SumError("the sum ends too soon")
        at[0] += 1
        return tokens[at[0] - 1]

    def atom():
        kind, value = take()
        if kind == "figure":
            figures.append(value)
            return figure(value).value
        if value == "(":
            inner = expression()
            if take() != ("sign", ")"):
                raise SumError("a bracket isn't closed")
            return inner
        if value == "-":
            return -atom()
        raise SumError("an operator with no figure to act on")

    def term():
        value = atom()
        while peek()[1] in TIMES + DIVIDE:
            sign = take()[1]
            right = atom()
            if sign in DIVIDE:
                if right == 0:
                    raise SumError("a division by nought")
                value /= right
            else:
                value *= right
        return value

    def expression():
        value = term()
        while peek()[1] in ("+", "-"):
            sign = take()[1]
            value = value + term() if sign == "+" else value - term()
        return value

    if not tokens:
        raise SumError("an empty sum")
    result = expression()
    if at[0] != len(tokens):
        raise SumError("something is left over after the sum")
    return result, figures


def in_text(digits, text):
    """Whether a figure's digits stand in a text as a number of their own ("38" is not in "380")."""
    return re.search(r"(?<![\d.,])" + re.escape(digits) + r"(?![\d]|[.,]\d)", text) is not None


def as_written(value, like):
    """A value written as another figure is written: "380", "£0.70m", "56%"."""
    shape = figure(like)
    found = FIGURE.fullmatch(like.strip())
    number = f"{value / shape.scale:{',' if ',' in shape.digits else ''}.{shape.places}f}"
    return f"{found.group(1)}{number}{found.group(3)}"


def check(written, document, words):
    """The problems with one sum, [] when it passes. document and words are plain text."""
    if written.count("=") != 1:
        return [f"{written!r}: write the sum with exactly one =, figures on the left and the result on the right"]
    left, right = (side.strip() for side in written.split("="))
    try:
        value, figures = evaluate(left)
        stated = figure(right)
    except SumError as error:
        return [f"{written!r}: {error}"]
    out = []
    for each in figures:
        shape = figure(each)
        count = shape.scale == 1.0 and shape.digits.isdigit() and int(shape.digits) <= COUNT_UP_TO
        if not count and not in_text(shape.digits, document):
            out.append(f"{written!r}: {each} isn't in the document: every figure on the left must be one the document gives")
    tolerance = 0.5 * 10 ** -stated.places * stated.scale + 1e-9 * max(1.0, abs(stated.value))
    if abs(value - stated.value) > tolerance:
        out.append(f"{written!r} doesn't add up: the left side makes {as_written(value, right)}")
    if not in_text(stated.digits, words):
        out.append(f"{written!r}: its result, {right}, isn't in its words (what, why or suggested words): "
                   "say it as the sum does")
    return out
