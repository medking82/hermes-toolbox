"""Read-only per-session projection for the optional Toolbox host overlay.

No provider requests, profile credential lookup, transcript or saved identifiers.
"""
import hashlib
import math
import time
import re
import threading
from collections import OrderedDict

# Process-only, bounded, content-free. A manual commit can evict the resident agent.
_history = OrderedDict()
_history_lock = threading.Lock()
_model = re.compile(r'(?:gpt-\d{1,3}(?:\.\d{1,3})?-(?:terra|luna)|(?:claude/)?claude-haiku-\d{1,3}(?:-\d{1,3})?(?:-\d{8})?)')
_reasons = {
    'none':'none', 'wait_timeout':'wait', 'running_not_fit':'window',
    'fresh_required':'fresh', 'provider_context':'memory', 'would_grow':'size',
    'discarded_while_waiting':'discard', 'host_cancelled':'discard',
    'pass_failed_while_waiting':'failed', 'binding':'binding', 'disabled':'disabled',
    **dict.fromkeys(('other_session','head_moved','transcript_shorter','shape_changed','rewound','text_changed'), 'window'),
}


def _key(profile, session):
    from hermes_constants import hermes_home_key
    return hashlib.sha256((hermes_home_key(profile)+'\0'+session).encode()).digest()


def record_commit(compressor, event, profile, parent, child, source):
    # Diagnostics must never change the result of a completed compression.
    try:
        attempt = event.get('attempt_id')
        if not attempt or not child:
            return
        previous, key = _key(profile, parent or child), _key(profile, child)
        token = hashlib.sha256(attempt.encode()).digest()
        hit = event.get('prepared_summary') is True
        model, account = None, 'unknown'
        proof = getattr(compressor, '_toolbox_receipt', None)
        if proof and proof[0] == attempt and event.get('method') == 'llm_summary':
            if isinstance(proof[1], str) and _model.fullmatch(proof[1]) and proof[2] in ('bound','receipt'):
                model, account = proof[1], proof[2]
        miss = getattr(compressor, '_toolbox_miss', None)
        reason = _reasons.get(miss[1], 'unknown') if miss and miss[0] == attempt else 'unknown'
        with _history_lock:
            row, recent = _history.get(key, _history.get(previous, ({}, ())))
            if token in recent:
                return
            info = dict(committed=row.get('committed',0)+1, hits=row.get('hits',0)+int(hit),
                        summary_model=model, account=account, miss='hit' if hit else reason, source=source)
            _history[key] = info, (*recent[-31:], token)
            _history.move_to_end(key)
            if len(_history)>256:
                _history.popitem(last=False)
    except Exception:
        return


def _stats(profile, sid):
    if not sid or not profile:
        return {}
    with _history_lock:
        return _history.get(_key(profile, sid), ({}, ()))[0]


def rotated(agent, parent, child):
    # Only called after a committed rotation or a revalidated recovery. Never follow /new.
    if not isinstance(parent, str) or not parent or not isinstance(child, str) or not child:
        return
    tip, ancestors = getattr(agent, '_toolbox_chain', (None, ()))
    agent._toolbox_chain = (child, ((ancestors if tip == parent else ()) + (parent,))[-32:])


def _workers(agent, profile):
    from hermes_constants import hermes_home_key
    from agent.subagents import background as bg
    sid = getattr(agent, 'session_id', None)
    if not profile or not isinstance(sid, str) or not sid:
        return []
    tip, ancestors = getattr(agent, '_toolbox_chain', (None, ()))
    ids = {sid, *(ancestors if tip == sid else ())}
    owner = hermes_home_key(profile)
    with bg._records_lock:
        rows = [(r.get('delegation_id'), r.get('status')) for r in bg._records.values()
                if r.get('_home') == owner and r.get('parent_session_id') in ids
                and r.get('status') in bg._LIVE_STATES]
    return [{'id': hashlib.sha256(key.encode()).hexdigest()[:10], 'state': state}
            for key, state in rows if isinstance(key, str) and key]


def _reasoning(agent, data):
    try:
        from agent import codex_persistent_turn as pt
    except ImportError:  # 1.0.5
        return
    from agent import codex_service_tiers as tiers, model_metadata as md
    model = getattr(agent, 'model', '')
    if not pt.persistent_turn_eligible(agent, model) or getattr(agent, '_delegate_depth', 0):
        return
    token = getattr(agent, 'api_key', None)
    if not isinstance(token, str) or not token:
        return
    # The regular catalog accessor may fetch over HTTP. Never refresh it while rendering.
    key = md._codex_oauth_token_fingerprint(token, agent.base_url)
    record = tiers._catalogs.get(key)
    now = time.time()
    if record is None or not 0 <= now - record.fetched_at < tiers._TTL:
        return
    slug = md.strip_codex_context_variant_suffix(md._bare_codex_slug(model))
    levels = record.reasoning_levels.get(slug, ())
    data['levels'] = [v for v in ('low', 'medium', 'high', 'xhigh', 'persistent') if v in levels]
    state = getattr(agent, pt.STATE_ATTR, None)
    if (not state or data['effort'] != 'persistent' or 'persistent' not in data['levels']
            or not getattr(agent, '_current_turn_id', None) or state.turn_id != pt._turn_identity([], agent)
            or state.session_id != agent.session_id or not state.budget_deadline_hash or not state.catalog):
        return
    budget = state.catalog[1]
    if not isinstance(budget, dict):
        return
    start = state.renewal if budget.get('refresh_interval_seconds') and state.renewal is not None else state.turn_start
    seconds = budget.get('budget_seconds')
    if type(start) not in (int, float) or not math.isfinite(start) or start > now or type(seconds) is not int or seconds <= 0:
        return
    deadline = start + seconds
    message = budget['deadline_template'].replace('{{ deadline }}', pt.format_deadline(deadline))
    if pt._hash(message) == state.budget_deadline_hash:
        data['remaining'] = max(0, int(deadline - now))


def snapshot(agent, profile, sid=None):
    config = getattr(agent, 'reasoning_config', None)
    effort = config.get('effort') if isinstance(config, dict) else None
    data = dict(protocol=1, levels=[], remaining=None, workers=_workers(agent, profile),
                effort=effort if effort in ('low', 'medium', 'high', 'xhigh', 'persistent') else None,
                phase='off', reuses=0, pass_ms=None, compression_ms=None,
                committed=0, hits=0, summary_model=None, account='unknown', miss='unknown', source='none')
    data.update(_stats(profile, sid or getattr(agent, 'session_id', None)))
    turn=getattr(agent,'_current_turn_id',None)
    data['advising']=bool(turn and getattr(agent,'_toolbox_advising',None)==turn)
    compressor = getattr(agent, 'context_compressor', None)
    last = getattr(compressor, '_last_compression_telemetry', None)
    if isinstance(last, dict) and type(last.get('total_duration_ms')) is int:
        data['compression_ms'] = max(0, last['total_duration_ms'])
    prepared = getattr(compressor, 'prepared_compaction', None)
    from agent.prepared_compaction import PreparedCompaction
    if isinstance(prepared, PreparedCompaction):
        with prepared._lock:
            data.update(phase=('running' if prepared._pending is not None else 'ready' if prepared._entry is not None
                               else 'cooldown' if prepared._retry_after > time.monotonic() else 'idle'),
                        reuses=prepared.toolbox_reuses, pass_ms=prepared.toolbox_pass_ms)
    _reasoning(agent, data)
    return data
