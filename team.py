"""Same-subscription collaboration: one tool, two per-conversation switches (MoA advice, delegation).

Ported from the self-use direct-team 1.0.2 design:
- The main model decides when to call `subscription_team`; simple work stays on the main model.
- Roles map to models of the SAME subscription, newest eligible version from the live catalog.
- Advice asks the tier directly above; Astra asks a fresh Astra.
- Execution reuses Hermes' own MoA reference prompt, auxiliary relay, Advanced Delegation's route
  validation and native delegate_task. No other account, no paid API, no fallback ladder.
"""
import hashlib
import json
import re
import threading
import time
import weakref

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
        rows = [e for e in load_pool(provider).entries() if e.runtime_api_key == key]
        if len(rows) != 1 or rows[0].auth_type != 'oauth':
            raise Unavailable('Codex main route is not a known subscription login')
    return dict(provider=provider, model=model, api_key=key, base_url=ENDPOINTS[provider], api_mode=MODES[provider])


def catalog(rt, *, input_tokens=1024, output_tokens=1500):
    """{model: supports_fast} for this exact account. Direct routes also check the allowance first."""
    if rt['provider'] == MAGPIE:
        _, models = magpie_config()
        return {m: False for m in models if classify(MAGPIE, m) and m not in GROUPS}
    import httpx
    from agent import codex_headers, model_metadata
    from agent.account_usage import _codex_backend_urls
    from agent.codex_service_tiers import _advertised_tiers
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
            rows, _ = model_metadata.fetch_codex_catalog_entries(http.get, endpoint)
            return {r['slug']: 'priority' in (_advertised_tiers(r) or ()) for r in rows
                    if isinstance(r, dict) and parse(CODEX, r.get('slug')) and r.get('visibility') == 'list'
                    and type(r.get('context_window')) is int and r['context_window'] >= input_tokens + output_tokens
                    and (r.get('available_in_plans') is None or usage.get('plan_type') in r['available_in_plans'])}
        usage = http.get(endpoint + '/api/oauth/usage').raise_for_status().json()
        if ((usage.get('extra_usage') or {}).get('is_enabled') is not False or not usage.get('seven_day')
                or any(not open_quota((usage.get(k) or {}).get('utilization'))
                       for k in ('seven_day', 'five_hour') if usage.get(k) is not None)):
            raise Unavailable('Claude allowance unavailable, unknown, or extra usage is enabled')
        models, cursors, params = {}, set(), {}
        for _ in range(20):
            page = http.get(endpoint + '/v1/models', params=params).raise_for_status().json()
            for r in page.get('data') or []:
                fields = parse(CLAUDE, r.get('id'))
                if (fields and type(r.get('max_input_tokens')) is int and r['max_input_tokens'] >= input_tokens
                        and type(r.get('max_tokens')) is int and r['max_tokens'] >= output_tokens):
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


_FAST_CLASSES = {}


def install_fast(cc):
    """Add the Codex priority tier to summary calls on this compressor only (prepared, automatic, manual).

    Done by giving this one instance a thin subclass, so the background pass's copy.copy() keeps the
    override with the right `self`. Applies only while the summary model is the one Toolbox set; a
    pinned stall-fallback route or the official main-model fallback is left untouched."""
    base = type(cc)
    if getattr(base, '_toolbox_fast_class', False):
        return
    cls = _FAST_CLASSES.get(base)
    if cls is None:
        def _apply_summary_route(self, call_kwargs, pinned=None):
            base._apply_summary_route(self, call_kwargs, pinned)
            fast = getattr(self, '_toolbox_fast', None)
            if (fast and not pinned and self.summary_model and self.summary_model == getattr(self, '_toolbox_summary', None)
                    and call_kwargs.get('model') == self.summary_model):
                call_kwargs['extra_body'] = {**(call_kwargs.get('extra_body') or {}), **fast}
        cls = _FAST_CLASSES[base] = type(base.__name__, (base,), {
            '_apply_summary_route': _apply_summary_route, '_toolbox_fast_class': True, '__module__': base.__module__})
    cc.__class__ = cls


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


