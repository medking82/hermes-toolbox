"""Developer-only, called synchronously inside a trusted Desktop main-turn hook.
No prompt, CLI, RPC, persisted grant or plugin-discovery entry point.
"""
import hashlib
import json
import operator
import re
import threading
import time

from agent import toolbox_team as team
from agent.subscription_summary import _send

_LOCK=threading.Lock()
_TASK=('Repair the boundary bug. A batch contains one through four items inclusive. '
       'Current code: allowed(n) = 1 <= n < 4. A report says a batch of four is rejected.')
_RULES=('Synthetic exercise. You have at most six actions. Return exactly one action per response: '
        'EDIT < N or EDIT <= N replaces the upper comparison (N is a digit); TEST runs the reported case; '
        'PROBE N checks an integer from -9 to 9; DONE ends the exercise. No other output.')


def register_once(ctx,plugin,sid,model,consent,record):
    """Register only from a trusted test host after explicit approval, never at startup."""
    expires=time.monotonic()+600
    used=False
    pending={}

    def expire():
        with _LOCK:
            pending.clear()

    def hook(*,session_id=None,turn_id=None,platform=None,parent_session_id=None,**event):
        nonlocal used
        if session_id!=sid or platform!='desktop' or parent_session_id or not turn_id:
            return
        with _LOCK:
            if used:
                return
            used=True
            parent=team._current.get()
            if (parent is None or event.get('model')!=model or time.monotonic()>=expires
                    or parent.session_id!=sid or parent._current_turn_id!=turn_id):
                return
            try:
                if consent() is not True:
                    return
                provider,selected,key=team.identity(parent)
                if (provider,selected)!=(team.CODEX,model):
                    return
                pending[turn_id]=[parent,hashlib.sha256(key.encode()).digest(),None]
            except Exception:
                return
        timer=threading.Timer(max(0,expires-time.monotonic()),expire)
        timer.daemon=True
        timer.start()

    def before(*,session_id=None,turn_id=None,platform=None,api_request_id=None,**event):
        if session_id!=sid or platform!='desktop' or not api_request_id:
            return
        with _LOCK:
            entry=pending.get(turn_id)
            if not entry:
                return
            engine=getattr(entry[0],'context_compressor',None)
            candidate=getattr(engine,'_pending',None)
            if (entry[2] is not None or engine is None or not candidate or candidate.request!=api_request_id
                    or candidate.binding is not engine._binding or candidate.model!=model
                    or candidate.wire is not None or event.get('provider')!=team.CODEX
                    or event.get('model')!=model):
                entry[2]=False
            else:
                entry[2]=candidate

    def after(*,session_id=None,turn_id=None,platform=None,api_request_id=None,**event):
        if session_id!=sid or platform!='desktop':
            return
        with _LOCK:
            entry=pending.pop(turn_id,None)
        if entry is None:
            return
        parent,expected,observed=entry
        def valid():
            return time.monotonic()<expires and consent() is True
        token=team._current.set(parent)
        try:
            if (event.get('provider')!=team.CODEX or event.get('model')!=model
                    or event.get('response_model')!=model or not api_request_id
                    or api_request_id!=getattr(parent,'_current_api_request_id',None)):
                raise PermissionError('Unmatched main request')
            result=arm(sid,turn_id,model,valid,plugin,expected=expected,observed=observed)()
        except Exception:
            result={'status':'stopped'}
        finally:
            team._current.reset(token)
        record(result)
    ctx.register_hook('post_api_request',after)
    ctx.register_hook('pre_api_request',before)
    ctx.register_hook('pre_llm_call',hook)


