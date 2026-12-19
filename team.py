"""Same-subscription collaboration: one tool, two per-conversation switches (MoA advice, delegation).

Ported from the self-use direct-team 1.0.2 design:
- The main model decides when to call `subscription_team`; simple work stays on the main model.
- Roles map to models of the SAME subscription, newest eligible version from the live catalog.
- Advice asks the tier directly above; Astra asks a fresh Astra.
- Execution reuses Hermes' own MoA reference prompt, auxiliary relay, Advanced Delegation's route
  validation and native delegate_task. No other account, no paid API, no fallback ladder.
"""
import hashlib
import inspect
import json
import logging
import os
import re
import threading
import time
import weakref
from pathlib import Path

log = logging.getLogger(__name__)

CODEX, CLAUDE, AGY, MAGPIE = 'openai-codex', 'anthropic', 'agy-cli', 'magpie'
ENDPOINTS = {CODEX: 'https://chatgpt.com/backend-api/codex', CLAUDE: 'https://api.anthropic.com'}
MODES = {CODEX: 'codex_responses', CLAUDE: 'anthropic_messages', MAGPIE: 'chat_completions'}
MAGPIE_NAMES = (MAGPIE, 'custom:magpie', 'custom')
PREFIXES = {CODEX: 'codex/', CLAUDE: 'claude/', AGY: 'agy-cli/'}
GROUPS = {'group/athena': CODEX, 'group/themis': CLAUDE}
FAMILY = r'(?P<family>(?!(?:alpha|beta|preview|experimental|dev|test|deprecated|rc)\d*\b)[a-z][a-z0-9]*)'
PATTERNS = {
    CODEX: r'gpt-(?P<major>\d{1,3})(?:\.(?P<minor>\d{1,3}))?-' + FAMILY + r'(?:-\d+[km])?',
    CLAUDE: r'claude-' + FAMILY + r'-(?P<major>\d{1,3})(?:-(?P<minor>\d{1,3}))?(?:-(?P<date>\d{8}))?',
    AGY: r'gemini-(?:(?P<major>\d{1,3})(?:\.(?P<minor>\d{1,3}))?-)?' + FAMILY,
}
# Strongest tier first; families in one tuple are peers.
TIERS = {CODEX: (('astra',), ('sol',), ('terra',), ('luna',)),
         CLAUDE: (('mythos', 'fable'), ('opus',), ('sonnet',), ('haiku',)),
         AGY: (('carbon',), ('neon',), ('helium',))}
ROLES = ('advise', 'research', 'implement', 'analyze', 'review')
DEFAULT_KEY = 'team_default'


class Unavailable(Exception):
    """Collaboration cannot run on a verified same-subscription route."""


# ---------------------------------------------------------------- model naming

def parse(kind, model):
    match = re.fullmatch(PATTERNS[kind], model or '') if kind in PATTERNS else None
    return match.groupdict() if match else None


def allowed_families(kind):
    return {f for tier in TIERS[kind] for f in tier} if kind in TIERS else set()


def classify(provider, model):
    """(kind, family) of the main route, or None. kind is CODEX, CLAUDE or AGY; Magpie entries map onto them."""
    if provider in ENDPOINTS:
        fields = parse(provider, model)
        return (provider, fields['family']) if fields and fields['family'] in allowed_families(provider) else None
    if provider in MAGPIE_NAMES and isinstance(model, str):
        if model in GROUPS:
            return GROUPS[model], None
        for kind, prefix in PREFIXES.items():
            if model.startswith(prefix) and (fields := parse(kind, model[len(prefix):])):
                if fields['family'] in allowed_families(kind):
                    return kind, fields['family']
    return None


def advisors(kind, family):
    """Ask the tier directly above. Astra asks Astra and Carbon asks Carbon; other top tiers ask a peer, then next tier."""
    tiers = TIERS[kind]
    if kind == CODEX and family in ('astra', None):
        return ('astra',)
    if kind == AGY and family in ('carbon', None):
        return ('carbon',)
    if family is None:
        return tiers[0]
    level = next((i for i, tier in enumerate(tiers) if family in tier), None)
    if level is None:
        return tuple(f for tier in tiers for f in tier)
    if level == 0:
        return tuple(f for f in tiers[0] if f != family) + tiers[1]
    return tiers[level - 1]


def choices(kind, family):
    if kind == CODEX:
        return dict(advise=advisors(kind, family), research=('terra',), implement=('terra',), analyze=('sol',), review=None)
    if kind == CLAUDE:
        return dict(advise=advisors(kind, family), research=('haiku',), implement=('sonnet',), analyze=('sonnet',), review=None)
    return dict(advise=advisors(kind, family), research=('helium',), implement=('helium',), analyze=('neon',), review=None)


def latest(kind, family, catalog):
    """Newest eligible bare model of one family. Codex long-context variants (-1m) are never role models."""
    versions = []
    for model in catalog:
        fields = parse(kind, model)
        if fields and fields['family'] == family and not (kind == CODEX and re.search(r'-\d+[km]$', model)):
            versions.append((tuple(int(fields.get(k) or 0) for k in ('major', 'minor', 'date')), model))
    if not versions:
        raise Unavailable(f'No eligible {family} model in this subscription')
    return max(versions)[1]


def pick(provider, main, role, catalog):
    """Exact model for a role. `catalog` maps the provider's own model names to 'supports fast tier'."""
    found = classify(provider, main)
    if not found or role not in ROLES:
        raise Unavailable('Not a subscription route')
    kind, family = found
    magpie = provider in MAGPIE_NAMES
    prefix = PREFIXES[kind] if magpie else ''
    bare = {m[len(prefix):]: m for m in catalog if m.startswith(prefix)} if magpie else {m: m for m in catalog}
    if role == 'review':
        if main in GROUPS:  # a group has no single model: review on its strongest member tier
            role = 'advise'
        else:
            if main not in catalog and re.sub(r'-\d+[km]$', '', main) not in catalog:
                raise Unavailable('Cannot verify the main model in this subscription')
            return main
    for candidate in choices(kind, family)[role]:
        try:
            return bare[latest(kind, candidate, bare)]
        except Unavailable:
            continue
    raise Unavailable(f'No eligible model for {role} in this subscription')


def validate_route(role, expected):
    """Pass the chosen route through Advanced Delegation's own model_map validator (no global change)."""
    from agent.delegation_registry import get_active_provider
    option = dict(name=role, description=role, **expected)
    config = {'backend': 'model_map', 'backends': {'model_map': {'options': [option]}}}
    result = get_active_provider(config).route_task({'option': role}, config)
    if {k: result.get(k) for k in expected} != expected:
        raise Unavailable('Delegation route did not validate')


# ---------------------------------------------------------------- live route / catalog

def magpie_config():
    from hermes_cli.config import load_config_readonly
    cfg = (load_config_readonly().get('providers') or {}).get(MAGPIE) or {}
    base = str(cfg.get('base_url') or '').rstrip('/')
    models = cfg.get('models')
    if not re.fullmatch(r'https?://(?:127\.0\.0\.1|localhost|\[::1\])(?::\d+)?/v1', base) or not isinstance(models, (list, dict)):
        return None, []
    return base, list(models)


def _hermes_home_path():
    try:
        from hermes_constants import get_hermes_home
        return Path(get_hermes_home())
    except Exception:
        return Path.home() / '.hermes'


def _home_key():
    try:
        from hermes_constants import hermes_home_key
        return str(hermes_home_key())
    except Exception:
        return str(_hermes_home_path())


def _codex_account_id(api_key):
    if not isinstance(api_key, str) or not api_key.strip():
        return None
    try:
        from agent.codex_headers import codex_account_headers
        acct = codex_account_headers(api_key).get('ChatGPT-Account-ID')
        return acct.strip() if isinstance(acct, str) and acct.strip() else None
    except Exception:
        return None


def account_identity(provider, base_url, api_key):
    """Return ``(stable_id, persistable)`` without ever embedding tokens."""
    norm_url = str(base_url or '').rstrip('/')
    if provider == CODEX:
        acct_id = _codex_account_id(api_key)
        return (acct_id, True) if acct_id else (None, False)
    if provider in MAGPIE_NAMES:
        if re.fullmatch(r'https?://(?:127\.0\.0\.1|localhost|\[::1\])(?::\d+)?/v1', norm_url):
            return 'local-magpie', True
        return None, False
    if provider == CLAUDE:
        # No verified stable OAuth account ID in the token yet: scope to this profile home + endpoint.
        return f'home:{_home_key()}', False
    return None, False


