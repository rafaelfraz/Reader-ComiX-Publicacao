"""Unicode script profiling for reflowable EPUB/PDF text.

Pure-Python so detection and cursor offsets can be tested without Qt.  A Han
character alone does not distinguish Chinese from Japanese; Japanese context
is inferred only when kana appears in the same chapter.
"""
import re
from bisect import bisect_right
import unicodedata
from collections import Counter

# Unicode blocks plus common supplementary extensions.  Emoji, combining
# marks, punctuation and symbols remain neutral: they inherit Qt shaping.
_RANGES = (
    ('Greek', ((0x0370,0x03ff), (0x1f00,0x1fff))),
    ('Cyrillic', ((0x0400,0x052f), (0x1c80,0x1c8f), (0x2de0,0x2dff), (0xa640,0xa69f))),
    ('Arabic', ((0x0600,0x06ff), (0x0750,0x077f), (0x08a0,0x08ff),
                (0xfb50,0xfdff), (0xfe70,0xfeff), (0x10e60,0x10e7f), (0x1ee00,0x1eeff))),
    ('Hebrew', ((0x0590,0x05ff), (0xfb1d,0xfb4f))),
    ('Hiragana', ((0x3040,0x309f),)),
    ('Katakana', ((0x30a0,0x30ff), (0x31f0,0x31ff), (0xff65,0xff9f))),
    ('Hangul', ((0x1100,0x11ff), (0x3130,0x318f), (0xa960,0xa97f),
                (0xac00,0xd7af), (0xd7b0,0xd7ff))),
    ('Han', ((0x3400,0x4dbf), (0x4e00,0x9fff), (0xf900,0xfaff),
             (0x20000,0x2fa1f), (0x30000,0x323af))),
)


# Binary lookup saves work when a book contains long stretches of Latin text.
_INTERVALS = sorted((start, end, script) for script, ranges in _RANGES
                    for start, end in ranges)
_STARTS = tuple(item[0] for item in _INTERVALS)


def char_script(char):
    code = ord(char)
    if code < 0x0370:
        return None
    i = bisect_right(_STARTS, code) - 1
    if i >= 0 and code <= _INTERVALS[i][1] and unicodedata.category(char).startswith(('L', 'N')):
        return _INTERVALS[i][2]
    return None


def script_profile(text):
    counts = Counter(script for char in text if (script := char_script(char)))
    return dict(counts)


def contextual_script(script, profile=None):
    if script == 'Han' and profile and (profile.get('Hiragana',0) or profile.get('Katakana',0)):
        return 'Japanese'
    if script in ('Hiragana','Katakana'):
        return 'Japanese'
    return script


def script_spans(text, profile=None):
    """Return (UTF-16 start, UTF-16 length, script) runs, excluding neutral runs.

    Qt QTextCursor counts UTF-16 code units rather than Python codepoints.
    """
    start = 0
    offset = 0
    current = None
    spans = []
    for char in text:
        script = contextual_script(char_script(char), profile)
        if script is None and current and unicodedata.combining(char):
            script = current
        units = 2 if ord(char) > 0xffff else 1
        if script != current:
            if current:
                spans.append((start, offset-start, current))
            current = script
            start = offset
        offset += units
    if current:
        spans.append((start, offset-start, current))
    return spans


def first_strong_direction(text):
    for char in text:
        direction = unicodedata.bidirectional(char)
        if direction in ('R','AL'):
            return 'rtl'
        if direction == 'L':
            return 'ltr'
    return None


def safe_text_direction(value):
    return value.lower() if isinstance(value,str) and value.lower() in ('ltr','rtl','auto') else None


def safe_language_tag(value):
    # Conservative BCP-47 subset.  Do not copy untrusted XHTML attribute values.
    if isinstance(value, str) and re.fullmatch(r'[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8}){0,7}', value):
        return value
    return None


def adapted_ink(source_color, background, foreground, link_color, *, is_link=False):
    """Dark adapted pages swap *only* exact black/white original ink.

    Keep illustrations, coloured text and coloured hyperlinks unmodified.
    None denotes an unstyled fragment and receives the Reader's theme ink.
    """
    if source_color is None:
        return link_color if is_link else foreground
    original = source_color.lower()
    if background.lower() == '#000000':
        if original in ('#000000', '#000'):
            return '#ffffff'
        if original in ('#ffffff', '#fff'):
            # Authored white lettering remains white on dark paper. A full
            # chromatic inversion would make it black and unreadable.
            return '#ffffff'
    return source_color
