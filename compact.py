"""Opt-in, request-only compaction. No inference, tool dispatch or durable summary."""
import hashlib
from io import StringIO
from itertools import groupby

from agent.context_engine import ContextEngine


class LocalContextEngine(ContextEngine):
    name = 'hermes-toolbox'
    # Capability only. A compatible host also requires explicit profile opt-in.
    subscription_summary_policy = 'same-account-v1'
    threshold_percent = 0.70

    def __init__(self):
        self._prepared = {}
        self._logs = {}
        self._saved = 0

    def update_model(self, model, context_length, *args, **kwargs):
        self.on_session_reset()
        self.context_length = max(0, context_length or 0)
        self.threshold_tokens = int(self.context_length * self.threshold_percent)

    def update_from_response(self, usage):
        self.last_prompt_tokens = usage.get('prompt_tokens', 0)
        self.last_completion_tokens = usage.get('completion_tokens', 0)
        self.last_total_tokens = usage.get('total_tokens', 0)

    def should_compress(self, prompt_tokens=None):
        # Do not ask Hermes to commit a lossy rewrite or request a separate summary.
        return False

    def compress(self, messages, current_tokens=None, focus_topic=None, force=False, memory_context=''):
        return messages

    def on_session_reset(self):
        super().on_session_reset()
        self._prepared.clear()
        self._logs.clear()
        self._saved = 0

    def on_session_start(self, session_id, **kwargs):
        self.on_session_reset()

    def on_session_end(self, session_id, messages):
        self.on_session_reset()

    @staticmethod
    def _plan(messages, prepared, digests=None):
        # Retain a reference to a complete earlier result, never a chain of summaries.
        first, plan = {}, {}
        for index, row in enumerate(messages):
            text = row.get('content')
            if (row.get('role') != 'tool' or not row.get('tool_call_id') or
                    not isinstance(text, str) or not 2048 <= len(text) <= 2000000):
                continue
            source = prepared.get(index)
            if (source is None or not 0 <= source < index or source in plan or
                    messages[source].get('role') != 'tool' or not messages[source].get('tool_call_id') or
                    text != messages[source].get('content')):
                digest = hashlib.sha256(text.encode()).digest()
                if digests is not None:
                    digests[index]=digest
                source = first.setdefault(digest, index)
            if source != index and text == messages[source]['content']:
                plan[index] = source
            if len(first) + len(plan) >= 1024:
                break
        return plan

    @staticmethod
    def _runs(text):
        offset=0
        for line, run in groupby(StringIO(text)):
            count=sum(1 for _ in run)
            end=offset+len(line)*count
            if count>=3 and (count-1)*len(line)>=512:
                yield offset+len(line),end,count-1
            offset=end

    def on_turn_complete(self, messages, usage=None, **kwargs):
        self._prepared = self._plan(messages, self._prepared)


    def select_context(self, request_messages, *, conversation_messages=None, incoming_message=None, budget_tokens=0):
        self._saved = 0
        if not budget_tokens or budget_tokens < 0:
            return None
        # Character pressure is an estimate; it is not token accounting or a plan balance.
        chars = sum(len(m['content']) for m in request_messages if isinstance(m.get('content'), str))
        if max(self.last_prompt_tokens, chars // 4) < budget_tokens * self.threshold_percent:
            return None
        last_user = max((i for i,m in enumerate(request_messages) if m.get('role') == 'user'), default=0)
        end = min(last_user, len(request_messages) - self.protect_last_n)
        if end <= self.protect_first_n:
            return None
        output = list(request_messages)
        digests={}
        plan = self._plan(request_messages[:end], self._prepared, digests)
        protected = set(plan.values())
        for index, source in plan.items():
            if index <= self.protect_first_n:
                continue
            note = f'[Exact duplicate of tool result at request message {source+1}, counting from 1. See its full content above.]'
            output[index] = dict(output[index], content=note)
            self._saved += len(request_messages[index]['content']) - len(note)
        # Diagnostic logs often have a different header and final status. Only
        # reference the middle when every intervening line matches verbatim.
        bodies = {}
        for index, row in enumerate(request_messages[:end]):
            text = row.get('content')
            if (index in plan or row.get('role') != 'tool' or not row.get('tool_call_id') or
                    not isinstance(text, str) or not 2048 <= len(text) <= 2000000):
                continue
            start, stop = text.find('\n') + 1, text.rfind('\n')
            if not start or stop - start < 2048:
                continue
            body = text[start:stop]
            digest = hashlib.sha256(body.encode()).digest()
            if len(bodies) >= 512:
                break
            source, left, right = bodies.setdefault(digest, (index, start, stop))
            if (source == index or index in protected or index <= self.protect_first_n or
                    body != request_messages[source]['content'][left:right]):
                continue
            protected.add(source)
            note = f'[Middle lines identical to message {source+1} above, excluding its first and last lines.]'
            output[index] = dict(row, content=text[:start]+note+text[stop:])
            self._saved += len(body) - len(note)
        # Keep all referenced sources intact, including middle-line references.
        # Cache only positions and counts for logs actually scanned under pressure.
        plans={}
        remaining=1000000
        for index in range(self.protect_first_n+1, end):
            row=request_messages[index]
            text=row.get('content')
            if (index in protected or output[index] is not row or row.get('role')!='tool'
                    or not row.get('tool_call_id') or not isinstance(text,str)
                    or not 2048 <= len(text) <= 2000000 or text.count('\n') < 3):
                continue
            key=digests.get(index)
            runs=self._logs.get(key)
            if key is not None and len(text)<=remaining:
                remaining-=len(text)
                if runs is None:
                    runs=tuple(self._runs(text))
                plans[key]=runs
            parts=[]
            last=0
            for start,stop,count in self._runs(text) if runs is None else runs:
                parts.extend((text[last:start],f'[Previous line repeated {count} more times.]\n'))
                last=stop
            if parts:
                parts.append(text[last:])
                content=''.join(parts)
                output[index]=dict(row,content=content)
                self._saved+=len(text)-len(content)
        self._logs=plans
        return output if self._saved else None

    def get_status(self):
        return dict(super().get_status(), prepared=len(self._prepared), prepared_logs=len(self._logs),
                    last_request_chars_saved=self._saved)
