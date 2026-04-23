# Character-to-entity mapping for HTML escaping.
# Order is significant: ampersand must be replaced first to prevent
# double-escaping of entities introduced by subsequent replacements.
_ESCAPE_TABLE: dict[str, str] = {
    "&": "&amp;",
    ">": "&gt;",
    "<": "&lt;",
    "'": "&#x27;",
    '"': "&#34;",
}


def _escape_inner(s: str, /) -> str:
    """Replace HTML-unsafe characters with their entity equivalents.

    Uses :data:`_ESCAPE_TABLE` to determine which characters are replaced
    and what entities they map to.
    """
    for char, entity in _ESCAPE_TABLE.items():
        s = s.replace(char, entity)
    return s


def _get_escape_table() -> dict[str, str]:
    """Return a copy of the escape character-to-entity mapping.

    The mapping shows which characters are replaced and their HTML entity
    equivalents.  The order of entries reflects the replacement order,
    which is significant for correct escaping.
    """
    return dict(_ESCAPE_TABLE)
