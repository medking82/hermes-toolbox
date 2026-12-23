"""Optional Jev (System One) advisory gate for hermes-toolbox.

Ask Jev Preview through local Magpie or the user's TypeSafe account whether
to suggest single-model advice or delegation. Use only above the configured threshold.
Strictly fail-open: never blocks, retries, or raises into the user turn.
"""
from __future__ import annotations

import json
import math
import re
import threading
import time
from typing import Any, Callable, Mapping
from urllib.parse import urlparse

DEFAULT_BASE_URL = 'http://127.0.0.1:3425/v1'
DEFAULT_MODEL = 'typesafe/jev-preview'
# Direct route when the user entered a Jev (TypeSafe) key in the plugin's settings form.
TYPESAFE_BASE_URL = 'https://api.typesafe.ai/v1'
DIRECT_MODEL = 'jev-preview'
DIRECT_TIMEOUT = 1.5
DEFAULT_THRESHOLD = 0.85
DEFAULT_TIMEOUT = 0.8
MAX_RESPONSE_BYTES = 65536
MIN_CHARS = 24
MAX_CHARS = 2000
HEAD_CHARS = 800
BREAKER_THRESHOLD = 3
BREAKER_COOLDOWN = 60.0
_LOOPBACK_HOSTS = frozenset(('127.0.0.1', 'localhost', '::1'))

_BREAKER_LOCK = threading.Lock()
_fail_streak = 0
_open_until = 0.0

_SECRET_RE = re.compile(
    r'(?:sk-[A-Za-z0-9_-]{12,}|gh[opsu]_[A-Za-z0-9_]{12,}|github_pat_[A-Za-z0-9_]{12,}'
    r'|AIza[0-9A-Za-z_-]{16,}|Bearer\s+\S+|(?i:\b(?:api_?key|token|secret|password)\s*[:=]\s*\S+))'
)

_QUESTIONS = {
    'need_moa_advice': (
        'noul',
        'Does this request involve a hard architecture tradeoff, genuinely contradictory '
        'evidence, or a persistent debugging blocker where a second opinion from an '
        'advisor model would materially help?',
    ),
    'need_delegation': (
        'noul',
        'Does this request naturally decompose into independent lookups, research, or '
        'disjoint edits suitable for delegating to subagents?',
    ),
    'need_review': (
        'noul',
        'Is this a high-risk or multi-file change that warrants an independent acceptance '
        'review before declaring it done?',
    ),
}


def resolve_gateway(base_url: str = '', api_key: str = '') -> tuple[str, str]:
    """Loopback Magpie /v1 URL and gateway caller key.

    The caller passes the key Hermes resolved for the declared ``MAGPIE_API_KEY`` secret
    (``agent.secret_scope.get_secret``); without one the gateway's public default caller key
    'magpie' is used. This module never reads the environment, ``.env`` or config.yaml itself.
    """
    raw_base = (str(base_url or '').strip() or DEFAULT_BASE_URL).rstrip('/')
    try:
        parsed = urlparse(raw_base)
    except ValueError:
        return ('', '')
    if (
        parsed.scheme not in ('http', 'https')
        or (parsed.hostname or '').lower() not in _LOOPBACK_HOSTS
        or parsed.query
        or parsed.fragment
    ):
        return ('', '')
    return (raw_base, str(api_key or '').strip() or 'magpie')


def resolve_route(base_url: str = '', api_key: str = '', typesafe_key: str = '') -> tuple[str, str, str, str]:
    """(base, key, model, source). A Jev key Hermes resolved for ``TYPESAFE_API_KEY`` selects the fixed
    official endpoint; otherwise the loopback Magpie gateway. Empty base = no usable route."""
    direct = str(typesafe_key or '').strip()
    if direct:
        return (TYPESAFE_BASE_URL, direct, DIRECT_MODEL, 'typesafe')
    base, key = resolve_gateway(base_url=base_url, api_key=api_key)
    return (base, key, DEFAULT_MODEL, 'magpie') if base else ('', '', '', '')


def _reset_breaker() -> None:
    """Reset the circuit breaker state (for tests)."""
    global _fail_streak, _open_until
    with _BREAKER_LOCK:
        _fail_streak = 0
        _open_until = 0.0


def _breaker_open() -> bool:
    with _BREAKER_LOCK:
        return time.monotonic() < _open_until


def _record_success() -> None:
    global _fail_streak, _open_until
    with _BREAKER_LOCK:
        _fail_streak = 0
        _open_until = 0.0


def _record_failure() -> None:
    global _fail_streak, _open_until
    with _BREAKER_LOCK:
        _fail_streak += 1
        if _fail_streak >= BREAKER_THRESHOLD:
            _open_until = time.monotonic() + BREAKER_COOLDOWN


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key')
        result[key] = value
    return result


def sanitize_text(text: str) -> str:
    """Redact secrets BEFORE truncating. Fail-closed if the redactor is missing or errors."""
    normalized = ' '.join(str(text or '').split())
    try:
        from agent.redact import redact_sensitive_text
        redacted = redact_sensitive_text(normalized, force=True)
    except Exception:
        return ''
    redacted = _SECRET_RE.sub('[REDACTED]', redacted)
    if len(redacted) > MAX_CHARS:
        tail_chars = MAX_CHARS - HEAD_CHARS - 5
        return redacted[:HEAD_CHARS] + '\n...\n' + redacted[-tail_chars:]
    return redacted


