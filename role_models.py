"""Profile-level choices from Hermes's model picker. Only Hermes resolves credentials."""
from dataclasses import dataclass
import hashlib
import json
import re
from urllib.parse import urlsplit

ROLES = ('advise', 'research', 'implement', 'analyze', 'review')
WORKER_ROLES = ROLES[1:]
PINS = 'team_role_pins'

# Hermes resolves these aliases before it looks for a named custom endpoint.
# Exclude ambiguous custom names, including the aliases of dedicated auxiliary branches.
_CODEX = {'openai-codex', 'openai_codex', 'codex', 'chatgpt', 'chatgpt-codex'}
_RESERVED = _CODEX | {'auto', 'main', 'moa', 'custom', 'local', 'nous', 'nous-portal', 'nousresearch',
                      'openrouter', 'or', 'xai-oauth', 'x-ai-oauth', 'grok-oauth', 'xai-grok-oauth'}


def task_name(role):
    return 'toolbox_' + role


def register_tasks(ctx):
    for role in ROLES:
        label = 'Advisor' if role == 'advise' else role.title()
        ctx.register_auxiliary_task(task_name(role), display_name='Toolbox · ' + label,
                                    description='Select a provider and model, then confirm in Toolbox → Role models.')


@dataclass(frozen=True)
class Selection:
    provider: str
    model: str
    base_url: str
    api_mode: str

    def revision(self, role):
        # The UI gets an opaque comparison token, never endpoint settings or credentials.
        fields = [role, self.provider, self.model, self.base_url, self.api_mode]
        return hashlib.sha256(json.dumps(fields).encode()).hexdigest()

    def child_route(self):
        route = {'provider': self.provider, 'model': self.model, 'fallback_providers': []}
        if self.base_url:
            route['base_url'] = self.base_url
        if self.api_mode:
            route['api_mode'] = self.api_mode
        return route


def selection(slot):
    """Read only public route fields. Inherited picker values are not explicit choices."""
    if not isinstance(slot, dict):
        return None
    values = [slot.get(key) or '' for key in ('provider', 'model', 'base_url', 'api_mode')]
    if not all(isinstance(s, str) and s.isprintable() for s in values):
        return None
    provider, model, url, mode = (s.strip() for s in values)
    provider = provider.lower()
    if provider.startswith('custom:') and provider[7:] in _RESERVED:
        return None
    if provider in _CODEX:
        provider = 'openai-codex'
    elif provider in ('claude', 'claude-code', 'claude-oauth'):
        provider = 'anthropic'
    if (not re.fullmatch(r'[a-z0-9_.-]+(?::[a-z0-9_.-]+)?', provider)
            or provider in ('auto', 'main', 'moa') or not model or model.lower() == 'auto'
            or (mode and not re.fullmatch(r'[a-zA-Z0-9_.-]+', mode))
            or '://' in model or len(model) > 256 or (provider == 'custom' and not url)):
        return None
    if url:
        try:
            parts = urlsplit(url)
            if (parts.scheme not in ('http', 'https') or not parts.hostname or parts.username is not None
                    or parts.query or parts.fragment or parts.port == 0 or '\\' in url
                    or any(char.isspace() for char in url)):
                return None
        except ValueError:
            return None
    return Selection(provider, model, url, mode)


def read_pins(state):
    pins = state.get(PINS, {})
    if not isinstance(pins, dict):
        raise ValueError('Invalid Toolbox role settings')
    return {role: pins[role] for role in ROLES if role in pins}


def picks(config):
    aux = config.get('auxiliary')
    return {role: selection(aux.get(task_name(role))) if isinstance(aux, dict) else None for role in ROLES}


def active_choices(state, config):
    """Missing key = automatic. A changed or deleted selection stays paused until user action."""
    try:
        pins = read_pins(state)
    except Exception:
        return dict.fromkeys(ROLES)
    if not pins:
        return {}
    available = picks(config)
    active = {}
    for role, revision in pins.items():
        chosen = available[role]
        active[role] = chosen if chosen and chosen.revision(role) == revision else None
    return active


def role_settings(state, config, params):
    """Confirm a picker revision or restore automatic selection. Never accept a route from RPC."""
    pins = read_pins(state)
    choices = {}
    for role, picked in picks(config).items():
        choice = {'revision': None}
        if picked:
            choice.update(provider=picked.provider, model=picked.model, revision=picked.revision(role))
        choices[role] = choice
    if 'role' in params or 'revision' in params:
        role = params.get('role')
        if role not in ROLES or 'revision' not in params:
            return {'error': 'invalid'}
        if params['revision'] is None:
            pins.pop(role, None)
        elif not choices[role]['revision'] or choices[role]['revision'] != params['revision']:
            return {'error': 'changed'}
        else:
            pins[role] = choices[role]['revision']
        state.set(PINS, pins)
    for role, choice in choices.items():
        choice['active'] = bool(choice['revision'] and pins.get(role) == choice['revision'])
        choice['paused'] = role in pins and not choice['active']
    return {'choices': choices}
