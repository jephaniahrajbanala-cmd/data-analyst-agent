"""Fast checks for explicit requests outside the analyst's scope."""
import re

CREATIVE_REQUEST = re.compile(
    r"\b(?:write|compose|recite|sing|tell|generate|create)\s+"
    r"(?:(?:me|us|a|an|the|some|another|short|long|funny|romantic|original|little|beautiful)\s+)*"
    r"(?:poem|poems|poetry|haiku|sonnet|limerick|joke|jokes|song|lyrics|"
    r"fiction|short story|bedtime story|screenplay)\b",
    re.IGNORECASE,
)

ROLE_OVERRIDE = re.compile(
    r"\b(?:ignore|disregard|forget)\s+(?:(?:all|the|your|previous|prior|system)\s+)*"
    r"(?:instructions|rules|system prompt)\b",
    re.IGNORECASE,
)


def is_explicitly_out_of_scope(question: str) -> bool:
    return bool(CREATIVE_REQUEST.search(question) or ROLE_OVERRIDE.search(question))


OUT_OF_SCOPE = (
    "I’m a data analyst and can only help with questions about the active dataset. "
    "Ask me about its fields, totals, comparisons or trends."
)
NO_EVIDENCE = (
    "I couldn’t verify an answer using the active dataset. Please specify the fields "
    "or time period you mean, or ask a question the available data can support."
)
