"""Talks to a model that answers in the chat format most servers share.

Two rules are kept here and nowhere else:
* requests go to this computer only, unless another address is allowed on purpose;
* a request to another address needs a limit in dollars, and nothing is sent once the limit could be passed.
"""
import json
import os
import secrets
import socket
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

LOOPBACK = {"127.0.0.1", "localhost", "::1"}


class Refused(Exception):
    """The tool itself refused to send a request."""


class LimitReached(Refused):
    """The next request could pass the limit in dollars."""


class Transport(Exception):
    """The connection failed; there is no answer to grade."""


def is_this_computer(url):
    parts = urllib.parse.urlsplit(url)
    return parts.scheme in ("http", "https") and (parts.hostname or "").lower() in LOOPBACK


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Limit:
    """Money that may be spent. Prices are dollars for a million tokens or dollars for an hour."""

    def __init__(self, max_usd, usd_in=None, usd_out=None, usd_hour=None):
        self.max_usd = max_usd
        self.usd_in = usd_in
        self.usd_out = usd_out
        self.usd_hour = usd_hour
        self.spent = 0.0
        self.started = time.monotonic()

    def token_price(self, tokens_in, tokens_out):
        return (tokens_in * (self.usd_in or 0) + tokens_out * (self.usd_out or 0)) / 1e6

    def hours(self):
        return (time.monotonic() - self.started) / 3600

    def total(self):
        return self.spent + (self.usd_hour or 0) * self.hours()

    def check(self, characters, max_tokens, seconds):
        # One token per character is far above what any of these models needs: the check errs on the safe side.
        worst = self.token_price(characters, max_tokens) + (self.usd_hour or 0) * seconds / 3600
        if self.total() + worst > self.max_usd:
            raise LimitReached(f"spent about {self.total():.4f} $, the next request could pass {self.max_usd} $")

    def add(self, tokens_in, tokens_out):
        self.spent += self.token_price(tokens_in, tokens_out)