def arm(sid,turn,model,consent,plugin,*,expected,observed=None):
    """The trusted caller provides fresh, revocable approval for this exact turn."""
    parent=team._current.get()
    if parent is None:
        raise PermissionError('Active approved Desktop parent required')
    engine=getattr(parent,'context_compressor',None)
    proof=getattr(engine,'_binding',None)
    request_id=getattr(parent,'_current_api_request_id',None)
    def matched():
        if observed is False:
            return False
        if hasattr(proof,'confirmed_request') and proof.confirmed_request!=request_id:
            return False
        if observed is None:
            return getattr(proof,'confirmed_request',None)==request_id
        return (observed.binding is proof and observed.request==request_id
                and observed.model==model and observed.wire is True)
    def current():
        return (bool(sid and turn and request_id) and team._current.get() is parent
                and isinstance(request_id,str) and request_id.startswith(f'{turn}:api:')
                and parent._current_api_request_id==request_id and parent.context_compressor is engine
                and getattr(engine,'requires_serving_proof',False) is True and engine._pending is None
                and engine._binding is proof and getattr(proof,'active',False) is True
                and getattr(proof,'confirmed',False) is True and matched()
                and parent.session_id==sid and parent._current_turn_id==turn
                and parent.platform=='desktop' and not getattr(parent,'_parent_session_id',None)
                and parent.provider==team.CODEX and parent.model==model and consent() is True)
    if not current():
        raise PermissionError('Active approved Desktop parent required')
    bound=team.identity(parent)
    if (bound[:2]!=(team.CODEX,model) or not bound[2] or engine.api_key!=bound[2]
            or hashlib.sha256(bound[2].encode()).digest()!=expected):
        raise PermissionError('Main route mismatch')
    expires=time.monotonic()+600
    closed=False
    count=0

    class Lease:
        @property
        def active(self):
            return (not closed and bound is not None and time.monotonic()<expires and current()
                    and engine.api_key==bound[2] and team.identity(parent)==bound)
    lease=Lease()

    def request(messages):
        nonlocal count
        if bound is None or count>=24 or not lease.active:
            raise PermissionError('Expired trial')
        if model not in team.catalog(bound,8192,8192) or not lease.active:
            raise PermissionError('Subscription unavailable')
        count+=1
        result=_send(bound[2],model,messages,provider=team.CODEX,endpoint=team.ORIGIN[team.CODEX],
                     mode=team.MODE[team.CODEX],reserve=8192,binding=lease)
        if not lease.active:
            raise PermissionError('Expired trial')
        return result.choices[0].message.content.strip()

    def execute():
        nonlocal closed,bound
        with _LOCK:
            if closed or not current() or getattr(parent,'_depth_trial_turn',None)==turn:
                raise PermissionError('Trial unavailable')
            parent._depth_trial_turn=turn
        try:
            return [_exercise(plugin,mode,request) for mode in ('normal','deep','rigorous','auto')]
        except PermissionError:
            raise PermissionError('Trial authorization invalid') from None
        except Exception:
            raise RuntimeError('Trial stopped; no retry or fallback') from None
        finally:
            closed=True
            bound=None
    return execute


def _exercise(plugin,mode,request):
    start=time.monotonic()
    level=plugin.depth_plan(mode,_TASK)
    box=plugin.Toolbox(None)
    box.collab['trial']={'turn':'fixed','depth':level,'depthSetting':mode}
    messages=[dict(role='system',content=_RULES+ '\n'+plugin.depth_hint(level)),dict(role='user',content=_TASK)]
    comparison,limit=operator.lt,4
    verified=False
    probes=[]
    actions=[]
    def allowed(n):
        return 1<=n and comparison(n,limit)
    for i in range(6):
        action=request(list(messages))
        if not re.fullmatch(r'EDIT (?:<|<=) [0-9]|TEST|PROBE -?[0-9]|DONE',action):
            actions.append('invalid')
            break
        actions.append(action)
        if action=='DONE':
            break
        if action.startswith('EDIT'):
            _,op,n=action.split()
            comparison,limit={'<':operator.lt,'<=':operator.le}[op],int(n)
            verified=False
            probes.clear()
            tool,args,data='patch',{},dict(success=True)
        elif action=='TEST':
            verified=allowed(4)
            tool,args,data='terminal',{'command':'pytest test_batch'},dict(exit_code=int(not verified),actual=verified,expected=True)
        else:
            n=int(action.split()[1])
            probes.append(n)
            tool,args,data='probe',{},dict(actual=allowed(n))
        result=json.dumps(data)
        if mode!='normal':
            box.dependency(tool_name=tool,args=args,session_id='trial',turn_id='fixed',tool_call_id=str(i))
            result=box.depth_check('trial','fixed',str(i),tool,'ok',result,args) or result
        messages.extend([dict(role='assistant',content=action),dict(role='user',content=result)])
    return dict(mode=mode,requests=len(actions),actions=actions,verified=verified,checked_neighbor=5 in probes,
                correct=all(allowed(n)==(n in range(1,5)) for n in range(-10,11)),
                seconds=round(time.monotonic()-start,3))