SWITCH_KEYS = ('moa', 'delegate', 'jev')


class Team:
    def __init__(self, ctx):
        self.ctx = ctx
        self.lock = threading.Lock()
        self.activity = {}  # conversation -> last calls (bounded, for the panel)
        self.routes = {}    # session -> (provider, model) last seen by the turn hook
        self.summaries = {} # session -> {'model', 'state', 'fast'} for the panel
        self.resolved = {}  # session -> {role: exact model or None} from the live catalog
        self.catalogs = {}  # route digest -> (expires, models)
        self.pending = set()
        self.waiting = {}   # route digest -> {session: weakref(agent)} applied when the catalog arrives
        self.everywhere = False  # the tool was registered for every surface at load (profile default on)
        self._jev_seen = {}  # session -> sha256(user_text) last sent to Jev (bounded)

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
        return {'available': True, **self.flags(key), 'defaults': self.defaults(),
                'everywhere': self.everywhere, 'route': self.route_preview(route, resolved),
                'activity': recent, 'summary': summary}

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
        """Cached catalog of this exact account, or None while the first fetch runs in the background."""
        digest = hashlib.sha256(json.dumps([rt['provider'], rt['base_url'], rt['api_key']]).encode()).hexdigest()
        with self.lock:
            cached = self.catalogs.get(digest)
            if cached is None:
                try:
                    self.waiting.setdefault(digest, {})[sid] = weakref.ref(agent)
                except TypeError:
                    pass
            if (cached is None or cached[0] <= time.monotonic()) and digest not in self.pending:
                self.pending.add(digest)
                threading.Thread(target=self.fetch, args=(digest, rt), daemon=True, name='toolbox-catalog').start()
        return cached[1] if cached else None

    def apply(self, sid, agent, rt, models):
        """Resolve every role to an exact model and set the compressor's summary model.

        Prepared, automatic and manual compaction all read `summary_model`; the request keeps the main
        route's provider, endpoint and key. A user-set auxiliary.compression.model, the official
        main-model fallback latch and any model Toolbox did not set are left alone."""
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
            from hermes_cli.config import load_config_readonly
            cc = agent.context_compressor
            aux = (load_config_readonly().get('auxiliary') or {}).get('compression') or {}
        except Exception:
            return self.note(sid, None, 'official')
        if not isinstance(cc, ContextCompressor) or aux.get('model') or getattr(cc, '_summary_model_fallen_back', False):
            return self.note(sid, getattr(cc, 'summary_model', None) or None, 'official')
        model = summary_model(rt['provider'], rt['model'], models)
        if model and cc.summary_model in ('', getattr(cc, '_toolbox_summary', None)):
            cc.summary_model = model
            cc._toolbox_summary = model
            cc._toolbox_fast = self.fast_overrides(agent, rt, model, models)
            install_fast(cc)
        ours = bool(model and cc.summary_model == model)
        self.note(sid, cc.summary_model or None, 'cheap' if ours else 'official',
                  fast=bool(ours and getattr(cc, '_toolbox_fast', None)))

    @staticmethod
    def fast_overrides(agent, rt, model, models):
        """Codex priority tier for the summary model when this account's catalog offers it, else None."""
        if rt['provider'] != CODEX or not models.get(model):
            return None
        try:
            from agent.subagents.tuning import task_service_tier
            return task_service_tier('fast', {**rt, 'model': model}, agent)['request_overrides'] or None
        except Exception:
            return None

    def fetch(self, digest, rt):
        try:
            models, ttl = catalog(rt, input_tokens=32768, output_tokens=8192), 1800
        except Exception:
            models, ttl = {}, 300
        with self.lock:
            self.remember(self.catalogs, digest, (time.monotonic() + ttl, models))
            self.pending.discard(digest)
            waiters = self.waiting.pop(digest, {})
        for sid, ref in waiters.items():  # sessions whose first turn arrived before the catalog
            agent = ref()
            try:
                if agent is not None and runtime(agent) == rt:
                    self.apply(sid, agent, rt, models)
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
    return team