class Client:
    def __init__(self, url, model="local", key=None, allow_remote=False, limit=None, timeout=600, extra=None):
        self.url = url.rstrip("/")
        self.model = model
        self.key = key
        self.limit = limit
        self.timeout = timeout
        self.extra = extra or {}
        self.local = is_this_computer(self.url)
        if not self.local:
            if not allow_remote:
                raise Refused("this address is not on this computer; allow it on purpose with --allow-remote")
            if limit is None or not limit.max_usd or limit.max_usd <= 0:
                raise Refused("another address needs a limit: --max-usd")
            if not (limit.usd_hour or (limit.usd_in and limit.usd_out)):
                raise Refused("another address needs its price: --usd-in and --usd-out, or --usd-hour")
            if not self.url.lower().startswith("https://"):
                raise Refused("another address must use https")
        handlers = [_NoRedirect()]
        if self.local:
            handlers.append(urllib.request.ProxyHandler({}))
        self._open = urllib.request.build_opener(*handlers).open

    def chat(self, messages, max_tokens, temperature=0.0, seed=1, tries=3, **options):
        """One request. Returns the answer with its numbers; raises Transport when no answer came."""
        body = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "stream": False,
        }
        if temperature is not None:                               # None leaves the choice to the maker of the model
            body["temperature"] = temperature
        if seed is not None:
            body["seed"] = seed
        body.update(self.extra)
        body.update(options)
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        characters = sum(len(m["content"]) for m in messages)
        headers = {"Content-Type": "application/json", "User-Agent": "python-urllib"}
        if self.key:
            headers["Authorization"] = "Bearer " + self.key
        spent = 0.0
        last = None
        for attempt in range(1, tries + 1):
            if self.limit:
                self.limit.check(characters, max_tokens, self.timeout)
            began = time.monotonic()
            try:
                request = urllib.request.Request(self.url + "/chat/completions", data=data, headers=headers)
                with self._open(request, timeout=self.timeout) as reply:
                    raw = json.loads(reply.read().decode("utf-8"))
                seconds = time.monotonic() - began
                return self._numbers(raw, spent + seconds, seconds, attempt)
            except urllib.error.HTTPError as error:
                spent += time.monotonic() - began
                last = f"HTTP {error.code}"
                if error.code in (400, 401, 402, 403, 404, 413, 422):
                    break
            except (urllib.error.URLError, socket.timeout, ConnectionError, TimeoutError, ValueError) as error:
                spent += time.monotonic() - began
                last = type(error).__name__
            if attempt < tries:
                time.sleep(2 * attempt)
        raise Transport(f"{last} after {attempt} tries, {spent:.1f} s")

    def _numbers(self, raw, seconds_all, seconds, attempt):
        choice = raw["choices"][0]
        message = choice.get("message") or {}
        usage = raw.get("usage") or {}
        timings = raw.get("timings") or {}
        cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens")
        if cached is None:
            cached = timings.get("cache_n")
        tokens_in = usage.get("prompt_tokens") or 0
        tokens_out = usage.get("completion_tokens") or 0
        if self.limit:
            self.limit.add(tokens_in, tokens_out)
        return {
            "text": message.get("content") or "",
            "thought": len(message.get("reasoning_content") or message.get("reasoning") or ""),
            "end": choice.get("finish_reason"),
            "tokens_in": tokens_in,
            "tokens_cached": cached or 0,
            "tokens_out": tokens_out,
            "seconds": round(seconds, 3),
            "seconds_with_retries": round(seconds_all, 3),
            "tries": attempt,
            "read_ms": round(timings["prompt_ms"], 1) if "prompt_ms" in timings else None,
            "write_ms": round(timings["predicted_ms"], 1) if "predicted_ms" in timings else None,
            "served_model": raw.get("model"),
        }


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class LocalServer:
    """Starts llama-server on this computer for one run and stops it afterwards."""

    def __init__(self, program, model, context=8192, port=None, options=(), log=None):
        self.program = program
        self.model = model
        self.port = port or free_port()
        self.key = secrets.token_hex(16)
        self.log = log
        self.command = [
            program, "--model", model, "--host", "127.0.0.1", "--port", str(self.port),
            "--ctx-size", str(context), "--parallel", "1", "--offline", "--no-webui", *options,
        ]
        self.process = None
        self.cold_start = None

    def shown_command(self):
        """The command without folders of this computer."""
        return [os.path.basename(c) if os.path.isabs(c) else c for c in self.command]

    def __enter__(self):
        env = dict(os.environ, LLAMA_API_KEY=self.key)
        out = open(self.log, "ab") if self.log else subprocess.DEVNULL
        began = time.monotonic()
        self.process = subprocess.Popen(self.command, stdout=out, stderr=subprocess.STDOUT, env=env,
                                        stdin=subprocess.DEVNULL)
        try:
            self._wait(began)
        except BaseException:
            self.stop()
            raise
        return self

    def _wait(self, began, patience=600):
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        while time.monotonic() - began < patience:
            if self.process.poll() is not None:
                raise Transport(f"the server stopped with code {self.process.returncode}; see its log")
            try:
                with opener.open(f"http://127.0.0.1:{self.port}/health", timeout=5) as reply:
                    if reply.status == 200:
                        self.cold_start = round(time.monotonic() - began, 2)
                        return
            except (urllib.error.URLError, ConnectionError, TimeoutError, socket.timeout):
                pass
            time.sleep(0.25)
        raise Transport("the server did not get ready")

    def client(self, **options):
        return Client(f"http://127.0.0.1:{self.port}/v1", key=self.key, **options)

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=20)

    def __exit__(self, *_):
        self.stop()
        return False


def program_version(program):
    try:
        done = subprocess.run([program, "--version"], capture_output=True, text=True, timeout=60)
        lines = [l.strip() for l in (done.stdout + done.stderr).splitlines() if l.strip()]
        return [l for l in lines if l.lower().startswith(("version", "built"))][:2]
    except (OSError, subprocess.SubprocessError):
        return []
