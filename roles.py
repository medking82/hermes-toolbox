"""Opt-in delegation backend. Core owns the child lifecycle and provider."""
import re

from agent.delegation_provider import DelegationProvider, DelegationRouteError


class RoleRoutes(DelegationProvider):
    name = 'hermes-toolbox'
    display_name = 'Hermes Toolbox'
    summary = 'Use the parent provider and explicitly configured model IDs by task role.'
    roles = ('research', 'implement', 'analyze', 'review')

    def task_parameters(self, config):
        return {'toolbox_role': {'type': 'string', 'enum': list(self.roles),
                                 'description': 'Required role. Only select a role authorized for this task.'}}

    def description(self, config):
        return 'Specify toolbox_role on every task. Use review for independent verification. A role does not grant permissions.'

    def route_task(self, task, config):
        if any(config.get(k) for k in ('provider', 'model', 'base_url', 'api_mode', 'fallback_providers', 'request_overrides')):
            raise DelegationRouteError('Conflicting delegation overrides. Use the default backend or remove the conflict.')
        role = task.get('toolbox_role')
        if role not in self.roles:
            raise DelegationRouteError('Choose an authorized toolbox_role for each task.')
        model = self.settings(config).get(role)
        tier = None
        if isinstance(model, dict):
            if set(model) != {'model', 'service_tier'} or model['service_tier'] not in ('normal', 'fast'):
                raise DelegationRouteError('Use only model and an explicit normal or fast service_tier.')
            if config.get('service_tier'):
                raise DelegationRouteError('Choose either a global or a role-specific service tier.')
            tier, model = model['service_tier'], model['model']
        if not isinstance(model, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,95}', model) or model == 'auto':
            raise DelegationRouteError('Set an exact model ID or inherit for this role in delegation.backends.hermes-toolbox.')
        route = {'label': role, 'fallback_providers': []}
        if tier:
            route['service_tier'] = tier
        if model != 'inherit':
            route['model'] = model
        if config.get('reasoning_effort'):
            route['reasoning_effort'] = config['reasoning_effort']
        return route
