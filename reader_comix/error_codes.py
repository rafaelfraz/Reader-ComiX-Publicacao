"""Stable, curated error catalog for RC-014.

Critical boundaries use runtime_log.failure() for matching user messages and log codes.
No exception message, path, account, URL or query is ever included here.
"""
from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class ErrorSpec:
    code: str
    title: str
    message: str
    allowed_technical_detail: str
    retry: bool
    cancel: bool
    context: str


CATALOG = {
    'CMX-OPEN-001': ErrorSpec(
        'CMX-OPEN-001',
        'Não foi possível abrir',
        'Não foi possível abrir este arquivo. Confira se ele existe e se o formato é suportado.',
        'código, tipo da exceção e token de contexto operacional; nunca str(exceção), caminhos, contas ou URLs',
        True, True, 'open'),
    'CMX-STORAGE-001': ErrorSpec(
        'CMX-STORAGE-001',
        'Falha ao salvar',
        'A alteração não foi salva.\nVerifique o espaço em disco e as permissões da biblioteca.',
        'código, tipo da exceção e token de contexto operacional; nunca str(exceção), caminhos, contas ou URLs',
        True, True, 'storage'),
    'CMX-RENDER-001': ErrorSpec(
        'CMX-RENDER-001',
        'Não foi possível exibir',
        'Não foi possível exibir esta página. Tente novamente ou reduza o zoom.',
        'código, tipo da exceção, índice da página e token de contexto; nunca str(exceção), caminhos ou contas',
        True, True, 'render'),
    'CMX-NETWORK-001': ErrorSpec(
        'CMX-NETWORK-001',
        'Serviço indisponível',
        'Não foi possível concluir a operação. Verifique a conexão, as permissões e tente novamente.',
        'código, tipo da exceção e token de contexto operacional; nunca str(exceção), tokens OAuth, contas ou URLs',
        True, True, 'network'),
    'CMX-OCR-001': ErrorSpec(
        'CMX-OCR-001',
        'OCR indisponível',
        'Não foi possível concluir o reconhecimento. Confira as opções do OCR e tente novamente.',
        'código, tipo da exceção, índice da página e token de contexto; nunca str(exceção), caminhos ou contas',
        True, True, 'ocr'),
    'CMX-STARTUP-001': ErrorSpec(
        'CMX-STARTUP-001',
        'CMX — Não foi possível iniciar',
        'Não foi possível abrir a biblioteca local. Verifique as permissões e tente novamente.',
        'código, tipo da exceção e token de contexto operacional; nunca str(exceção), caminhos ou contas',
        False, True, 'startup'),
    # Existing code and user text from the 2.1.x appearance flow: preserved.
    'CMX-APPEARANCE-001': ErrorSpec(
        'CMX-APPEARANCE-001',
        'Aparência',
        'Não foi possível alterar a aparência (CMX-APPEARANCE-001).',
        'código e tipo da exceção; nunca str(exceção), caminhos ou contas',
        True, True, 'appearance'),
}

ALLOWED_CONTEXTS = frozenset(spec.context for spec in CATALOG.values()) | {'unspecified'}


def is_known(code):
    return str(code) in CATALOG


def catalog():
    """Serializable snapshot used by tests, docs and the inventory probe."""
    return {code: asdict(spec) for code, spec in sorted(CATALOG.items())}


def describe(code, error=None, context=None):
    """Return the curated user text and the only detail allowed in logs.

    Unknown codes raise KeyError so a caller cannot silently degrade to a
    wrong message. Unknown contexts are reduced to ``unspecified``.
    """
    spec = CATALOG[str(code)]
    token = str(context or '').strip().casefold()
    if token not in ALLOWED_CONTEXTS:
        token = 'unspecified'
    error_type = type(error).__name__ if error is not None else 'Exception'
    detail = f'{spec.code} {error_type} context={token}'
    return {
        'code': spec.code,
        'title': spec.title,
        'message': spec.message,
        'log_detail': detail,
        'allowed_technical_detail': spec.allowed_technical_detail,
        'retry': spec.retry,
        'cancel': spec.cancel,
        'context': token,
    }


def user_message(code, error=None):
    return describe(code, error)['message']


def log_detail(code, error=None, context=None):
    return describe(code, error, context)['log_detail']

def message_with_code(code):
    spec = CATALOG[code]
    return spec.message if code in spec.message else f'{spec.message} ({code})'
