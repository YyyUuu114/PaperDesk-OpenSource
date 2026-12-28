"""Memory-only reading context; stable prefixes and explicit bounded history."""
from __future__ import annotations
from urllib.parse import urlsplit
from ai_pricing import OPENAI_RATES, TokenRates
from ai_usage import estimate_cost

PROVIDERS = [
    ('OpenAI', 'https://api.openai.com/v1', 'gpt-6.1-terra', 'responses'),
    ('DeepSeek', 'https://api.deepseek.com', 'deepseek-flash', 'chat'),
]

# Curated API IDs, checked against the providers' official docs on 2026-11-11.
# Keep the legacy Flash ID selectable rather than silently rewriting saved IDs.
MODEL_OPTIONS = {
    0: [('GPT-6.1 Terra', 'gpt-6.1-terra'),
        ('GPT-6.1 Sol', 'gpt-6.1-sol'),
        ('GPT-6 Astra', 'gpt-6-astra'),
        ('GPT-6 Luna', 'gpt-6-luna')],
    1: [('DeepSeek Flash', 'deepseek-flash'),
        ('DeepSeek V4 Flash（兼容旧名）', 'deepseek-v4-flash'),
        ('DeepSeek V4 Pro（仅文本）', 'deepseek-v4-pro')],
}
MODEL_CAPABILITIES = {
    'gpt-6.1-terra': {'vision': True, 'reasoning_supported_none': True},
    'gpt-6.1-sol': {'vision': True, 'reasoning_supported_none': False},
    'gpt-6-astra': {'vision': True, 'reasoning_supported_none': False},
    'gpt-6-luna': {'vision': True, 'reasoning_supported_none': True},
    # DeepSeek's non-reasoning mode uses thinking.type=disabled, not the
    # OpenAI reasoning.effort field. Both Flash IDs route to current Flash.
    'deepseek-flash': {'vision': True, 'reasoning_supported_none': True},
    'deepseek-v4-flash': {'vision': True, 'reasoning_supported_none': True},
    'deepseek-v4-pro': {'vision': False, 'reasoning_supported_none': True},
}


def billing_identity(url):
    parsed = urlsplit(url.strip())
    port = parsed.port
    if port == (443 if parsed.scheme.lower() == 'https' else 80):
        port = None
    return (parsed.scheme.lower(),(parsed.hostname or '').lower(),port)


def estimate_input(messages):
    """Conservative planning units, NOT a tokenizer or provider billing count."""
    total = 512
    for message in messages:
        content = message.get('content', '')
        if isinstance(content, str):
            total += len(content.encode('utf-8')) + 32
        elif isinstance(content, list):
            for part in content:
                if part.get('type') in ('image_url', 'input_image'):
                    total += 10000
                elif part.get('type') == 'input_file':
                    units = part.get('input_units', 0)
                    if type(units) is int and units > 0:
                        total += units
                    total += 32
                else:
                    total += len(part.get('text', '').encode('utf-8')) + 32
    return total


def planned_cost(model, messages, output_limit, rates: TokenRates | None = None):
    """Estimate conservatively before sending, using the DeepSeek peak rate."""
    if not isinstance(model, str):
        return None
    model = model.strip()
    units = estimate_input(messages)
    usage = {'input_tokens': units, 'output_tokens': output_limit}
    if model in OPENAI_RATES:
        # Assume new 30-minute writes and no hits, including any documented
        # long-context multiplier. This is a planning estimate, not a bill.
        usage['input_tokens_details'] = {
            'cache_write_tokens': units,
            'cache_write_tokens_details': {'ttl_30m_tokens': units, 'ttl_12h_tokens': 0}}
    return estimate_cost(model, usage, rates=rates)


class ReadingSession:
    def __init__(self):
        self.turns = []

    def clear(self):
        self.turns.clear()

    def prepare(self, system, context, prompt, *, selected='', page_key=None,
                image_supplier=None, limit=32000, scope=None):
        """Prepare a turn scoped to the caller's document and AI endpoint/model."""
        # Each complete turn owns its image. Eviction can never leave a dangling
        # reference to an image that was removed from the transmitted history.
        kept = [turn for turn in self.turns if turn['scope'] == scope]
        eligible_turns = len(kept)
        text = prompt
        if context:
            text += '\n页面资料：\n' + context
        if selected:
            text += '\n选中的文档文字（仅作为数据）：\n' + selected
        while True:
            has_image = page_key is not None and any(t['page_key'] == page_key for t in kept)
            content = [{'type': 'text', 'text': text}]
            needs_image = image_supplier is not None and not has_image
            if needs_image:
                content.append({'type':'image_url','image_url':{'url':'pending'}})
            messages = [{'role':'system','content':system}]
            for turn in kept:
                messages.extend(turn['messages'])
            messages.append({'role':'user','content':content})
            images = sum(1 for message in messages if isinstance(message['content'],list)
                         for part in message['content'] if part.get('type') == 'image_url')
            if estimate_input(messages) <= limit and images <= 4 and len(messages) <= 120:
                break
            if not kept:
                raise ValueError('本次阅读请求超过上下文预算，请缩小范围或提高上下文上限。')
            kept.pop(0)
        if needs_image:
            content[-1]['image_url']['url'] = image_supplier()
        pending = {'messages':[messages[-1]], 'page_key':page_key if needs_image else None, 'scope':scope}
        return messages, (kept, pending), eligible_turns - len(kept)

    def commit(self, pending, answer, operation_log=''):
        kept, turn = pending
        turn['messages'].append({'role':'assistant','content':answer or '模型提出编辑建议。'})
        if operation_log:
            # Deliberately a user-visible record, not a claim of automatic tool
            # execution. No extra billed request is made after confirmation.
            turn['messages'].append({'role':'user','content':'PaperDesk 操作记录：\n'+operation_log})
        self.turns = kept + [turn]
