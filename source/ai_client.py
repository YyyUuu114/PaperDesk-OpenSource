"""Optional OpenAI-compatible API client; no credentials are persisted.

This module only returns model messages and proposed tool calls. It deliberately
does not execute PDF editing operations. The UI must validate all arguments and
request user confirmation before applying an operation.
"""
from __future__ import annotations

import json
import ipaddress
import math
import urllib.error
import urllib.parse
import urllib.request
from agent_context import (MAX_CONTEXT, MAX_PDF_BYTES, PDF_FILENAME, PDF_PREFIX, PENDING_IMAGE,
                           PENDING_PDF, TEXT_PLACEHOLDERS, normalize_pdf_tool_action)
from ai_session import MODEL_CAPABILITIES
from ai_usage import OPENAI_RATES


class AIError(RuntimeError):
    def __init__(self, message, *, usage_unknown=False):
        super().__init__(message)
        self.usage_unknown = usage_unknown


def _unique_arguments(pairs):
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError('Duplicate function argument')
    return values


def pdf_tool_result(result, context):
    """Strip transport calls and carry at most one validated, inert PDF proposal."""
    result = dict(result)
    calls = result.pop('tool_calls', None)
    result.pop('edit_action', None)
    result.pop('edit_action_invalid', None)
    if context is None or not calls:
        return result
    try:
        if (result.get('status') != 'completed' or result.get('role') != 'assistant'
                or not isinstance(calls, list) or len(calls) != 1
                or not isinstance(calls[0], dict) or calls[0].get('type') != 'function'):
            raise ValueError
        call = calls[0]
        call_id = call.get('id')
        if not isinstance(call_id, str) or not 1 <= len(call_id) <= 200:
            raise ValueError
        func = call['function']
        raw = func['arguments']
        if not isinstance(raw, str) or len(raw) > 192_000:
            raise ValueError
        args = json.loads(raw, object_pairs_hook=_unique_arguments)
        if not isinstance(args, dict) or 'op' in args:
            raise ValueError
        result['edit_action'] = normalize_pdf_tool_action({'op': func['name'], **args}, context)
    except (ValueError, TypeError, KeyError, RecursionError):
        result['edit_action_invalid'] = True
    return result


def _tool(name, description, properties, required):
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": properties,
                       "required": required, "additionalProperties": False}}}


_PAGE = {"type": "integer", "minimum": 1, "description": "PDF 页码，从 1 开始"}
_PAGES = {"type": "array", "items": _PAGE, "minItems": 1, "uniqueItems": True}
_RECT = {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4,
         "description": "未旋转 PDF 页面坐标 [x0,y0,x1,y1]，单位 point；左上为原点"}

TOOL_SCHEMAS = [
    _tool("add_text", "在给定页矩形内添加文字。必须由用户确认后执行。", {
        "page": _PAGE, "rect": _RECT, "text": {"type": "string"},
        "font_size": {"type": "number", "minimum": 6, "maximum": 144}},
        ["page", "rect", "text", "font_size"]),
    _tool("highlight", "在给定页矩形上添加黄色荧光笔批注。", {
        "page": _PAGE, "rect": _RECT}, ["page", "rect"]),
    _tool("add_note", "在给定页坐标添加便笺批注。", {
        "page": _PAGE, "x": {"type": "number"}, "y": {"type": "number"},
        "text": {"type": "string"}}, ["page", "x", "y", "text"]),
    _tool("rotate_pages", "旋转指定页面；角度为顺时针 90/180/270 度。", {
        "pages": _PAGES, "degrees": {"type": "integer", "enum": [90, 180, 270]}},
        ["pages", "degrees"]),
    _tool("delete_pages", "删除指定页面；必须保留至少一页。", {
        "pages": _PAGES}, ["pages"]),
]


