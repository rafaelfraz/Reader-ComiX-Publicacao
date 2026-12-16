"""Optional, offline-first translation services. No mandatory AI packages."""

from .engine import OllamaTranslator, TranslationError, normalize_language, safe_translation_text
from .store import TranslationStore

__all__ = ['OllamaTranslator', 'TranslationError', 'normalize_language',
           'safe_translation_text', 'TranslationStore']
