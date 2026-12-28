"""Offline CPU OCR, single-shot CLI and private stdin/stdout model session."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import queue
import shutil
import sys
import threading
import time

PROMPTS = {
    'document': 'Read the page in order and transcribe its body as Markdown. Express tables in OTSL and formulas in LaTeX. Exclude headers and footers.',
    'text': 'Extract the text in the image.',
    'formula': 'Identify the formula in the image and represent it using LATEX format.',
}


class Cancelled(Exception):
    pass


def model_cpu_dtype(torch, model_path):
    """Use the model's native BF16 only on the tested accelerated CPU path."""
    capabilities = getattr(getattr(torch, 'cpu', None), 'get_capabilities', None)
    if (capabilities is None or not capabilities().get('avx512_bf16')
            or not torch.backends.mkldnn.is_available() or not torch.backends.mkldnn.enabled):
        return torch.float32
    try:
        with (model_path / 'config.json').open(encoding='utf-8') as config_file:
            config = json.load(config_file)
    except (OSError, ValueError, RecursionError):
        return torch.float32
    if (isinstance(config, dict) and config.get('model_type') == 'qwen3_5'
            and config.get('dtype', config.get('torch_dtype')) == 'bfloat16'):
        return torch.bfloat16
    return torch.float32


def command_lines():
    """Poll before reading: Windows CRT stdin locks can deadlock numpy import.

    A blocking _read on stdin while NumPy loads its DLL can hold a CRT handle
    lock needed by extension initialization. PeekNamedPipe avoids entering that
    blocking read, while preserving EOF supervision throughout model loading.
    """
    descriptor = sys.stdin.fileno()
    buffer = bytearray()
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        import msvcrt
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.PeekNamedPipe.argtypes = (wintypes.HANDLE, wintypes.LPVOID, wintypes.DWORD,
            wintypes.LPVOID, ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID)
        kernel.PeekNamedPipe.restype = wintypes.BOOL
        handle = msvcrt.get_osfhandle(descriptor)
    else:
        import select
    while True:
        if os.name == 'nt':
            available = wintypes.DWORD()
            if not kernel.PeekNamedPipe(handle, None, 0, None, ctypes.byref(available), None):
                return
            if not available.value:
                time.sleep(.02)
                continue
            count = min(available.value, 4096)
        else:
            if not select.select([descriptor], [], [], .05)[0]:
                continue
            count = 4096
        data = os.read(descriptor, count)
        if not data:
            return
        buffer.extend(data)
        while b'\n' in buffer:
            index = buffer.index(b'\n') + 1
            if index > 16384:
                return
            yield bytes(buffer[:index])
            del buffer[:index]
        if len(buffer) > 16384:
            return


class ModelRuntime:
    def __init__(self, model_path, threads):
        started = time.perf_counter()
        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor
        torch.set_num_threads(threads)
        torch.set_num_interop_threads(1)
        self.torch, self.threads = torch, threads
        self.processor = AutoProcessor.from_pretrained(model_path, local_files_only=True, trust_remote_code=False)
        self.dtype = model_cpu_dtype(torch, model_path)
        self.model = AutoModelForImageTextToText.from_pretrained(
            model_path, dtype=self.dtype, local_files_only=True, trust_remote_code=False).to('cpu').eval()
        self.load_seconds = time.perf_counter() - started

    def recognize(self, image_path, task, max_tokens, cancelled):
        from PIL import Image
        from transformers import StoppingCriteria, StoppingCriteriaList
        started = time.perf_counter()
        if cancelled.is_set():
            raise Cancelled()
        if task not in PROMPTS or type(max_tokens) is not int or not 1 <= max_tokens <= 8192:
            raise ValueError('Invalid OCR task or output-token limit')
        with Image.open(image_path) as image:
            width, height = image.size
            if not width or not height or width * height > 16_777_216 or max(width, height) > 8192:
                raise ValueError('Image exceeds the configured pixel budget')
        messages = [{'role': 'user', 'content': [
            {'type': 'image', 'url': str(image_path)}, {'type': 'text', 'text': PROMPTS[task]}]}]
        inputs = self.processor.apply_chat_template(messages, tokenize=True, add_generation_prompt=True,
            return_dict=True, return_tensors='pt', enable_thinking=False).to('cpu')
        if cancelled.is_set():
            raise Cancelled()
        class StopOnCancel(StoppingCriteria):
            def __call__(self, input_ids, scores, **kwargs):
                return cancelled.is_set()
        with self.torch.inference_mode():
            generated = self.model.generate(**inputs, max_new_tokens=max_tokens, do_sample=False,
                stopping_criteria=StoppingCriteriaList([StopOnCancel()]))
        if cancelled.is_set():
            raise Cancelled()
        tokens = generated[:, inputs['input_ids'].shape[1]:]
        text = self.processor.batch_decode(tokens, skip_special_tokens=True)[0]
        if not text.strip():
            raise ValueError('The model returned no recognized text')
        eos = self.model.generation_config.eos_token_id
        eos = eos if isinstance(eos, list) else [eos]
        truncated = tokens.shape[1] >= max_tokens and int(tokens[0, -1]) not in eos
        return {'provider': 'xiaomi_local', 'model': 'xiaomi-research/Xiaomi-OCR-0', 'task': task,
                'text': text, 'format': {'document':'markdown', 'formula':'latex', 'text':'text'}[task],
                'lines': [], 'has_coordinates': False, 'image_width': width, 'image_height': height,
                'device': 'cpu', 'threads': self.threads, 'precision': str(self.dtype), 'truncated': truncated,
                'input_tokens': int(inputs['input_ids'].shape[1]), 'output_tokens': int(tokens.shape[1]),
                'load_seconds': self.load_seconds, 'inference_seconds': time.perf_counter()-started,
                'elapsed_seconds': time.perf_counter()-started, 'worker_pid': os.getpid()}