def catalog_key(home_key, provider, base_url, stable_id):
    """Stable digest for model catalog caching. Never contains an OAuth token or API key."""
    norm_url = str(base_url or '').rstrip('/')
    raw = json.dumps([str(home_key or ''), str(provider or ''), norm_url, str(stable_id or '')])
    return hashlib.sha256(raw.encode()).hexdigest()


def _aux_compression_cfg():
    try:
        from hermes_cli.config import load_config_readonly
        cfg = load_config_readonly() or {}
        aux = (cfg.get('auxiliary') or {}).get('compression') or {}
        return aux if isinstance(aux, dict) else {}
    except Exception:
        return {}


def _aux_has_explicit_route(aux):
    if not isinstance(aux, dict):
        return False
    provider = str(aux.get('provider') or '').strip().lower()
    if provider and provider != 'auto':
        return True
    if str(aux.get('model') or '').strip():
        return True
    if str(aux.get('base_url') or '').strip():
        return True
    return False


def _aux_has_explicit_reasoning(aux):
    if not isinstance(aux, dict):
        return False
    if aux.get('reasoning_effort'):
        return True
    extra = aux.get('extra_body')
    return isinstance(extra, dict) and isinstance(extra.get('reasoning'), dict)


def _is_route_authoritative(task):
    if getattr(task, 'authoritative', False):
        return True
    return 'route_authoritative' in str(task or '')


def runtime(agent):
    """The live parent transport, never a pool cursor or a fresh provider resolution."""
    from agent.subagents.config import _inherit_parent_endpoint
    provider, model = agent.provider, agent.model
    url, key = _inherit_parent_endpoint(agent, agent.base_url, agent.api_key)
    if not isinstance(key, str) or not key or not url:
        raise Unavailable('No live credential on the main route')
    if provider in MAGPIE_NAMES:
        base, models = magpie_config()
        if not base or url.rstrip('/') != base or model not in models or agent.api_mode != MODES[MAGPIE]:
            raise Unavailable('Main route is not the local Magpie gateway')
        return dict(provider=MAGPIE, model=model, api_key=key, base_url=base, api_mode=MODES[MAGPIE])
    if provider not in ENDPOINTS or url.rstrip('/') != ENDPOINTS[provider] or agent.api_mode != MODES[provider]:
        raise Unavailable('Main route is not a direct subscription')
    if provider == CLAUDE:
        from agent.anthropic_credentials import _is_oauth_token
        if not _is_oauth_token(key):
            raise Unavailable('Claude main route is not a subscription login')
    else:
        from agent.credential_pool import load_pool
        entries = list(load_pool(provider).entries())
        rows = [e for e in entries if e.runtime_api_key == key]
        if not rows:
            acct_id = _codex_account_id(key)
            if acct_id:
                rows = [e for e in entries
                        if getattr(e, 'auth_type', None) == 'oauth'
                        and _codex_account_id(getattr(e, 'runtime_api_key', None)) == acct_id]
        if len(rows) != 1 or rows[0].auth_type != 'oauth':
            raise Unavailable('Codex main route is not a known subscription login')
    return dict(provider=provider, model=model, api_key=key, base_url=ENDPOINTS[provider], api_mode=MODES[provider])


def runtime_from_compressor(cc):
    """Build and verify a same-subscription runtime dict from a ContextCompressor instance alone."""
    provider = getattr(cc, 'provider', None) or ''
    model = getattr(cc, 'model', None) or ''
    url = str(getattr(cc, 'base_url', None) or '').rstrip('/')
    key = getattr(cc, 'api_key', None) or ''
    api_mode = getattr(cc, 'api_mode', None) or ''
    if not provider or not model or not isinstance(key, str) or not key or not url:
        return None
    if not classify(provider, model):
        return None
    if provider in MAGPIE_NAMES:
        base, models = magpie_config()
        if not base or url != base or model not in models:
            return None
        if api_mode and api_mode != MODES[MAGPIE]:
            return None
        return dict(provider=MAGPIE, model=model, api_key=key, base_url=base, api_mode=MODES[MAGPIE])
    if provider not in ENDPOINTS or url != ENDPOINTS[provider]:
        return None
    if api_mode and api_mode != MODES[provider]:
        return None
    if provider == CLAUDE:
        from agent.anthropic_credentials import _is_oauth_token
        if not _is_oauth_token(key):
            return None
    else:
        if not _codex_account_id(key):
            # Still verify via credential pool when JWT header is absent.
            try:
                from agent.credential_pool import load_pool
                rows = [e for e in load_pool(provider).entries() if e.runtime_api_key == key]
                if len(rows) != 1 or rows[0].auth_type != 'oauth':
                    return None
            except Exception:
                return None
    return dict(provider=provider, model=model, api_key=key, base_url=ENDPOINTS[provider], api_mode=MODES[provider])


def _fetch_codex_models_http(http, endpoint, *, input_tokens=1024, output_tokens=1500, plan_type=None):
    from agent import model_metadata
    from agent.codex_service_tiers import _advertised_tiers
    rows, _ = model_metadata.fetch_codex_catalog_entries(http.get, endpoint)
    return {r['slug']: 'priority' in (_advertised_tiers(r) or ()) for r in rows
            if isinstance(r, dict) and parse(CODEX, r.get('slug')) and r.get('visibility') == 'list'
            and type(r.get('context_window')) is int and r['context_window'] >= input_tokens + output_tokens
            and (plan_type is None or r.get('available_in_plans') is None or plan_type in r['available_in_plans'])}


def _fetch_claude_models_http(http, endpoint, *, input_tokens=1024, output_tokens=1500, usage=None):
    def open_quota(value):
        return type(value) in (int, float) and 0 <= value < 100
    models, cursors, params = {}, set(), {}
    for _ in range(20):
        page = http.get(endpoint + '/v1/models', params=params).raise_for_status().json()
        for r in page.get('data') or []:
            fields = parse(CLAUDE, r.get('id'))
            if (fields and type(r.get('max_input_tokens')) is int and r['max_input_tokens'] >= input_tokens
                    and type(r.get('max_tokens')) is int and r['max_tokens'] >= output_tokens):
                if usage is None:
                    models[r['id']] = False
                else:
                    quota = usage.get('seven_day_' + fields['family'])
                    if quota is None or open_quota(quota.get('utilization')):
                        models[r['id']] = False
        if page.get('has_more') is False:
            return models
        cursor = page.get('last_id')
        if not cursor or cursor in cursors:
            break
        cursors.add(cursor)
        params = {'after_id': cursor}
    raise Unavailable('Incomplete Claude model catalog')


def catalog_models_only(rt, *, input_tokens=32768, output_tokens=8192, timeout=3.0):
    """Fetch ``{model: supports_fast}`` for compression without gating on /usage quota.

    Uses a single overall deadline so cold-start compression never stalls behind slow HTTP calls.
    """
    if rt['provider'] == MAGPIE:
        _, models = magpie_config()
        return {m: False for m in models if classify(MAGPIE, m) and m not in GROUPS}
    import httpx
    from agent import codex_headers
    p, key, endpoint = rt['provider'], rt['api_key'], rt['base_url']
    headers = {'Authorization': 'Bearer ' + key}
    if p == CODEX:
        headers.update(codex_headers.codex_account_headers(key))
    else:
        headers.update({'anthropic-version': '2023-06-01', 'anthropic-beta': 'oauth-2025-04-20'})
    deadline = time.monotonic() + max(0.5, float(timeout))
    req_timeout = max(0.5, min(float(timeout), deadline - time.monotonic()))
    with httpx.Client(headers=headers, timeout=req_timeout, follow_redirects=False) as http:
        if p == CODEX:
            return _fetch_codex_models_http(http, endpoint, input_tokens=input_tokens, output_tokens=output_tokens)
        return _fetch_claude_models_http(http, endpoint, input_tokens=input_tokens, output_tokens=output_tokens)