MAX_REQUEST_BYTES = 24 * 1024 * 1024
MAX_RESPONSE_BYTES = 12 * 1024 * 1024
MAX_MESSAGES = 128
MAX_INPUT_TEXT_CHARS = 200_000
MAX_IMAGES = 4
MAX_OUTPUT_TOKENS = 128_000


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        # urllib otherwise follows some redirects, potentially forwarding an
        # Authorization header or the user's document to a different endpoint.
        return None


def _endpoint(base_url, suffix):
    if not isinstance(base_url, str):
        raise AIError("API 地址格式不正确。")
    endpoint = base_url.strip().rstrip('/')
    if any(ord(char) < 32 or ord(char) == 127 for char in endpoint):
        raise AIError("API 地址包含无效字符。")
    try:
        parsed = urllib.parse.urlsplit(endpoint)
        host = parsed.hostname
        port = parsed.port
    except ValueError:
        raise AIError("API 地址格式不正确。") from None
    if parsed.scheme not in ('http', 'https') or not host or port == 0:
        raise AIError("API 地址必须是有效的 HTTPS 或本机 HTTP 地址。")
    if '@' in parsed.netloc or '?' in endpoint or '#' in endpoint:
        raise AIError("API 地址不能包含账号密码、查询参数或片段。")
    local = host.lower() == 'localhost'
    if not local:
        try:
            address = ipaddress.ip_address(host)
            local = address.is_loopback or bool(getattr(address, 'ipv4_mapped', None)
                                                and address.ipv4_mapped.is_loopback)
        except ValueError:
            local = False
    if parsed.scheme == 'http' and not local:
        raise AIError("远程 API 必须使用 HTTPS；HTTP 仅允许 localhost 或回环 IP。")
    path = parsed.path.rstrip('/')
    for existing in ('/chat/completions', '/responses'):
        if path.endswith(existing):
            path = path[:-len(existing)]
            break
    return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, path + suffix, '', '')), local


def _model_name(model):
    if not isinstance(model, str) or not model.strip() or len(model.strip()) > 200:
        raise AIError("请填写有效的模型名称。")
    return model.strip()


def _key(api_key):
    if api_key is None:
        return ''
    if not isinstance(api_key, str):
        raise AIError("API Key 格式不正确。")
    key = api_key.strip()
    if len(key) > 8192 or not key.isascii() or any(ord(char) < 33 or ord(char) == 127 for char in key):
        raise AIError("API Key 包含无效字符。")
    return key