def _valid_probability(value: Any) -> float | None:
    if type(value) not in (int, float):
        return None
    try:
        f = float(value)
    except OverflowError:
        return None
    if math.isfinite(f) and 0.0 <= f <= 1.0:
        return f
    return None


def _extract_probability(answer: Any) -> float | None:
    """Strictly parse System One noul answer shape: {'type': 'noul', 'noul': <0..1>}."""
    if not isinstance(answer, Mapping):
        return None
    if set(answer.keys()) != {'type', 'noul'} or answer.get('type') != 'noul':
        return None
    return _valid_probability(answer.get('noul'))


def _default_transport(url: str, headers: dict[str, str], payload: dict[str, Any], timeout: float) -> dict[str, Any]:
    import httpx

    deadline = time.monotonic() + timeout
    budget = httpx.Timeout(timeout, connect=min(timeout, 0.4))
    with httpx.Client(timeout=budget, trust_env=False, follow_redirects=False) as http:
        with http.stream('POST', url, headers=headers, json=payload) as resp:
            resp.raise_for_status()
            buf = bytearray()
            for chunk in resp.iter_bytes():
                if time.monotonic() > deadline:
                    raise TimeoutError('deadline exceeded')
                buf.extend(chunk)
                if len(buf) > MAX_RESPONSE_BYTES:
                    raise ValueError('Response too large')
    return json.loads(buf.decode('utf-8'), object_pairs_hook=_unique_object)


def advise_turn_result(
    user_text: str,
    *,
    flags: Mapping[str, bool],
    base_url: str = '',
    api_key: str = '',
    typesafe_key: str = '',
    model: str = '',
    timeout: float | None = None,
    threshold: float = DEFAULT_THRESHOLD,
    transport: Callable[[str, dict[str, str], dict[str, Any], float], dict[str, Any]] | None = None,
) -> str | None:
    """Return advisory note str ('' if no trigger) on valid response, or None on error/skip."""
    if _breaker_open():
        return None
    base, key, route_model, source = resolve_route(base_url=base_url, api_key=api_key, typesafe_key=typesafe_key)
    if not base or not key:
        return None
    model = model or route_model
    if timeout is None:
        timeout = DIRECT_TIMEOUT if source == 'typesafe' else DEFAULT_TIMEOUT
    want_moa = bool(flags.get('moa'))
    workers = [role for role in ('research', 'implement', 'analyze') if flags.get('delegate') and flags.get(role, True)]
    review = flags.get('delegate') and flags.get('review', True)
    if not (want_moa or workers or review):
        return ''
    raw = str(user_text or '').strip()
    if len(raw) < MIN_CHARS:
        return ''
    state_text = sanitize_text(raw)
    if len(state_text) < MIN_CHARS:
        return None

    questions: dict[str, dict[str, str]] = {}
    if want_moa:
        qtype, instr = _QUESTIONS['need_moa_advice']
        questions['need_moa_advice'] = {'type': qtype, 'instructions': instr}
    for qname, enabled in (('need_delegation', workers), ('need_review', review)):
        if enabled:
            qtype, instr = _QUESTIONS[qname]
            questions[qname] = {'type': qtype, 'instructions': instr}

    url = base.rstrip('/') + '/systemone'
    headers = {'Authorization': 'Bearer ' + key, 'User-Agent': 'hermes-toolbox'}
    payload = {'model': model, 'state': {'message': state_text}, 'questions': questions}
    sender = transport or _default_transport
    try:
        body = sender(url, headers, payload, timeout)
    except Exception:
        _record_failure()
        return None
    _record_success()

    if not isinstance(body, Mapping):
        return None
    answers = body.get('answers')
    if not isinstance(answers, Mapping) or set(answers.keys()) != set(questions.keys()):
        return None

    probs: dict[str, float] = {}
    for qname in questions:
        prob = _extract_probability(answers.get(qname))
        if prob is None:
            return None
        probs[qname] = prob

    suggestions: list[str] = []
    if want_moa and probs['need_moa_advice'] >= threshold:
        suggestions.append('the subscription_team advisor')
    if workers and probs['need_delegation'] >= threshold:
        suggestions.append('delegate_task with team_role ' + ' or '.join(workers))
    if review and probs['need_review'] >= threshold:
        suggestions.append('team_role review')

    if not suggestions:
        return ''
    return f'[Jev gate] Consider {"; ".join(suggestions)} if helpful.'


def advise_turn(
    user_text: str,
    *,
    flags: Mapping[str, bool],
    base_url: str = '',
    api_key: str = '',
    typesafe_key: str = '',
    model: str = '',
    timeout: float | None = None,
    threshold: float = DEFAULT_THRESHOLD,
    transport: Callable[[str, dict[str, str], dict[str, Any], float], dict[str, Any]] | None = None,
) -> str:
    """Return a concise 1-line advisory note for high-confidence Jev hits, or ''."""
    result = advise_turn_result(
        user_text,
        flags=flags,
        base_url=base_url,
        api_key=api_key,
        typesafe_key=typesafe_key,
        model=model,
        timeout=timeout,
        threshold=threshold,
        transport=transport,
    )
    return result or ''