def catalog(rt, *, input_tokens=1024, output_tokens=1500):
    """{model: supports_fast} for this exact account. Direct routes also check the allowance first."""
    if rt['provider'] == MAGPIE:
        _, models = magpie_config()
        return {m: False for m in models if classify(MAGPIE, m) and m not in GROUPS}
    import httpx
    from agent import codex_headers
    from agent.account_usage import _codex_backend_urls
    p, key, endpoint = rt['provider'], rt['api_key'], rt['base_url']
    headers = {'Authorization': 'Bearer ' + key}
    if p == CODEX:
        headers.update(codex_headers.codex_account_headers(key))
    else:
        headers.update({'anthropic-version': '2023-06-01', 'anthropic-beta': 'oauth-2025-04-20'})

    def open_quota(value):
        return type(value) in (int, float) and 0 <= value < 100

    with httpx.Client(headers=headers, timeout=8, follow_redirects=False) as http:
        if p == CODEX:
            usage = http.get(_codex_backend_urls(endpoint)[0]).raise_for_status().json()
            limits = usage.get('rate_limit') or {}
            windows = [limits[w] for w in ('primary_window', 'secondary_window') if limits.get(w) is not None]
            if (limits.get('allowed') is not True or limits.get('limit_reached') is not False or not windows
                    or (usage.get('spend_control') or {}).get('reached')
                    or not all(open_quota(w.get('used_percent')) for w in windows)):
                raise Unavailable('Codex allowance unavailable or unknown')
            return _fetch_codex_models_http(
                http, endpoint, input_tokens=input_tokens, output_tokens=output_tokens, plan_type=usage.get('plan_type'))
        usage = http.get(endpoint + '/api/oauth/usage').raise_for_status().json()
        if ((usage.get('extra_usage') or {}).get('is_enabled') is not False or not usage.get('seven_day')
                or any(not open_quota((usage.get(k) or {}).get('utilization'))
                       for k in ('seven_day', 'five_hour') if usage.get(k) is not None)):
            raise Unavailable('Claude allowance unavailable, unknown, or extra usage is enabled')
        return _fetch_claude_models_http(
            http, endpoint, input_tokens=input_tokens, output_tokens=output_tokens, usage=usage)


# ---------------------------------------------------------------- execution

def advise(agent, rt, model, task, fast):
    """One tool-free advisor call with Hermes' MoA reference prompt. One attempt, no recovery ladder."""
    from agent import moa_loop as moa
    view = moa._reference_messages([{'role': 'user', 'content': task['goal'] + '\n' + task.get('context', '')}])
    messages = [{'role': 'system', 'content': moa._REFERENCE_SYSTEM_PROMPT}, *view]
    if rt['provider'] == MAGPIE:
        import httpx
        with httpx.Client(timeout=60, trust_env=False, follow_redirects=False) as http:
            result = http.post(rt['base_url'] + '/chat/completions',
                               headers={'Authorization': 'Bearer ' + rt['api_key'], 'User-Agent': 'hermes-toolbox'},
                               json=dict(model=model, messages=messages, max_tokens=1500, stream=False)
                               ).raise_for_status().json()
        text = ((result.get('choices') or [{}])[0].get('message') or {}).get('content')
    else:
        from agent import auxiliary_client as aux
        p = rt['provider']
        with aux._relay_aux_call_scope(('moa_reference',), {}):
            req = aux._prepare_aux_request('moa_reference', provider=p, model=model, base_url=rt['base_url'],
                                           api_key=rt['api_key'], api_mode=rt['api_mode'], main_runtime={},
                                           messages=messages, temperature=None, max_tokens=1500, tools=None,
                                           timeout=60, extra_body=fast, reasoning_config=None,
                                           extra_headers=moa._slot_request_headers(rt, agent), route_info=None,
                                           async_mode=False)
            if (req.request_provider != p or req.final_model != model or req.resolved_api_mode != MODES[p]
                    or getattr(req.client, 'api_key', None) != rt['api_key']
                    or str(req.client.base_url).rstrip('/') != ENDPOINTS[p]):
                raise Unavailable('Advisor request did not stay on the main subscription')
            result = aux._relay_sync_completion(
                req.client, req.kwargs, provider=p, api_mode=MODES[p],
                create=lambda payload: aux._create_with_progress_once(req.client, payload, 'moa_reference', provider=p))
            result = aux._validate_llm_response(result, 'moa_reference', provider=p, base_url=req.base_info,
                                                client=req.client)
        text = moa._extract_text(result)
    if not isinstance(text, str) or not text.strip() or moa._is_failed_reference(text):
        raise Unavailable('Advisor returned no usable answer')
    return {'advisor': model, 'guidance': text.strip()[:7500]}


class FixedParent:
    """Parent view for the native child builder: the child's lease must not pick another account."""
    _credential_pool = None
    provider: str
    requested_provider: str

    def __init__(self, parent):
        self._parent = parent

    def __getattr__(self, name):
        return getattr(self._parent, name)


def delegate(agent, rt, model, role, tasks, fast):
    from agent.subagents.spawn import delegate_task
    if role == 'review':
        tasks = [dict(t, goal='Review only. Report evidence and gaps against the stated requirements. '
                              'Do not modify files. ' + t['goal']) for t in tasks]
    cfg = dict(provider=rt['provider'], model=model, base_url=rt['base_url'], api_mode=rt['api_mode'],
               api_key=rt['api_key'], fallback_providers=[], request_overrides=fast)
    fixed = FixedParent(agent)
    if rt['provider'] == MAGPIE:
        from agent.credential_pool import CredentialPool, get_custom_provider_pool_key
        pool_key = get_custom_provider_pool_key(rt['base_url'], MAGPIE)
        if not pool_key:
            raise Unavailable('Cannot pin the Magpie child route')
        # An explicit provider would re-run its resolver; an empty pinned pool keeps this exact key.
        fixed.provider, fixed.requested_provider = 'custom', MAGPIE
        fixed._credential_pool = CredentialPool(pool_key, [])
        cfg.pop('provider')
    return delegate_task(parent_agent=fixed, tasks=tasks, credentials_cfg=cfg, background=False)


def run(agent, role, tasks):
    from agent.subagents.tuning import task_service_tier
    rt = runtime(agent)
    models = catalog(rt, input_tokens=4096 if role == 'advise' else 16384,
                     output_tokens=1500 if role == 'advise' else 8192)
    model = pick(rt['provider'], rt['model'], role, models)
    expected = dict(provider=rt['provider'], model=model, fallback_providers=[])
    tier = 'fast' if rt['provider'] == CODEX and model != rt['model'] and models.get(model) else 'normal'
    if tier == 'fast':
        expected['service_tier'] = 'fast'
    validate_route(role, expected)
    if runtime(agent) != rt:
        raise Unavailable('Main account changed during collaboration')
    fast = task_service_tier(tier, {**rt, 'model': model}, agent)['request_overrides'] if rt['provider'] != MAGPIE else {}
    if role == 'advise':
        return json.dumps(advise(agent, {**rt, 'model': model}, model, tasks[0], fast), ensure_ascii=False)
    return delegate(agent, rt, model, role, tasks, fast)


# ---------------------------------------------------------------- plugin surface

SCHEMA = {
    'name': 'subscription_team',
    'description': ('Same-subscription collaborators, available only when the user enabled them for this chat. '
                    'advise: ask one tool-free stronger model for a second opinion on a blocker, conflicting '
                    'evidence or a hard tradeoff (exactly one task). research / implement / analyze: delegate '
                    'independent subtasks to cheaper models of the same subscription. review: independent '
                    'acceptance check on the main model. Do simple work yourself. Never include secrets.'),
    'parameters': {'type': 'object', 'required': ['role', 'tasks'], 'additionalProperties': False, 'properties': {
        'role': {'type': 'string', 'enum': list(ROLES)},
        'tasks': {'type': 'array', 'minItems': 1, 'maxItems': 6, 'items': {
            'type': 'object', 'required': ['goal'], 'additionalProperties': False,
            'properties': {'goal': {'type': 'string'}, 'context': {'type': 'string'}}}}}},
}

HINT_BASE = ('subscription_team is enabled for this chat. Stay on the selected main model and do simple work directly; '
             'use the tool only when it helps.')
HINT_MOA = ('For a blocker, conflicting evidence or a complex tradeoff, call role=advise with one concise question '
            'and sanitized evidence. Re-plan on new evidence; do not ask the same question twice.')
HINT_DELEGATE = ('For independent subtasks, prefer subscription_team over plain delegate_task: research for lookup, '
                 'implement for bounded edits, analyze for diagnosis, review for an independent acceptance check '
                 'of complex changes. Batch only disjoint work and verify every result yourself.')


HINT_OFF = 'subscription_team was turned off for this chat. Work on the main model.'


