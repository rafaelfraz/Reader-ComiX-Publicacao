"""Portable font selection, independent of Qt's database implementation."""


def resolve_font(name, families, *, fallback=False):
    if not isinstance(name, str):
        return None
    installed = {family.casefold(): family for family in families}
    key = name.casefold()
    alternatives = {
        'arial': ('Liberation Sans', 'Segoe UI', 'DejaVu Sans', 'Noto Sans'),
        'times new roman': ('Liberation Serif', 'DejaVu Serif', 'Noto Serif'),
    }
    if key in installed:
        return installed[key]
    for candidate in alternatives.get(key, ()):
        match = installed.get(candidate.casefold())
        if match:
            return match
    if fallback and key in alternatives:
        # Qt resolves generic names when no matching family is available.
        # Preserve the original saved preference, not the resolved family.
        return 'serif' if key == 'times new roman' else 'sans-serif'
    return None
