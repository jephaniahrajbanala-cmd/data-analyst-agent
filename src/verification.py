"""Conservative checks for numeric literals in model-written answers."""
import math
import re

NUMBER = re.compile(r"(?<![\w.])[-+]?\d(?:[\d,]*\d)?(?:\.\d+)?%?(?!\w|\.\d)")


def numbers_in_text(text):
    for match in NUMBER.finditer(str(text)):
        token = match.group()
        percent = token.endswith("%")
        cleaned = token.rstrip("%").replace(",", "")
        try:
            value = float(cleaned)
        except ValueError:
            continue
        decimals = len(cleaned.split(".", 1)[1]) if "." in cleaned else 0
        if math.isfinite(value):
            yield token, value / 100 if percent else value, decimals, percent


def verify_numeric_claims(answer, evidence):
    """Check literal presence only. This cannot establish semantic correctness."""
    if not evidence:
        return {"status": "no_evidence", "unmatched": []}
    values = []
    for result in evidence:
        for row in result.get("rows", []):
            for cell in row:
                if cell is not None and not isinstance(cell, bool):
                    values.extend(value for _, value, _, _ in numbers_in_text(cell))
    claims = list(numbers_in_text(answer))
    unmatched = []
    for token, value, decimals, percent in claims:
        tolerance = 0.5 * 10 ** (-decimals) / (100 if percent else 1)
        if not any(math.isclose(value, candidate, rel_tol=1e-9, abs_tol=tolerance + 1e-10)
                   for candidate in values):
            unmatched.append(token)
    return {"status": "review" if unmatched else ("matched" if claims else "no_numbers"),
            "unmatched": list(dict.fromkeys(unmatched))}