def _texts(row):
    for value in (row.get('api_content'), row.get('content')):
        if isinstance(value, str):
            yield value
        elif isinstance(value, list):
            for part in value:
                if isinstance(part, dict) and isinstance(part.get('text'), str):
                    yield part['text']


def last_hint(history):
    """The collaboration note the model most recently saw in this transcript, or None.

    Hermes replays what a hook appended to a user message, so the note only needs saying once; it is
    said again when the switches change or compaction dropped the message that carried it."""
    for row in reversed(history or []):
        if isinstance(row, dict) and row.get('role') == 'user':
            for text in _texts(row):
                if HINT_OFF in text:
                    return HINT_OFF
                if HINT_BASE in text:
                    return ' '.join(part for part in (HINT_BASE, HINT_MOA, HINT_DELEGATE) if part in text)
    return None


def live_parent(sid):
    from agent.subagent_lifecycle import get_active_subagent_parent
    agent = get_active_subagent_parent()
    if (not agent or not sid or agent.session_id != sid or getattr(agent, '_delegate_depth', 0)
            or getattr(agent, '_persist_disabled', False)):
        return None
    return agent


def conversation_key(agent=None, sid=''):
    if agent is not None:
        try:
            from agent.prompt_cache_scope import conversation_id
            return conversation_id(agent)
        except Exception:
            pass
    return sid


def session_agent(sid):
    """The gateway-owned agent of a Desktop session, if it is resident in this process."""
    try:
        from gateway.run_api import _ACTIVE_RUNNER
        from gateway.session_authorities import active_authority
        from gateway.session_contract import SessionRef
        authority = active_authority(_ACTIVE_RUNNER)
        if not authority or sid not in authority.sessions:
            return None
        return authority.agent(SessionRef(authority.profile_id, sid))
    except Exception:
        return None


def session_route(sid):
    """(provider, model) of a Desktop session from the gateway's own session info.

    Works when the agent is lazy, runs in a worker process, or rotated ids; never trusts the UI."""
    try:
        from gateway.run_api import _ACTIVE_RUNNER
        from gateway.session_authorities import active_authority
        from gateway.session_contract import SessionRef
        from gateway.session_local import local_session_info
        authority = active_authority(_ACTIVE_RUNNER)
        if not authority or sid not in authority.sessions:
            return None
        info = local_session_info(authority, SessionRef(authority.profile_id, sid))
        provider, model = info.get('provider'), info.get('model')
        return (provider, model) if provider and model else None
    except Exception:
        return None


# ---------------------------------------------------------------- compression model

CHEAP = {CODEX: 'terra', CLAUDE: 'haiku', AGY: 'helium'}
CATALOG_TTL = 86400        # 24h disk/memory TTL for model list (stale-while-revalidate)
FAIL_TTL = 300             # 5m memory TTL after failed catalog refresh
QUARANTINE_TTL = 1800      # 30m cooldown after Toolbox-injected summary model fails
SLOW_SUMMARY_SECONDS = 30.0
CATALOG_CACHE_FILE = '.toolbox-catalog-cache.json'

_TEAMS_BY_HOME = {}        # hermes_home_key() -> Team (multi-profile isolation)
_SEAM_LOCK = threading.Lock()
_SEAM_INSTALLED = False
_ORIG_APPLY_SUMMARY_ROUTE = None


def compression_extra_body(provider, model, supports_fast, aux_cfg=None, *, strip_tier=False):
    """Build clean ``extra_body`` for compression summary calls without inheriting parent overrides."""
    body = {}
    if provider == CODEX:
        if supports_fast and not strip_tier:
            body['service_tier'] = 'priority'
        if not _aux_has_explicit_reasoning(aux_cfg):
            # enabled: False maps to {"effort": "none"} on models supporting none (e.g. gpt-6.1-terra),
            # omitting summary:"auto" and encrypted_content to avoid long reasoning streams.
            body['reasoning'] = {'enabled': False}
    # Claude Haiku: no fast tier, omit reasoning so provider uses its fast default safely.
    # AGY/Magpie: no fast tier or reasoning override (handled by Magpie).
    return body or None


def summary_model(provider, main, models):
    """Cheapest same-subscription summary model for this main route, or None (official default)."""
    found = classify(provider, main)
    if not found:
        return None
    kind = found[0]
    prefix = PREFIXES[kind] if provider in MAGPIE_NAMES else ''
    bare = {m[len(prefix):]: m for m in models if m.startswith(prefix)}
    try:
        return bare[latest(kind, CHEAP[kind], bare)]
    except Unavailable:
        return None


def _read_disk_catalog(path):
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _write_disk_catalog(path, data):
    tmp = path.with_name(f'{path.name}.{os.getpid()}.{threading.get_ident()}.tmp')
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(data, separators=(',', ':'), sort_keys=True)
        fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.write(fd, payload.encode('utf-8'))
        finally:
            os.close(fd)
        os.chmod(str(tmp), 0o600)
        os.replace(str(tmp), str(path))
    except Exception:
        try:
            tmp.unlink(missing_ok=True)
        except Exception:
            pass


def _hermes_version():
    try:
        from hermes_cli import version as vmod
        return str(getattr(vmod, '__version__', '') or getattr(vmod, 'VERSION', '') or 'unknown')
    except Exception:
        return 'unknown'


def check_compression_abi():
    """Layer 1: load-time ABI contract check before touching ContextCompressor._apply_summary_route."""
    try:
        from agent.context_compressor import ContextCompressor
        from agent import auxiliary_client
        from hermes_cli import plugins as hp
    except Exception as exc:
        return False, f'import failed: {type(exc).__name__}'
    fn = getattr(ContextCompressor, '_apply_summary_route', None)
    if not callable(fn):
        return False, 'missing ContextCompressor._apply_summary_route'
    try:
        params = list(inspect.signature(fn).parameters.values())
    except (TypeError, ValueError):
        return False, 'uninspectable _apply_summary_route signature'
    if len(params) < 2 or 'pinned' not in {p.name for p in params}:
        return False, '_apply_summary_route signature changed'
    try:
        src = inspect.getsource(ContextCompressor._call_summary_llm)
    except Exception:
        return False, 'cannot inspect _call_summary_llm source'
    if '_apply_summary_route(' not in src:
        return False, '_call_summary_llm no longer calls _apply_summary_route'
    try:
        call_params = set(inspect.signature(auxiliary_client.call_llm).parameters)
    except Exception:
        return False, 'uninspectable call_llm signature'
    if not {'model', 'extra_body', 'main_runtime'}.issubset(call_params):
        return False, 'call_llm signature missing expected kwargs'
    hooks = getattr(hp, 'VALID_HOOKS', set()) or set()
    if not {'pre_auxiliary_call', 'post_auxiliary_call'}.issubset(hooks):
        return False, 'missing pre/post_auxiliary_call hooks'
    return True, None


def _wrapped_apply_summary_route(self, call_kwargs, pinned=None, *args, **kwargs):
    orig = _ORIG_APPLY_SUMMARY_ROUTE
    team = _TEAMS_BY_HOME.get(_home_key())
    if team is None or not isinstance(call_kwargs, dict):
        return orig(self, call_kwargs, pinned, *args, **kwargs)
    try:
        chosen = team.prepare_compression(self, call_kwargs, pinned=pinned)
    except Exception as exc:
        log.warning('Toolbox compression seam error (fail-open): %s', type(exc).__name__)
        try:
            team.set_health(lastStatus='seam-error', lastError=type(exc).__name__)
        except Exception:
            pass
        chosen = None
    if chosen is None:
        return orig(self, call_kwargs, pinned, *args, **kwargs)
    model, extra_body, account_id, rt = chosen
    result = orig(self, call_kwargs, pinned, *args, **kwargs)
    try:
        if not pinned and call_kwargs.get('model') == model and extra_body:
            existing = call_kwargs.get('extra_body')
            call_kwargs['extra_body'] = {**(existing if isinstance(existing, dict) else {}), **extra_body}
            team.record_dispatch_expectation(
                provider=rt['provider'], base_url=rt['base_url'], main_model=rt['model'],
                expected_model=model, account_id=account_id, extra_body=extra_body,
            )
    except Exception as exc:
        log.warning('Toolbox compression extra_body error (fail-open): %s', type(exc).__name__)
        try:
            team.set_health(lastStatus='seam-error', lastError=type(exc).__name__)
        except Exception:
            pass
    return result


