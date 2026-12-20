"""Legacy reading appearance and typography configuration."""

from functools import lru_cache

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication




READING_FONTS = ('Arial', 'Times New Roman')


READING_SIZES = (10, 11, 12, 14, 18, 22, 25, 28, 33, 35, 40, 55, 72)


READING_THEMES = {'auto': 'Automático — sistema', 'white': 'Branco · letras pretas',
                  'black': 'Preto · letras brancas', 'sepia': 'Sépia · letras marrons'}


READING_MARGINS = {'thin': ('Fina', 18.0), 'medium': ('Média', 40.0), 'wide': ('Larga', 60.0)}


READING_ALIGNMENTS = {'original': ('Original do livro', None),
    'left': ('À esquerda', Qt.AlignmentFlag.AlignLeft),
    'center': ('Centralizado', Qt.AlignmentFlag.AlignHCenter),
    'right': ('À direita', Qt.AlignmentFlag.AlignRight),
    'justify': ('Justificado', Qt.AlignmentFlag.AlignJustify)}


def validate_configuration(value):
    """Accept only the versioned, portable reading preferences owned by CMX."""
    if not isinstance(value, dict) or value.get('version') != 1:
        raise ValueError('Configuração de leitura inválida.')
    value = dict(value)
    typography = value.get('typography')
    if isinstance(typography, (list, tuple)) and len(typography) == 2 and typography[0] == 'OpenDyslexic':
        # Historical setting is no longer supported: revert to the document font.
        typography = None
        value['typography'] = None
    if typography is not None:
        if not isinstance(typography, (list, tuple)) or len(typography) != 2 or typography[0] not in READING_FONTS or typography[1] not in READING_SIZES:
            raise ValueError('Fonte ou tamanho inválido na configuração.')
        value['typography'] = tuple(typography)
    for key, choices in [('theme', READING_THEMES), ('margin', READING_MARGINS), ('alignment', READING_ALIGNMENTS)]:
        if value.get(key) not in choices:
            raise ValueError('A configuração contém uma opção de aparência inválida.')
    for key in ('fit', 'width_fit', 'double_page', 'continuous', 'rtl', 'cover_alone'):
        if type(value.get(key)) is not bool:
            raise ValueError('Modo de leitura inválido na configuração.')
    if type(value.get('scale')) not in (int, float) or not 0.1 <= value['scale'] <= 4.0:
        raise ValueError('Zoom inválido na configuração.')
    if value.get('filter_mode') not in ('original', 'bw', 'vivid', 'sharp') or type(value.get('filter_strength')) is not int or not 0 <= value['filter_strength'] <= 100:
        raise ValueError('Filtro inválido na configuração.')
    if value['continuous']:
        value['double_page'] = False
    if value['width_fit']:
        value['fit'] = False
    return value


def system_is_dark():
    scheme = QApplication.styleHints().colorScheme()
    if scheme == Qt.ColorScheme.Dark:
        return True
    if scheme == Qt.ColorScheme.Light:
        return False
    return QApplication.palette().color(QPalette.ColorRole.Window).lightnessF() < 0.5


def reading_colors(theme):
    if theme == 'auto':
        theme = 'black' if system_is_dark() else 'white'
    return {'white': ('#ffffff', '#000000', '#85002a'),
            'black': ('#000000', '#ffffff', '#99ccff'),
            'sepia': ('#f3e4c7', '#493021', '#703b23')}[theme]


def reading_font_family(name):
    """Resolve installed fonts without embedding or registering font files."""
    if not isinstance(name, str):
        return None
    installed = {f.casefold(): f for f in QFontDatabase.families()}
    alternatives = {'arial': 'liberation sans', 'times new roman': 'liberation serif'}
    key = name.casefold()
    return installed.get(key) or installed.get(alternatives.get(key, ''))


_WRITING_SYSTEMS = {
    'Greek': 'Greek', 'Cyrillic': 'Cyrillic', 'Arabic': 'Arabic',
    'Hebrew': 'Hebrew', 'Han': 'SimplifiedChinese',
    'Japanese': 'Japanese', 'Hangul': 'Korean',
}


@lru_cache(maxsize=48)
def script_fallback_family(script, selected_family):
    """Only override a selected Latin font when it lacks the script.

    Qt remains responsible for shaping, glyph substitution and bidi layout.
    If no writing-system family is installed, leave font choice to Qt.
    """
    key = _WRITING_SYSTEMS.get(script)
    if not key:
        return None
    try:
        writing = getattr(QFontDatabase.WritingSystem, key)
        if writing in QFontDatabase.writingSystems(selected_family):
            return None
        choices = QFontDatabase.families(writing)
    except (AttributeError, TypeError, RuntimeError):
        return None
    if not choices:
        return None
    # Common Windows/Qt families are preferred where installed, not required.
    preferred = {
        'Greek': ('Segoe UI', 'Arial'),
        'Cyrillic': ('Segoe UI', 'Arial'),
        'Arabic': ('Segoe UI', 'Traditional Arabic', 'Noto Naskh Arabic'),
        'Hebrew': ('Segoe UI', 'Arial'),
        'Japanese': ('Yu Gothic', 'Meiryo', 'Noto Sans CJK JP'),
        'Han': ('Microsoft YaHei', 'SimSun', 'Noto Sans CJK SC'),
        'Hangul': ('Malgun Gothic', 'Batang', 'Noto Sans CJK KR'),
    }
    casefolded = {family.casefold(): family for family in choices}
    return next((casefolded[f.casefold()] for f in preferred.get(script, ())
                 if f.casefold() in casefolded), choices[0])


def merge_text_rectangles(rectangles):
    """Qt pode devolver um retângulo por letra; une letras da mesma linha."""
    lines = []
    for rect in rectangles:
        rect = QRectF(rect).normalized()
        if lines:
            previous = lines[-1]
            overlap = min(previous.bottom(), rect.bottom()) - max(previous.top(), rect.top())
            gap = max(rect.left()-previous.right(), previous.left()-rect.right())
            if overlap > min(previous.height(), rect.height()) * 0.35 and gap < max(previous.height(), rect.height()):
                lines[-1] = previous.united(rect)
                continue
        lines.append(rect)
    return lines