def _session_error(error):
    if isinstance(error, MemoryError) or type(error).__name__ == 'OutOfMemoryError':
        return f'{type(error).__name__}: OCR 内存不足。'
    return str(error)[:2500] or type(error).__name__


def serve(model_path, threads, session_dir, runtime_factory=ModelRuntime):
    """EOF watcher runs before model import/load, even during blocked inference.

    Parent owns session_dir. EOF (including abrupt parent death) removes only
    this private directory and exits immediately; it never leaves a model alive.
    All Python and native fd-1 model diagnostics are redirected to stderr.
    """
    protocol = os.fdopen(os.dup(sys.stdout.fileno()), 'w', encoding='utf-8', buffering=1)
    os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
    sys.stdout = sys.stderr
    commands = queue.Queue(maxsize=8)
    lock = threading.Lock()
    active = [None, None]
    cancelled_ids = set()

    def send(message):
        encoded = json.dumps(message, ensure_ascii=False)
        if len(encoded.encode('utf-8')) > 4 * 1024 * 1024 - 1:
            encoded = json.dumps({'type':'result', 'id':message.get('id'), 'error':'OCR result exceeds IPC budget'})
        protocol.write(encoded + '\n')
        protocol.flush()

    def orphan_exit():
        shutil.rmtree(session_dir, ignore_errors=True)
        os._exit(0)

    def read_commands():
        try:
            for line in command_lines():
                message = json.loads(line)
                if not isinstance(message, dict):
                    break
                rid = message.get('id')
                if not isinstance(rid, str) or not rid or len(rid) > 128:
                    break
                if message.get('op') == 'cancel':
                    with lock:
                        if active[0] == rid:
                            active[1].set()
                        elif len(cancelled_ids) < 8:
                            cancelled_ids.add(rid)
                elif message.get('op') == 'recognize':
                    commands.put_nowait(message)
                else:
                    break
        except (ValueError, OSError, queue.Full):
            pass
        finally:
            orphan_exit()

    threading.Thread(target=read_commands, daemon=True, name='OCR parent watchdog').start()
    try:
        runtime = runtime_factory(model_path, threads)
        send({'type':'ready', 'pid':os.getpid()})
        while True:
            command = commands.get()
            rid = command['id']
            cancel = threading.Event()
            with lock:
                active[:] = [rid, cancel]
                if rid in cancelled_ids:
                    cancel.set()
                    cancelled_ids.discard(rid)
            try:
                image = Path(command['image']).resolve(strict=True)
                if image.parent != session_dir or image.suffix.lower() != '.png':
                    raise ValueError('Image must belong to this private session')
                result = runtime.recognize(image, command['task'], command['max_tokens'], cancel)
                reply = {'type':'result', 'id':rid, 'result':result}
            except Cancelled:
                reply = {'type':'result', 'id':rid, 'cancelled':True}
            except Exception as error:
                reply = {'type':'result', 'id':rid, 'error':_session_error(error)}
            finally:
                with lock:
                    active[:] = [None, None]
                    cancelled_ids.discard(rid)
            send(reply)
    except Exception as error:
        send({'type':'fatal', 'error':_session_error(error)})
        return 1
    finally:
        try:
            protocol.close()
        finally:
            # A parent can exit before the polling watcher finishes initializing.
            # Broken stdout then ends the main thread first; clean that path too.
            shutil.rmtree(session_dir, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--image')
    parser.add_argument('--model', required=True)
    parser.add_argument('--output')
    parser.add_argument('--session', action='store_true')
    parser.add_argument('--session-dir')
    parser.add_argument('--task', choices=tuple(PROMPTS), default='document')
    parser.add_argument('--threads', type=int, default=4)
    parser.add_argument('--max-tokens', type=int, default=4096)
    args = parser.parse_args()
    for key in ('HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE', 'HF_HUB_DISABLE_TELEMETRY'):
        os.environ[key] = '1'
    os.environ['CUDA_VISIBLE_DEVICES'] = '-1'
    os.environ['TOKENIZERS_PARALLELISM'] = 'false'
    if not 1 <= args.threads <= 6 or not 1 <= args.max_tokens <= 8192:
        parser.error('Invalid CPU thread or output-token limit')
    model_path = Path(args.model).resolve()
    if not model_path.is_dir() or not (model_path / 'config.json').is_file():
        parser.error('A complete local model directory is required')
    if args.session:
        if not args.session_dir:
            parser.error('--session-dir is required')
        directory = Path(args.session_dir).resolve(strict=True)
        if not directory.is_dir() or not directory.name.startswith('paperdesk-session-'):
            parser.error('A private session directory is required')
        return serve(model_path, args.threads, directory)
    if not args.image or not args.output:
        parser.error('--image and --output are required for single-shot mode')
    try:
        started = time.perf_counter()
        runtime = ModelRuntime(model_path, args.threads)
        result = runtime.recognize(Path(args.image).resolve(strict=True), args.task, args.max_tokens,
                                   threading.Event())
        result['elapsed_seconds'] = time.perf_counter() - started
        Path(args.output).write_text(json.dumps(result, ensure_ascii=False), encoding='utf-8')
        return 0
    except Exception as error:
        Path(args.output).write_text(json.dumps({'error': str(error)[:2500]}, ensure_ascii=False), encoding='utf-8')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