def _run_seam_self_test(team):
    """Layer 2: offline dry-run self-test against the installed class-level wrapper."""
    from agent.context_compressor import ContextCompressor
    from unittest.mock import patch

    def make_fake(**overrides):
        cc = ContextCompressor.__new__(ContextCompressor)
        cc.summary_model = ''
        cc.provider = CODEX
        cc.model = 'gpt-6.3-astra'
        cc.base_url = ENDPOINTS[CODEX]
        cc.api_key = 'fake-token'
        cc.api_mode = MODES[CODEX]
        cc._summary_model_fallen_back = False
        cc._last_aux_model_failure_model = None
        for k, v in overrides.items():
            setattr(cc, k, v)
        return cc

    fake_rt = dict(provider=CODEX, model='gpt-6.3-astra', api_key='fake-token',
                   base_url=ENDPOINTS[CODEX], api_mode=MODES[CODEX])
    fake_cat = {'gpt-6.3-astra': True, 'gpt-6.1-terra': True}
    with patch.object(team_module_self(), 'runtime_from_compressor', lambda cc: dict(fake_rt)), \
         patch.object(team_module_self(), 'account_identity', lambda p, u, k: ('self-test-acct', False)), \
         patch.object(team_module_self(), '_aux_compression_cfg', lambda: aux_state['cfg']), \
         patch.object(team, 'resolve_compression_catalog', lambda rt, **kw: dict(fake_cat)):
        aux_state = {'cfg': {}}
        # 1. Eligible route injects cheap model + service_tier + low reasoning
        kw1 = {'task': 'compression'}
        cc1 = make_fake()
        cc1._apply_summary_route(kw1)
        if kw1.get('model') != 'gpt-6.1-terra' or not isinstance(kw1.get('extra_body'), dict):
            return False, 'eligible mock did not inject model/extra_body'
        # 2. Pinned stall fallback untouched
        kw2 = {'task': 'compression'}
        cc2 = make_fake()
        cc2._apply_summary_route(kw2, {'provider': 'x', 'model': 'y'})
        if kw2.get('model') != 'y' or 'extra_body' in kw2:
            return False, 'pinned stall fallback was modified'
        # 3. Fallen-back latch untouched
        kw3 = {'task': 'compression'}
        cc3 = make_fake(_summary_model_fallen_back=True)
        cc3._apply_summary_route(kw3)
        if kw3.get('model') == 'gpt-6.1-terra' or 'extra_body' in kw3:
            return False, 'fallen-back latch was ignored'
        # 4. Explicit auxiliary.compression.provider untouched
        aux_state['cfg'] = {'provider': 'openrouter'}
        kw4 = {'task': 'compression'}
        cc4 = make_fake()
        cc4._apply_summary_route(kw4)
        if kw4.get('model') == 'gpt-6.1-terra' or 'extra_body' in kw4:
            return False, 'explicit auxiliary.compression.provider was ignored'
    return True, None


def team_module_self():
    import sys
    return sys.modules[__name__]


def install_compression_seam(team):
    """Install the single idempotent class-level seam and run Layer 1 + Layer 2 checks."""
    global _SEAM_INSTALLED, _ORIG_APPLY_SUMMARY_ROUTE
    home = _home_key()
    with _SEAM_LOCK:
        _TEAMS_BY_HOME[home] = team
        ok, reason = check_compression_abi()
        if not ok:
            team.set_health(seam='seam-broken', disabled=True, reason=reason)
            log.warning('Hermes Toolbox compression seam disabled (hermes=%s): %s', _hermes_version(), reason)
            return False
        if not _SEAM_INSTALLED:
            from agent.context_compressor import ContextCompressor
            _ORIG_APPLY_SUMMARY_ROUTE = ContextCompressor._apply_summary_route
            ContextCompressor._apply_summary_route = _wrapped_apply_summary_route
            _SEAM_INSTALLED = True
    # Run Layer 2 dry-run self-test while temporarily keeping team active
    team.set_health(seam='ok', disabled=False, reason=None)
    saved_health = dict(team.health)
    saved_expect = list(team._pending_expectations)
    saved_tls = getattr(team._tls, 'expect', None)
    try:
        st_ok, st_reason = _run_seam_self_test(team)
    except Exception as exc:
        st_ok, st_reason = False, f'self-test exception: {type(exc).__name__}'
    finally:
        team._pending_expectations = saved_expect
        team._tls.expect = saved_tls
    if not st_ok:
        team.set_health(seam='self-test-failed', disabled=True, reason=st_reason)
        log.warning('Hermes Toolbox compression self-test failed (hermes=%s): %s', _hermes_version(), st_reason)
        return False
    team.set_health(**{**saved_health, 'seam': 'ok', 'disabled': False, 'reason': None, 'hermesVersion': _hermes_version()})
    return True


def uninstall_compression_seam(home_key=None):
    """Remove a profile's Team registration (used by tests and clean teardown)."""
    with _SEAM_LOCK:
        _TEAMS_BY_HOME.pop(home_key or _home_key(), None)


SWITCH_KEYS = ('moa', 'delegate', 'jev')