def _check_pdf(part, *, allow_pending):
    if set(part) - {'type', 'filename', 'file_data', 'detail', 'input_units'} or part.get('filename') != PDF_FILENAME:
        raise AIError('PDF 附件格式无效。')
    data = part.get('file_data')
    if allow_pending and data == PENDING_PDF:
        return
    if (not isinstance(data, str) or not data.startswith(PDF_PREFIX + 'JVBERi0')
            or len(data) - len(PDF_PREFIX) > 4 * ((MAX_PDF_BYTES + 2) // 3)
            or part.get('detail') not in ('low', 'high') or type(part.get('input_units')) is not int
            or not 1 <= part['input_units'] <= MAX_CONTEXT):
        raise AIError('PDF 附件无效或超过限制。')


def context_stats(messages, *, allow_pending=True):
    """Count visible context without guessing tokenization or silently trimming."""
    if not isinstance(messages, list) or not messages or len(messages) > MAX_MESSAGES:
        raise AIError(f"对话需包含 1–{MAX_MESSAGES} 条消息；请清理较早历史。")
    text_chars, images, files = 0, 0, 0
    for message in messages:
        if not isinstance(message, dict) or message.get('role') not in ('system', 'developer', 'user', 'assistant', 'tool'):
            raise AIError("对话消息格式不正确。")
        content = message.get('content')
        if content is None:
            content = ''
        if isinstance(content, str):
            text_chars += len(content)
        elif isinstance(content, list):
            for part in content:
                if not isinstance(part, dict):
                    raise AIError("对话内容格式不正确。")
                if part.get('type') in ('text', 'input_text', 'output_text'):
                    if not isinstance(part.get('text'), str):
                        raise AIError("文字内容格式不正确。")
                    if not allow_pending and part['text'] in TEXT_PLACEHOLDERS:
                        raise AIError('资料准备尚未完成。')
                    text_chars += len(part['text'])
                elif part.get('type') in ('image_url', 'input_image'):
                    image = part.get('image_url')
                    url = image.get('url') if isinstance(image, dict) else image
                    if not isinstance(url, str) or not url or (not allow_pending and url == PENDING_IMAGE):
                        raise AIError('图片上下文缺少有效地址。')
                    images += 1
                elif part.get('type') == 'input_file' and message['role'] == 'user':
                    _check_pdf(part, allow_pending=allow_pending)
                    files += 1
                else:
                    raise AIError('阅读资料的格式不受支持。')
        else:
            raise AIError("对话内容格式不正确。")
        for tool in message.get('tool_calls') or []:
            if not isinstance(tool, dict) or not isinstance(tool.get('function'), dict):
                raise AIError("工具历史格式不正确。")
            arguments = tool['function'].get('arguments', '')
            text_chars += len(arguments) if isinstance(arguments, str) else len(json.dumps(arguments))
    if text_chars > MAX_INPUT_TEXT_CHARS:
        raise AIError(f"上下文超过 {MAX_INPUT_TEXT_CHARS:,} 字符；请缩小范围或清理历史。")
    if images > MAX_IMAGES:
        raise AIError(f"单次请求最多包含 {MAX_IMAGES} 张图片；请清理较早图片。")
    if files > 1:
        raise AIError('单次请求最多发送一份 PDF。')
    return {'message_count': len(messages), 'text_chars': text_chars, 'image_count': images, 'file_count': files}


def _post(base_url, api_key, suffix, payload, timeout):
    endpoint, local = _endpoint(base_url, suffix)
    key = _key(api_key)
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or not 0 < timeout <= 600:
        raise AIError("请求超时需大于 0 且不超过 600 秒。")
    try:
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode('utf-8')
    except (ValueError, TypeError, OverflowError):
        raise AIError("API 请求内容无法编码。") from None
    if len(body) > MAX_REQUEST_BYTES:
        raise AIError("请求内容过大；请缩小截图或减少上下文。")
    headers = {'Content-Type': 'application/json', 'Accept': 'application/json'}
    if key:
        headers['Authorization'] = 'Bearer ' + key
    try:
        request = urllib.request.Request(endpoint, data=body, headers=headers, method='POST')
        # Local OCR must stay local even when a system HTTP proxy is configured.
        proxy = urllib.request.ProxyHandler({}) if local else urllib.request.ProxyHandler()
        opener = urllib.request.build_opener(proxy, _NoRedirect())
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise AIError("API 返回内容过大。",usage_unknown=True)
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise AIError("模型服务返回错误或不兼容的响应。",usage_unknown=True)
        return data
    except urllib.error.HTTPError as error:
        code = error.code
        error.close()
        if 300 <= code < 400:
            raise AIError(f"API 返回重定向（HTTP {code}）；请直接填写最终可信地址。") from None
        # Never echo response bodies, Location headers, exception strings, keys
        # (raw or stripped), or document snippets in user-facing errors.
        raise AIError(f"API 请求失败（HTTP {code}）；请检查配置、额度或服务状态。",usage_unknown=code>=500) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise AIError("无法连接模型 API 或请求超时；请检查地址、网络及服务状态。",usage_unknown=True) from None
    except (ValueError, KeyError, IndexError, TypeError):
        raise AIError("API 返回格式不兼容或请求格式无效。",usage_unknown=True) from None


def _model_context(model, messages):
    stats = context_stats(messages, allow_pending=False)
    if (stats['image_count'] or stats['file_count']) and MODEL_CAPABILITIES.get(model, {}).get('vision') is False:
        raise AIError('此模型仅支持文本。请选择支持图片的模型，或发送全文 Markdown。')
    return stats


def chat(base_url: str, api_key: str, model: str, messages: list,
         tools: list | None = None, timeout: int = 80, *, extra_payload=None) -> dict:
    """One Chat Completions request; no redirects, retries or automatic tools."""
    model = _model_name(model)
    if _model_context(model, messages)['file_count']:
        raise AIError('当前服务可发送全文 Markdown，发送整份 PDF 请选用支持 PDF 的 OpenAI 模型。')
    if tools and model in ('gpt-6.1-terra', 'gpt-6.1-sol'):
        raise AIError(f"{model} 的工具调用需使用 Responses API。")
    payload = {'model': model, 'messages': messages, 'stream': False}
    if tools:
        payload.update(tools=tools, tool_choice='auto')
    if extra_payload is not None:
        allowed = {'temperature', 'max_tokens', 'chat_template_kwargs', 'thinking', 'reasoning_effort'}
        if not isinstance(extra_payload, dict) or set(extra_payload) - allowed:
            raise AIError("附加模型参数不受支持。")
        if 'max_tokens' in extra_payload:
            _output_limit(extra_payload['max_tokens'])
        if 'temperature' in extra_payload:
            value = extra_payload['temperature']
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 2:
                raise AIError("temperature 必须在 0–2 之间。")
        for name in ('chat_template_kwargs', 'thinking'):
            if name in extra_payload and not isinstance(extra_payload[name], dict):
                raise AIError("附加模型参数格式不正确。")
        if 'reasoning_effort' in extra_payload and not isinstance(extra_payload['reasoning_effort'], str):
            raise AIError("reasoning_effort 格式不正确。")
        payload.update(extra_payload)
    data = _post(base_url, api_key, '/chat/completions', payload, timeout)
    if data.get('error'):
        raise AIError("模型服务返回错误或不兼容的响应。",usage_unknown=True)
    try:
        choice = data['choices'][0]
        message = dict(choice['message'])
        if not isinstance(message.get('content'), (str, list, type(None))):
            raise ValueError
        if not tools and message.get('tool_calls') and not isinstance(message['tool_calls'], list):
            raise ValueError
        message.update(usage=data.get('usage'), model=data.get('model', model),
                       status=data.get('status') or ('incomplete' if choice.get('finish_reason') == 'length' else 'completed'),
                       service_tier=data.get('service_tier', 'default'))
        return message
    except (ValueError, KeyError, IndexError, TypeError):
        raise AIError("API 返回格式不兼容；需要支持 chat/completions 的服务。",usage_unknown=True) from None


def _output_limit(value):
    if type(value) is not int or not 1 <= value <= MAX_OUTPUT_TOKENS:
        raise AIError(f"最大输出长度需为 1–{MAX_OUTPUT_TOKENS:,} 个 token。")


def _responses_input(messages):
    items = []
    for message in messages:
        role = message['role']
        if role == 'tool':
            if not isinstance(message.get('tool_call_id'), str):
                raise AIError("工具结果缺少调用标识。")
            items.append({'type': 'function_call_output', 'call_id': message['tool_call_id'],
                          'output': message.get('content') or ''})
            continue
        content = message.get('content') or ''
        parts = [{'type': 'text', 'text': content}] if isinstance(content, str) else content
        converted = []
        for part in parts:
            if part['type'] in ('text', 'input_text', 'output_text'):
                converted.append({'type': 'input_text', 'text': part['text']})
            elif part['type'] == 'input_file':
                converted.append({key: part[key] for key in ('type', 'filename', 'file_data', 'detail')})
            else:
                image = part.get('image_url')
                url = image.get('url') if isinstance(image, dict) else image
                if not isinstance(url, str) or not url:
                    raise AIError("图片上下文缺少有效地址。")
                block = {'type': 'input_image', 'image_url': url}
                detail = image.get('detail') if isinstance(image, dict) else part.get('detail')
                if detail is not None:
                    if detail not in ('auto', 'low', 'high', 'original'):
                        raise AIError("图片精度设置无效。")
                    block['detail'] = detail
                converted.append(block)
        if converted and (content or not message.get('tool_calls')):
            items.append({'role': role, 'content': converted})
        for call in message.get('tool_calls') or []:
            function = call['function']
            arguments = function.get('arguments', '{}')
            if not isinstance(arguments, str):
                arguments = json.dumps(arguments, ensure_ascii=False)
            if not isinstance(call.get('id'), str) or not isinstance(function.get('name'), str):
                raise AIError("工具调用历史格式不正确。")
            items.append({'type': 'function_call', 'call_id': call['id'],
                          'name': function['name'], 'arguments': arguments})
    return items


def respond(base_url, key, model, messages, tools=None, *, max_output_tokens=2048,
            reasoning='low', cache_mode='implicit', timeout=120):
    """Return Chat-shaped content/tool_calls plus provider usage and status."""
    model = _model_name(model)
    _model_context(model, messages)
    _output_limit(max_output_tokens)
    payload = {'model': model, 'input': _responses_input(messages), 'store': False,
               'stream': False, 'max_output_tokens': max_output_tokens, 'service_tier': 'default'}
    if model in OPENAI_RATES:
        if reasoning not in ('none', 'low', 'medium', 'high', 'xhigh', 'max'):
            raise AIError("此模型的推理强度设置无效。")
        if cache_mode not in ('implicit', 'explicit'):
            raise AIError("缓存模式需为 implicit 或 explicit。")
        if reasoning == 'none' and not MODEL_CAPABILITIES[model]['reasoning_supported_none']:
            reasoning = 'low'
        payload['reasoning'] = {'effort': reasoning}
        payload['prompt_cache_options'] = {'mode': cache_mode, 'ttl': '30m'}
    if tools:
        flattened = []
        for tool in tools:
            if not isinstance(tool, dict) or tool.get('type') != 'function':
                raise AIError("当前阅读助手仅接受函数工具定义。")
            function = tool.get('function', tool)
            if not isinstance(function, dict) or not isinstance(function.get('name'), str):
                raise AIError("函数工具定义格式不正确。")
            flattened.append({'type': 'function', 'name': function['name'],
                              'description': function.get('description', ''),
                              'parameters': function.get('parameters', {'type': 'object', 'properties': {}}),
                              'strict': False})
        payload.update(tools=flattened, tool_choice='auto', parallel_tool_calls=False)
    data = _post(base_url, key, '/responses', payload, timeout)
    if data.get('error') and data.get('status') not in ('failed', 'cancelled', 'incomplete'):
        raise AIError("模型服务返回错误或不兼容的响应。",usage_unknown=True)
    try:
        output = data.get('output', [])
        if not isinstance(output, list):
            raise ValueError
        texts, calls = [], []
        for item in output:
            if item.get('type') == 'message':
                for part in item.get('content', []):
                    if part.get('type') == 'output_text':
                        texts.append(part['text'])
                    elif part.get('type') == 'refusal':
                        texts.append(part.get('refusal', ''))
            elif item.get('type') == 'function_call':
                calls.append({'id': item.get('call_id') or item.get('id'), 'type': 'function',
                              'function': {'name': item.get('name'), 'arguments': item.get('arguments')}})
        return {'role': 'assistant', 'content': '\n'.join(texts), 'tool_calls': calls,
                'usage': data.get('usage'), 'model': data.get('model', model),
                'status': data.get('status', 'completed'), 'service_tier': data.get('service_tier', 'default')}
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        raise AIError("API 返回格式不兼容；需要支持 Responses 的服务。",usage_unknown=True) from None
