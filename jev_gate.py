"""Optional Jev (System One) advisory gate for hermes-toolbox.

Calls the local Magpie /v1/systemone endpoint with calibrated noul questions to
suggest MoA advice or delegation ONLY when probability meets the threshold.
Strictly fail-open: never blocks, retries, or raises into the user turn.
"""
from __future__ import annotations

import json
import re
from typing import Any, Callable, Mapping

DEFAULT_MODEL = 'typesafe/jev-latest'
DEFAULT_THRESHOLD = 0.85
DEFAULT_TIMEOUT = 2.0
MIN_CHARS = 24
MAX_CHARS = 2000

_SECRET_RE = re.compile(
    r'(?:sk-[A-Za-z0-9_-]{12,}|gh[opsu]_[A-Za-z0-9_]{12,}|github_pat_[A-Za-z0-9_]{12,}'
    r'|AIza[0-9A-Za-z_-]{16,}|Bearer\s+\S+|(?i:\b(?:api_?key|token|secret|password)\s*[:=]\s*\S+))'
)

_QUESTIONS = {
    'need_moa_advice': (
        'noul',
        'Does this request involve a hard architecture tradeoff, genuinely contradictory '
        'evidence, or a persistent debugging blocker where a second opinion from a stronger '
        'advisor model would materially help?',
    ),
    'need_delegation': (
        'noul',
        'Does this request naturally decompose into independent lookups, research, or '
        'disjoint edits suitable for delegating to cheaper subagents?',
    ),
    'need_review': (
        'noul',
        'Is this a high-risk or multi-file change that warrants an independent acceptance '
        'review on the main model before declaring it done?',
    ),
}


def sanitize_text(text: str) -> str:
    trimmed = ' '.join(str(text or '').split())[:MAX_CHARS]
    try:
        from agent.redact import redact_for_egress  # type: ignore

        trimmed = redact_for_egress(trimmed)
    except ImportError:
        pass
    except Exception:
        return ''
    return _SECRET_RE.sub('[REDACTED]', trimmed)


def _extract_probability(answer: Any) -> float | None:
    if isinstance(answer, (int, float)) and not isinstance(answer, bool):
        return float(answer)
    if not isinstance(answer, Mapping):
        return None
    for key in ('probability', 'prob', 'score', 'p', 'yes'):
        val = answer.get(key)
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            return float(val)
    if isinstance(answer.get('value'), Mapping):
        return _extract_probability(answer['value'])
    return None


def _default_transport(url: str, headers: dict[str, str], payload: dict[str, Any], timeout: float) -> dict[str, Any]:
    import httpx

    with httpx.Client(timeout=timeout, trust_env=False, follow_redirects=False) as http:
        resp = http.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        return resp.json()


def advise_turn(
    user_text: str,
    *,
    flags: Mapping[str, bool],
    base_url: str,
    api_key: str,
    model: str = DEFAULT_MODEL,
    timeout: float = DEFAULT_TIMEOUT,
    threshold: float = DEFAULT_THRESHOLD,
    transport: Callable[[str, dict[str, str], dict[str, Any], float], dict[str, Any]] | None = None,
) -> str:
    """Return a concise 1-line advisory note for high-confidence Jev hits, or ''."""
    if not base_url or not api_key:
        return ''
    want_moa = bool(flags.get('moa'))
    want_del = bool(flags.get('delegate'))
    if not want_moa and not want_del:
        return ''
    raw = str(user_text or '').strip()
    if len(raw) < MIN_CHARS:
        return ''
    state_text = sanitize_text(raw)
    if len(state_text) < MIN_CHARS:
        return ''

    questions: dict[str, dict[str, str]] = {}
    if want_moa:
        qtype, instr = _QUESTIONS['need_moa_advice']
        questions['need_moa_advice'] = {'type': qtype, 'instructions': instr}
    if want_del:
        for qname in ('need_delegation', 'need_review'):
            qtype, instr = _QUESTIONS[qname]
            questions[qname] = {'type': qtype, 'instructions': instr}

    url = base_url.rstrip('/') + '/systemone'
    headers = {'Authorization': 'Bearer ' + api_key, 'User-Agent': 'hermes-toolbox'}
    payload = {'model': model, 'state': {'message': state_text}, 'questions': questions}
    sender = transport or _default_transport
    try:
        body = sender(url, headers, payload, timeout)
    except Exception:
        return ''

    if not isinstance(body, Mapping):
        return ''
    answers = body.get('answers')
    if not isinstance(answers, Mapping):
        answers = body.get('results') if isinstance(body.get('results'), Mapping) else {}
    if not answers:
        return ''

    suggestions: list[str] = []
    if want_moa:
        prob = _extract_probability(answers.get('need_moa_advice'))
        if prob is not None and prob >= threshold:
            suggestions.append('role=advise')
    if want_del:
        p_del = _extract_probability(answers.get('need_delegation'))
        if p_del is not None and p_del >= threshold:
            suggestions.append('research/implement')
        p_rev = _extract_probability(answers.get('need_review'))
        if p_rev is not None and p_rev >= threshold:
            suggestions.append('review')

    if not suggestions:
        return ''
    return f'[Jev gate] Consider subscription_team ({", ".join(suggestions)}) if helpful.'