class Team:
    def __init__(self, ctx):
        self.ctx = ctx
        self.lock = threading.Lock()
        self.home_key = _home_key()
        self.cache_path = _hermes_home_path() / CATALOG_CACHE_FILE
        self.activity = {}    # conversation -> last calls (bounded, for the panel)
        self.routes = {}      # session -> (provider, model) last seen by the turn hook
        self.summaries = {}   # session -> {'model', 'state', 'fast'} for the panel
        self.resolved = {}    # session -> {role: exact model or None} from the live catalog
        self.catalogs = {}    # stable catalog_key -> (expires, models)
        self.pending = set()
        self.waiting = {}     # stable catalog_key -> {session: weakref(agent)}
        self.everywhere = False
        self._jev_seen = {}   # session -> sha256(user_text) last sent to Jev (bounded)
        self._quarantine = {} # (account_key, model) -> {'until': ts, 'tier_only': bool, 'reason': str}
        self._tls = threading.local()       # per-thread pending expectation handed to pre_auxiliary_call
        self._pending_expectations = []     # bounded fallback list for cross-thread dispatch
        self._inflight_compressions = {}    # api_request_id (or thread id) -> in-flight attempt metadata
        self._last_had_tier = {}            # (account_key, model) -> bool (avoids mutating shared cc)
        self._inflight_catalogs = {}        # catalog_key -> threading.Event for cold-miss dedup
        self.health = {
            'seam': 'uninstalled',
            'disabled': False,
            'reason': None,
            'hermesVersion': _hermes_version(),
            'lastStatus': None,        # 'ok' | 'bypassed' | 'slow' | 'wrong-route' | 'error'
            'lastModel': None,
            'lastDurationSec': None,
            'lastError': None,
            'mismatchCount': 0,
            'quarantined': 0,
        }
        self._load_disk_catalog()

    def set_health(self, **patch):
        with self.lock:
            self.health.update(patch)
            now = time.time()
            self.health['quarantined'] = sum(1 for v in self._quarantine.values() if v.get('until', 0) > now)

    def _load_disk_catalog(self):
        raw = _read_disk_catalog(self.cache_path)
        for key, entry in raw.items():
            if not isinstance(entry, dict):
                continue
            ts = entry.get('ts')
            models = entry.get('models')
            if isinstance(ts, (int, float)) and isinstance(models, dict):
                self.catalogs[key] = (float(ts) + CATALOG_TTL, dict(models))

    def _persist_catalog(self, key, models):
        try:
            data = _read_disk_catalog(self.cache_path)
            data[key] = {'ts': time.time(), 'models': {str(k): bool(v) for k, v in models.items()}}
            # Keep disk cache bounded
            if len(data) > 32:
                oldest = sorted(data.items(), key=lambda kv: kv[1].get('ts', 0))[:len(data) - 32]
                for k, _ in oldest:
                    data.pop(k, None)
            _write_disk_catalog(self.cache_path, data)
        except Exception:
            pass

    @staticmethod
    def state_id(key):
        return 'team_' + hashlib.sha256(key.encode()).hexdigest()[:32]

    def defaults(self):
        """This profile's switches for chats that never set their own (kanban workers, group chats, new chats)."""
        try:
            values = self.ctx.state.get(DEFAULT_KEY, {})
        except Exception:
            values = {}
        values = values if isinstance(values, dict) else {}
        return {k: values.get(k) is True for k in SWITCH_KEYS}

    def flags(self, key):
        if not key:
            return {k: False for k in SWITCH_KEYS}
        try:
            values = self.ctx.state.get(self.state_id(key), {})
        except Exception:
            values = {}
        values = values if isinstance(values, dict) else {}
        base = self.defaults()
        return {k: values[k] if type(values.get(k)) is bool else base[k] for k in SWITCH_KEYS}

    def route_preview(self, route, resolved=None):
        if not route:
            return None
        provider, model = route
        found = classify(provider, model)
        if not found:
            return {'eligible': False, 'provider': provider, 'model': model}
        roles = choices(*found)
        return {'eligible': True, 'provider': provider, 'model': model, 'resolved': resolved is not None,
                'roles': {r: {'families': list(v) if v else ['main'], 'model': (resolved or {}).get(r)}
                          for r, v in roles.items()}}

    def remember(self, table, key, value):
        if len(table) >= 64 and key not in table:
            table.pop(next(iter(table)))
        table[key] = value

    def control(self, params, *, session_id=None, **_):
        params = params if isinstance(params, dict) else {}
        sid = session_id or ''
        agent = session_agent(sid)
        key = conversation_key(agent, sid)
        route = ((getattr(agent, 'provider', None), getattr(agent, 'model', None)) if agent is not None else None)
        route = route if route and all(route) else (session_route(sid) or self.routes.get(sid))
        if not key:
            return {'available': False}
        name, value, scope = params.get('name'), params.get('value'), params.get('scope', 'chat')
        if name is not None:
            if name not in SWITCH_KEYS or type(value) is not bool or scope not in ('chat', 'profile'):
                return {'available': True, 'error': 'invalid', **self.flags(key), 'defaults': self.defaults()}
            with self.lock:
                store_key = DEFAULT_KEY if scope == 'profile' else self.state_id(key)
                try:
                    existing = self.ctx.state.get(store_key, {})
                except Exception:
                    existing = {}
                updated = {k: v for k, v in (existing.items() if isinstance(existing, dict) else ())
                           if k in SWITCH_KEYS and type(v) is bool}
                updated[name] = value
                self.ctx.state.set(store_key, updated)
        with self.lock:
            recent = list(self.activity.get(key, ()))
            summary = dict(self.summaries.get(sid) or {})
            resolved = self.resolved.get(sid)
            health = dict(self.health)
            now = time.time()
            health['quarantined'] = sum(1 for v in self._quarantine.values() if v.get('until', 0) > now)
        return {'available': True, **self.flags(key), 'defaults': self.defaults(),
                'everywhere': self.everywhere, 'route': self.route_preview(route, resolved),
                'activity': recent, 'summary': summary, 'compressionHealth': health}

    def _quarantine_entry(self, account_id, model):
        with self.lock:
            entry = self._quarantine.get((account_id or '', model or ''))
            if not entry:
                return None
            if entry.get('until', 0) <= time.time():
                self._quarantine.pop((account_id or '', model or ''), None)
                return None
            return dict(entry)

    def _record_model_failure(self, account_id, model, *, had_service_tier=False, reason='error'):
        if not model:
            return
        k = (account_id or '', model)
        now = time.time()
        with self.lock:
            cur = self._quarantine.get(k)
            if had_service_tier and not (cur and cur.get('tier_only') and cur.get('until', 0) > now):
                self._quarantine[k] = {'until': now + QUARANTINE_TTL, 'tier_only': True, 'reason': reason[:160]}
            else:
                self._quarantine[k] = {'until': now + QUARANTINE_TTL, 'tier_only': False, 'reason': reason[:160]}
            self.health['quarantined'] = sum(1 for v in self._quarantine.values() if v.get('until', 0) > now)

    def prepare_compression(self, cc, call_kwargs, pinned=None):
        """Decide ``(model, extra_body, account_id, rt)`` for a single ContextCompressor call, or None."""
        if pinned or self.health.get('disabled'):
            return None
        if getattr(cc, '_summary_model_fallen_back', False):
            # If the official fallback just fired on our injected model, quarantine it so clearing the latch won't loop.
            failed = getattr(cc, '_last_aux_model_failure_model', None)
            injected = getattr(cc, '_toolbox_summary', None)
            if failed and injected and failed == injected:
                rt = runtime_from_compressor(cc)
                acct_id = account_identity(rt['provider'], rt['base_url'], rt['api_key'])[0] if rt else None
                with self.lock:
                    had_tier = bool(self._last_had_tier.get((acct_id or '', injected), False))
                self._record_model_failure(acct_id, injected, had_service_tier=had_tier,
                                           reason='summary_fallback')
            return None
        if _is_route_authoritative(call_kwargs.get('task')):
            return None
        existing = getattr(cc, 'summary_model', '') or ''
        injected = getattr(cc, '_toolbox_summary', None)
        if existing and existing != injected:
            return None
        aux = _aux_compression_cfg()
        if _aux_has_explicit_route(aux):
            return None
        rt = runtime_from_compressor(cc)
        if rt is None:
            return None
        acct_id, _ = account_identity(rt['provider'], rt['base_url'], rt['api_key'])
        models = self.resolve_compression_catalog(rt, sync_timeout=3.0)
        if not models:
            return None
        model = summary_model(rt['provider'], rt['model'], models)
        if not model:
            return None
        q = self._quarantine_entry(acct_id, model)
        if q and not q.get('tier_only'):
            return None
        strip_tier = bool(q and q.get('tier_only'))
        # Check if compressor previously failed on this exact injected model without setting fallen_back latch
        failed = getattr(cc, '_last_aux_model_failure_model', None)
        if failed and failed == model and injected == model and not strip_tier:
            with self.lock:
                had_tier = bool(self._last_had_tier.get((acct_id or '', model), False))
            self._record_model_failure(acct_id, model, had_service_tier=had_tier,
                                       reason='summary_failure')
            q = self._quarantine_entry(acct_id, model)
            if q and not q.get('tier_only'):
                return None
            strip_tier = bool(q and q.get('tier_only'))
        extra = compression_extra_body(rt['provider'], model, bool(models.get(model)), aux, strip_tier=strip_tier)
        if existing in ('', injected):
            cc.summary_model = model
            cc._toolbox_summary = model
            with self.lock:
                self._last_had_tier[(acct_id or '', model)] = bool(extra and 'service_tier' in extra)
        return model, extra, acct_id, rt

    def resolve_compression_catalog(self, rt, *, sync_timeout=3.0):
        """Return ``{model: supports_fast}``: memory -> disk (stale-while-revalidate) -> deduped sync fetch."""
        acct_id, persistable = account_identity(rt['provider'], rt['base_url'], rt['api_key'])
        key = catalog_key(self.home_key, rt['provider'], rt['base_url'], acct_id or rt['api_key'][:8])
        now = time.time()
        with self.lock:
            cached = self.catalogs.get(key)
            expired = cached is None or cached[0] <= now
            need_bg = expired and key not in self.pending
            if need_bg and cached is not None:
                self.pending.add(key)
        if cached is not None:
            if need_bg:
                threading.Thread(target=self.fetch, args=(key, rt, persistable, True),
                                 daemon=True, name='toolbox-catalog').start()
            return cached[1]
        # Complete cold miss: deduplicate concurrent callers behind one Event.
        with self.lock:
            cached = self.catalogs.get(key)
            if cached is not None:
                return cached[1]
            ev = self._inflight_catalogs.get(key)
            owner = ev is None
            if owner:
                ev = threading.Event()
                self._inflight_catalogs[key] = ev
        if not owner:
            ev.wait(timeout=max(0.5, float(sync_timeout)))
            with self.lock:
                cached = self.catalogs.get(key)
            return cached[1] if cached is not None else {}
        try:
            try:
                models = catalog_models_only(rt, input_tokens=32768, output_tokens=8192, timeout=sync_timeout)
            except Exception:
                models = None
            if models:
                with self.lock:
                    self.remember(self.catalogs, key, (time.time() + CATALOG_TTL, models))
                if persistable:
                    self._persist_catalog(key, models)
                return models
            with self.lock:
                self.remember(self.catalogs, key, (time.time() + FAIL_TTL, {}))
            return {}
        finally:
            with self.lock:
                self._inflight_catalogs.pop(key, None)
            ev.set()

    def record_dispatch_expectation(self, *, provider, base_url, main_model, expected_model, account_id, extra_body):
        exp = {
            'ts': time.monotonic(),
            'provider': provider,
            'base_url': str(base_url or '').rstrip('/'),
            'main_model': main_model,
            'expected_model': expected_model,
            'account_id': account_id,
            'had_tier': bool(extra_body and 'service_tier' in extra_body),
            'had_reasoning': bool(extra_body and 'reasoning' in extra_body),
        }
        self._tls.expect = exp
        with self.lock:
            self._pending_expectations.append(exp)
            if len(self._pending_expectations) > 32:
                del self._pending_expectations[:-32]

    def _pop_expectation(self, *, provider=None, base_url=None, model=None):
        now = time.monotonic()
        exp = getattr(self._tls, 'expect', None)
        if exp is not None:
            self._tls.expect = None
            if (now - exp.get('ts', 0)) <= 60.0:
                with self.lock:
                    if exp in self._pending_expectations:
                        self._pending_expectations.remove(exp)
                return exp
        norm_url = str(base_url or '').rstrip('/')
        with self.lock:
            self._pending_expectations = [e for e in self._pending_expectations if (now - e.get('ts', 0)) <= 60.0]
            for i in range(len(self._pending_expectations) - 1, -1, -1):
                e = self._pending_expectations[i]
                if ((not provider or e['provider'] == provider)
                        and (not norm_url or e['base_url'] == norm_url)
                        and (not model or model in (e['expected_model'], e['main_model']))):
                    return self._pending_expectations.pop(i)
        return None

    @staticmethod
    def _extract_wire_fields(request):
        body = request.get('body') if isinstance(request, dict) and isinstance(request.get('body'), dict) else {}
        extra = body.get('extra_body') if isinstance(body.get('extra_body'), dict) else {}
        tier = body.get('service_tier') or extra.get('service_tier')
        reasoning = body.get('reasoning') or extra.get('reasoning')
        return tier, reasoning

    def _prune_inflight(self, now):
        stale = [k for k, v in self._inflight_compressions.items() if (now - v.get('ts', 0)) > 600.0]
        for k in stale:
            self._inflight_compressions.pop(k, None)
        while len(self._inflight_compressions) > 64:
            self._inflight_compressions.pop(next(iter(self._inflight_compressions)))

    def warm_catalog(self, **_):
        """Best-effort background catalog warm-up on session open."""
        try:
            if self.health.get('disabled'):
                return
            for p, url in ENDPOINTS.items():
                pass  # warmed lazily per active session route in turn_started
        except Exception:
            pass

    def on_pre_auxiliary_call(self, *, aux_task=None, model=None, provider=None, base_url=None,
                              api_request_id=None, request=None, **_):
        """Layer 3 observer: verify every actual compression dispatch matches the expected same-subscription route."""
        if aux_task != 'compression':
            return
        exp = self._pop_expectation(provider=provider, base_url=base_url, model=model)
        wire_tier, wire_reasoning = self._extract_wire_fields(request)
        if exp is None:
            return
        attempt_key = str(api_request_id) if api_request_id else f'tid:{threading.get_ident()}'
        record = {
            **exp,
            'ts': time.monotonic(),
            'wire_tier': wire_tier,
            'wire_reasoning': wire_reasoning,
        }
        with self.lock:
            self._prune_inflight(record['ts'])
            self._inflight_compressions[attempt_key] = record
        norm_actual_url = str(base_url or '').rstrip('/')
        norm_exp_url = exp['base_url']
        if provider and exp['provider'] and provider != exp['provider']:
            log.warning('Toolbox compression WRONG ROUTE: expected provider=%s model=%s, got provider=%s model=%s — disabling injection',
                        exp['provider'], exp['expected_model'], provider, model)
            self.set_health(seam='wrong-route', disabled=True, lastStatus='wrong-route',
                            lastModel=model, reason=f'provider mismatch: {provider} != {exp["provider"]}')
            return
        if norm_actual_url and norm_exp_url and norm_actual_url != norm_exp_url:
            log.warning('Toolbox compression WRONG ROUTE: expected base_url=%s, got base_url=%s — disabling injection',
                        norm_exp_url, norm_actual_url)
            self.set_health(seam='wrong-route', disabled=True, lastStatus='wrong-route',
                            lastModel=model, reason='base_url mismatch')
            return
        if model and model == exp['main_model'] and model != exp['expected_model']:
            with self.lock:
                self.health['mismatchCount'] = int(self.health.get('mismatchCount') or 0) + 1
                self.health['lastStatus'] = 'bypassed'
                self.health['lastModel'] = model
            log.warning('Toolbox compression BYPASSED: expected %s but dispatched main model %s',
                        exp['expected_model'], model)
            return
        if model and model == exp['expected_model']:
            self.set_health(lastStatus='ok', lastModel=model, lastError=None)

    def on_post_auxiliary_call(self, *, aux_task=None, model=None, provider=None, api_duration=None,
                               error=None, error_type=None, api_request_id=None, **_):
        """Layer 3 observer: track latency and quarantine failing Toolbox-injected summary models."""
        if aux_task != 'compression':
            return
        attempt_key = str(api_request_id) if api_request_id else f'tid:{threading.get_ident()}'
        with self.lock:
            exp = self._inflight_compressions.pop(attempt_key, None)
        dur = float(api_duration) if isinstance(api_duration, (int, float)) else None
        if error or error_type:
            err_text = str(error or error_type)[:160]
            if exp and model == exp['expected_model']:
                had_tier = bool(exp.get('wire_tier') or exp.get('had_tier'))
                self._record_model_failure(exp.get('account_id'), model,
                                           had_service_tier=had_tier, reason=err_text)
            self.set_health(lastStatus='error', lastModel=model, lastDurationSec=dur, lastError=err_text)
            return
        if dur is not None and dur > SLOW_SUMMARY_SECONDS:
            log.warning(
                'Toolbox compression SLOW: model=%s duration=%.1fs wire_tier=%s wire_reasoning=%s had_tier=%s had_reasoning=%s',
                model, dur,
                exp.get('wire_tier') if exp else None,
                exp.get('wire_reasoning') if exp else None,
                exp.get('had_tier') if exp else None,
                exp.get('had_reasoning') if exp else None,
            )
            self.set_health(lastStatus='slow', lastModel=model, lastDurationSec=round(dur, 1), lastError=None)
        elif model:
            self.set_health(lastStatus='ok', lastModel=model,
                            lastDurationSec=round(dur, 1) if dur is not None else None, lastError=None)

    def turn_started(self, session_id=''):
        """Once per turn: learn this session's route, resolve its team from the live catalog and point the
        official compressor at a cheap same-subscription model. Never blocks the turn on the network."""
        agent = live_parent(session_id)
        if agent is None:
            return
        with self.lock:
            self.remember(self.routes, session_id, (agent.provider, agent.model))
        if not classify(agent.provider, agent.model):
            return self.note(session_id, None, 'official')
        try:
            rt = runtime(agent)
        except Exception as exc:
            return self.note(session_id, None, 'unverified',
                             reason=str(exc) if isinstance(exc, Unavailable) else type(exc).__name__)
        models = self.models(rt, session_id, agent)
        if models is None:
            return self.note(session_id, None, 'loading')
        self.apply(session_id, agent, rt, models)

    def models(self, rt, sid, agent):
        """Cached catalog of this stable account, or None while the first fetch runs in the background."""
        acct_id, persistable = account_identity(rt['provider'], rt['base_url'], rt['api_key'])
        digest = catalog_key(self.home_key, rt['provider'], rt['base_url'], acct_id or rt['api_key'][:8])
        now = time.time()
        with self.lock:
            cached = self.catalogs.get(digest)
            if cached is None:
                try:
                    self.waiting.setdefault(digest, {})[sid] = weakref.ref(agent)
                except TypeError:
                    pass
            if (cached is None or cached[0] <= now) and digest not in self.pending:
                self.pending.add(digest)
                threading.Thread(target=self.fetch, args=(digest, rt, persistable, False),
                                 daemon=True, name='toolbox-catalog').start()
        return cached[1] if cached else None

    def apply(self, sid, agent, rt, models):
        """Resolve every role to an exact model and set the compressor's summary model."""
        if not models:
            return self.note(sid, None, 'unverified', reason='catalog unavailable')
        resolved = {}
        for role in ROLES:
            try:
                resolved[role] = pick(rt['provider'], rt['model'], role, models)
            except Unavailable:
                resolved[role] = None
        with self.lock:
            self.remember(self.resolved, sid, resolved)
        try:
            from agent.context_compressor import ContextCompressor
            cc = agent.context_compressor
            aux = _aux_compression_cfg()
        except Exception:
            return self.note(sid, None, 'official')
        if (not isinstance(cc, ContextCompressor) or _aux_has_explicit_route(aux)
                or getattr(cc, '_summary_model_fallen_back', False) or self.health.get('disabled')):
            return self.note(sid, getattr(cc, 'summary_model', None) or None, 'official')
        model = summary_model(rt['provider'], rt['model'], models)
        acct_id, _ = account_identity(rt['provider'], rt['base_url'], rt['api_key'])
        q = self._quarantine_entry(acct_id, model) if model else None
        if q and not q.get('tier_only'):
            return self.note(sid, None, 'quarantined', reason=q.get('reason'))
        if model and cc.summary_model in ('', getattr(cc, '_toolbox_summary', None)):
            cc.summary_model = model
            cc._toolbox_summary = model
            strip_tier = bool(q and q.get('tier_only'))
            extra = compression_extra_body(rt['provider'], model, bool(models.get(model)), aux, strip_tier=strip_tier)
            with self.lock:
                self._last_had_tier[(acct_id or '', model)] = bool(extra and 'service_tier' in extra)
        ours = bool(model and cc.summary_model == model)
        self.note(sid, cc.summary_model or None, 'cheap' if ours else 'official',
                  fast=bool(ours and models.get(model) and not (q and q.get('tier_only'))))

    def fetch(self, digest, rt, persistable=False, models_only=False):
        try:
            if models_only:
                models = catalog_models_only(rt, input_tokens=32768, output_tokens=8192, timeout=8.0)
            else:
                models = catalog(rt, input_tokens=32768, output_tokens=8192)
            ttl = CATALOG_TTL
        except Exception:
            # For compression fallback safety, retry model-only fetch before giving up.
            try:
                models = catalog_models_only(rt, input_tokens=32768, output_tokens=8192, timeout=5.0)
                ttl = CATALOG_TTL
            except Exception:
                models, ttl = {}, FAIL_TTL
        if models and persistable:
            self._persist_catalog(digest, models)
        with self.lock:
            self.remember(self.catalogs, digest, (time.time() + ttl, models))
            self.pending.discard(digest)
            waiters = self.waiting.pop(digest, {})
        expected_acct, _ = account_identity(rt['provider'], rt['base_url'], rt['api_key'])
        for sid, ref in waiters.items():  # sessions whose first turn arrived before the catalog
            agent = ref()
            try:
                if agent is None:
                    continue
                cur = runtime(agent)
                cur_acct, _ = account_identity(cur['provider'], cur['base_url'], cur['api_key'])
                if (cur['provider'] == rt['provider'] and cur['base_url'] == rt['base_url']
                        and cur['model'] == rt['model'] and cur_acct == expected_acct):
                    self.apply(sid, agent, cur, models)
            except Exception:
                pass

    def note(self, sid, model, state, fast=False, reason=None):
        with self.lock:
            self.remember(self.summaries, sid, {'model': model, 'state': state, 'fast': fast, 'reason': reason})

    def hint(self, session_id='', history=None, user_text=''):
        """The note for this turn: empty when the transcript already carries the current one."""
        agent = live_parent(session_id)
        if agent is None or 'subscription_team' not in (getattr(agent, 'valid_tool_names', None) or ()):
            return ''
        flags = self.flags(conversation_key(agent, session_id))
        seen = last_hint(history)
        if not any((flags.get('moa', False), flags.get('delegate', False))) or not classify(agent.provider, agent.model):
            return HINT_OFF if seen not in (None, HINT_OFF) else ''
        parts = [HINT_BASE]
        if flags.get('moa', False):
            parts.append(HINT_MOA)
        if flags.get('delegate', False) and 'delegate_task' in agent.valid_tool_names:
            parts.append(HINT_DELEGATE)
        wanted = ' '.join(parts)
        note = '' if seen == wanted else wanted
        eff = {
            'moa': bool(flags.get('moa', False)),
            'delegate': bool(flags.get('delegate', False) and 'delegate_task' in agent.valid_tool_names),
        }
        if flags.get('jev') and user_text and any(eff.values()):
            text_hash = hashlib.sha256(str(user_text).encode('utf-8')).hexdigest()
            dedup_key = f"{text_hash}:{int(eff['moa'])}:{int(eff['delegate'])}"
            if session_id:
                with self.lock:
                    dup = self._jev_seen.get(session_id) == dedup_key
            else:
                dup = False
            if not dup:
                jev_note = self._jev_advice(user_text, eff)
                if jev_note is not None and session_id:
                    with self.lock:
                        self.remember(self._jev_seen, session_id, dedup_key)
                if jev_note:
                    return f'{note}\n{jev_note}' if note else jev_note
        return note

    @staticmethod
    def _jev_advice(user_text, flags):
        try:
            from . import jev_gate

            cfg_magpie = {}
            try:
                from hermes_cli.config import load_config_readonly
                cfg_magpie = ((load_config_readonly() or {}).get('providers') or {}).get(MAGPIE) or {}
            except Exception:
                cfg_magpie = {}
            base, key = jev_gate.resolve_gateway(cfg_magpie=cfg_magpie)
            if not base or not key:
                return None
            return jev_gate.advise_turn_result(user_text, flags=flags, base_url=base, api_key=key)
        except Exception:
            return None

    def record(self, key, row):
        with self.lock:
            if len(self.activity) >= 64 and key not in self.activity:
                self.activity.pop(next(iter(self.activity)))
            rows = self.activity.setdefault(key, [])
            rows.append(row)
            del rows[:-8]

    def invoke(self, args, *, session_id='', **_):
        agent = live_parent(session_id)
        key = conversation_key(agent, session_id) if agent else ''
        role, tasks = (args or {}).get('role'), (args or {}).get('tasks')
        flags = self.flags(key)
        if not agent or role not in ROLES or not flags['moa' if role == 'advise' else 'delegate']:
            return json.dumps({'error': 'This collaborator is not enabled for this chat. Continue on the main model.'})
        if role != 'advise' and 'delegate_task' not in agent.valid_tool_names:
            return json.dumps({'error': 'Delegation is not available in this chat. Continue on the main model.'})
        if (not isinstance(tasks, list) or not tasks or len(tasks) > 6 or (role == 'advise' and len(tasks) != 1)
                or any(not isinstance(t, dict) or set(t) - {'goal', 'context'} or not str(t.get('goal', '')).strip()
                       or not all(isinstance(v, str) and len(v) <= 12000 for v in t.values()) for t in tasks)):
            return json.dumps({'error': 'Give each task a goal and optional brief context; advise takes exactly one task.'})
        started = time.monotonic()
        try:
            result = run(agent, role, tasks)
            model = json.loads(result).get('advisor') if role == 'advise' else None
            self.record(key, {'role': role, 'tasks': len(tasks), 'ok': True, 'model': model,
                              'ms': round(1000 * (time.monotonic() - started))})
            return result
        except Exception as exc:
            reason = str(exc) if isinstance(exc, Unavailable) else type(exc).__name__
            self.record(key, {'role': role, 'tasks': len(tasks), 'ok': False, 'reason': reason[:160],
                              'ms': round(1000 * (time.monotonic() - started))})
            # No provider body, prompt or credential in errors; never retry on another route.
            return json.dumps({'error': f'Collaboration unavailable: {reason[:160]}. Continue on the main model.'})


def register(ctx):
    team = Team(ctx)
    ctx.register_rpc('team', team.control)
    # Default on for this profile: its group-chat turns and kanban workers have no Desktop surface, so the tool
    # gets its own toolset on every platform. Decided once at load; the tool list never changes mid-session.
    team.everywhere = any((team.defaults()['moa'], team.defaults()['delegate']))
    ctx.register_tool(name='subscription_team', toolset='subscription_team' if team.everywhere else 'desktop_ui',
                      schema=SCHEMA, handler=team.invoke, description=SCHEMA['description'],
                      default_platforms=() if team.everywhere else ('desktop',))
    install_compression_seam(team)
    ctx.register_hook('on_session_open', team.warm_catalog)
    ctx.register_hook('pre_auxiliary_call', team.on_pre_auxiliary_call)
    ctx.register_hook('post_auxiliary_call', team.on_post_auxiliary_call)
    return team
