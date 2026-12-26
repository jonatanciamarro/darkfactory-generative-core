"""IMP-0025 slice 7/9 characterization for GoogleFlowMusicBot human RPA.

Locks _run_human_playwright_flowmusic behavior (login branches, compose /
instrumental / prompt steps, network capture thresholds, audio-tag download
fallback, WAV conversion, and poll timeout) before decomposition. Playwright,
browser launch kwargs, sleeps, input, subprocess and urlretrieve are faked at
the module borders; no real browser or network is touched.
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

from src import music_flow_bot
from src.music_flow_bot import GoogleFlowMusicBot

_DESC_SELECTORS = [
    "textarea[aria-label='Sound description']",
    "textarea[placeholder*='Ask Producer' i]",
    "textarea",
]


class _FakeElement:
    def __init__(self, *, html="", attrs=None, on_click=None) -> None:
        self._html = html
        self._attrs = attrs or {}
        self._on_click = on_click
        self.clicks = 0
        self.filled: list = []
        self.typed: list = []

    def click(self):
        self.clicks += 1
        if self._on_click:
            self._on_click()

    def inner_html(self):
        return self._html

    def fill(self, value):
        self.filled.append(value)

    def type(self, text, delay=None):
        self.typed.append((text, delay))

    def get_attribute(self, name):
        return self._attrs.get(name)


class _FakePage:
    def __init__(self, *, login_btn=None, compose_el=None, compose_raises=False,
                 inst_el=None, desc_el=None, desc_index=0, gen_el=None, audios=None) -> None:
        self._login_btn = login_btn
        self._compose_el = compose_el
        self._compose_raises = compose_raises
        self._inst_el = inst_el
        self._desc_el = desc_el
        self._desc_index = desc_index
        self._gen_el = gen_el
        self._audios = audios or []
        self.timeouts: list = []
        self.goto_calls: list = []
        self.wait_calls: list = []
        self.query_all_calls: list = []
        self.handlers: dict = {}

    def set_default_timeout(self, ms):
        self.timeouts.append(ms)

    def goto(self, url, wait_until=None):
        self.goto_calls.append((url, wait_until))

    def query_selector(self, sel):
        return self._login_btn

    def wait_for_selector(self, sel, timeout=None):
        self.wait_calls.append((sel, timeout))
        if "Compose" in sel:
            if self._compose_raises:
                raise RuntimeError("compose timeout")
            return self._compose_el
        if "Toggle instrumental" in sel:
            return self._inst_el
        if "Generate" in sel:
            return self._gen_el
        if sel.startswith("textarea"):
            if self._desc_index is None or sel != _DESC_SELECTORS[self._desc_index]:
                raise RuntimeError("not found")
            return self._desc_el
        raise AssertionError(f"unexpected selector {sel}")

    def on(self, event, handler):
        self.handlers[event] = handler

    def query_selector_all(self, sel):
        self.query_all_calls.append(sel)
        return list(self._audios)


class _FakeContext:
    def __init__(self, page) -> None:
        self._page = page
        self.storage_calls: list = []
        self.closed = False

    def new_page(self):
        return self._page

    def storage_state(self, path=None):
        self.storage_calls.append(path)

    def close(self):
        self.closed = True


class _FakeSync:
    def __init__(self, pw) -> None:
        self._pw = pw

    def __enter__(self):
        return self._pw

    def __exit__(self, *exc):
        return False


class _FakePlaywright:
    def __init__(self, context) -> None:
        self._context = context
        self.launch_opts = None
        self.chromium = types.SimpleNamespace(launch_persistent_context=self._launch)

    def _launch(self, **opts):
        self.launch_opts = opts
        return self._context


class TestMusicFlowPlaywrightCharacterization:
    """Pins the human RPA flow step-by-step with a fake Playwright page."""

    @staticmethod
    def _response(url, content_type, body):
        return types.SimpleNamespace(
            url=url, headers={"content-type": content_type}, body=lambda: body
        )

    @staticmethod
    def _valid_gen_effect(body: bytes):
        def _effect(page):
            page.handlers["response"](
                TestMusicFlowPlaywrightCharacterization._response(
                    "https://cdn/song.mp3", "audio/mpeg", body
                )
            )

        return _effect

    def _setup(self, monkeypatch, tmp_path, *, login=False, instrumental_html='data-state="unchecked"',
               desc_index=0, compose_raises=False, gen_effect=None, audios=None):
        session = tmp_path / "session"
        gf = tmp_path / "gf_session"
        gf.mkdir(parents=True, exist_ok=True)
        (gf / "storage_state.json").write_text("{}", encoding="utf-8")
        monkeypatch.setattr(music_flow_bot, "GOOGLE_FLOW_SESSION_DIR", gf)
        monkeypatch.setattr(
            music_flow_bot, "get_browser_launch_kwargs", lambda: {"executable_path": "/fake/chrome"}
        )
        sleeps: list = []
        monkeypatch.setattr(music_flow_bot.time, "sleep", lambda s: sleeps.append(s))

        page_holder: dict = {}

        def _gen_click():
            if gen_effect is not None:
                gen_effect(page_holder["page"])

        login_el = _FakeElement() if login else None
        compose_el = _FakeElement()
        inst_el = _FakeElement(html=instrumental_html)
        desc_el = _FakeElement()
        gen_el = _FakeElement(on_click=_gen_click)
        page = _FakePage(
            login_btn=login_el, compose_el=compose_el, compose_raises=compose_raises,
            inst_el=inst_el, desc_el=desc_el, desc_index=desc_index, gen_el=gen_el, audios=audios,
        )
        page_holder["page"] = page
        context = _FakeContext(page)
        pw = _FakePlaywright(context)

        sync_module = types.ModuleType("playwright.sync_api")
        sync_module.sync_playwright = lambda: _FakeSync(pw)  # type: ignore[attr-defined]
        pw_module = types.ModuleType("playwright")
        pw_module.sync_api = sync_module  # type: ignore[attr-defined]
        monkeypatch.setitem(sys.modules, "playwright", pw_module)
        monkeypatch.setitem(sys.modules, "playwright.sync_api", sync_module)

        bot = GoogleFlowMusicBot(session_dir=session)
        return types.SimpleNamespace(
            bot=bot, page=page, context=context, pw=pw, sleeps=sleeps, session=session, gf=gf,
            login_el=login_el, compose_el=compose_el, inst_el=inst_el, desc_el=desc_el, gen_el=gen_el,
        )

    def test_missing_playwright_returns_false(self, tmp_path, monkeypatch):
        monkeypatch.setitem(sys.modules, "playwright", None)
        monkeypatch.setitem(sys.modules, "playwright.sync_api", None)
        bot = GoogleFlowMusicBot(session_dir=tmp_path / "session")

        result = bot._run_human_playwright_flowmusic(
            prompt="p", output_path=tmp_path / "out.mp3"
        )

        assert result is False

    def test_happy_path_captured_stream_mp3(self, tmp_path, monkeypatch):
        valid_body = b"A" * 40000

        def gen_effect(page):
            handler = page.handlers["response"]
            handler(self._response("https://cdn/small.mp3", "audio/mpeg", b"S" * 30000))
            handler(self._response("https://cdn/song.mp3", "audio/mpeg", valid_body))

        env = self._setup(monkeypatch, tmp_path, gen_effect=gen_effect)
        output = tmp_path / "out.mp3"

        result = env.bot._run_human_playwright_flowmusic(
            prompt="Epic drone", output_path=output, headed=False
        )

        assert result is True
        assert output.read_bytes() == valid_body  # exactly-30000-byte body ignored, 40000 captured
        assert not output.with_suffix(".tmp.audio").exists()
        assert env.context.closed is True
        assert env.pw.launch_opts["headless"] is True
        assert env.pw.launch_opts["storage_state"] == str(env.gf / "storage_state.json")
        assert env.pw.launch_opts["executable_path"] == "/fake/chrome"
        assert env.pw.launch_opts["user_data_dir"] == str(env.session / "user_data")
        assert env.page.goto_calls == [("https://www.flowmusic.app/", "commit")]
        assert env.page.timeouts == [35000]
        assert env.compose_el.clicks == 1
        assert env.inst_el.clicks == 1  # unchecked -> toggled on
        assert env.desc_el.filled == [""]
        assert env.desc_el.typed == [("Epic drone, instrumental only, no vocals", 10)]
        assert env.gen_el.clicks == 1
        assert env.context.storage_calls == [str(env.session / "storage_state.json")]
        assert 3.0 in env.sleeps
        assert env.page.query_all_calls == []  # captured stream wins before tag polling

    def test_login_headed_saves_state_after_input(self, tmp_path, monkeypatch, capsys):
        env = self._setup(
            monkeypatch, tmp_path, login=True,
            gen_effect=self._valid_gen_effect(b"V" * 40000),
        )
        input_calls: list = []
        monkeypatch.setattr(
            "builtins.input", lambda prompt="": input_calls.append(prompt)
        )
        output = tmp_path / "out.mp3"

        result = env.bot._run_human_playwright_flowmusic(
            prompt="p instrumental", output_path=output, headed=True
        )

        assert result is True
        assert env.pw.launch_opts["headless"] is False
        assert len(input_calls) == 1 and "ENTER" in input_calls[0]
        assert "MODO DE LOGIN INTERATIVO" in capsys.readouterr().out
        assert env.context.storage_calls == [str(env.session / "storage_state.json")]

    def test_login_headed_eof_input_still_proceeds(self, tmp_path, monkeypatch):
        env = self._setup(
            monkeypatch, tmp_path, login=True,
            gen_effect=self._valid_gen_effect(b"V" * 40000),
        )

        def _eof(prompt=""):
            raise EOFError

        monkeypatch.setattr("builtins.input", _eof)

        result = env.bot._run_human_playwright_flowmusic(
            prompt="p", output_path=tmp_path / "out.mp3", headed=True
        )

        assert result is True
        assert env.context.storage_calls == [str(env.session / "storage_state.json")]

    def test_login_present_not_headed_aborts(self, tmp_path, monkeypatch):
        env = self._setup(monkeypatch, tmp_path, login=True)

        result = env.bot._run_human_playwright_flowmusic(
            prompt="p", output_path=tmp_path / "out.mp3", headed=False
        )

        assert result is False
        assert env.context.closed is True
        assert not any("Compose" in sel for sel, _t in env.page.wait_calls)
        assert env.gen_el.clicks == 0

    def test_desc_input_missing_returns_false_and_closes(self, tmp_path, monkeypatch):
        env = self._setup(monkeypatch, tmp_path, desc_index=None)

        result = env.bot._run_human_playwright_flowmusic(
            prompt="p", output_path=tmp_path / "out.mp3"
        )

        assert result is False
        assert env.context.closed is True
        assert env.gen_el.clicks == 0
        textarea_waits = [sel for sel, _t in env.page.wait_calls if sel.startswith("textarea")]
        assert textarea_waits == _DESC_SELECTORS

    def test_instrumental_already_active_not_clicked(self, tmp_path, monkeypatch):
        env = self._setup(
            monkeypatch, tmp_path,
            instrumental_html='translate-x-full data-state="checked"',
            gen_effect=self._valid_gen_effect(b"V" * 40000),
        )

        result = env.bot._run_human_playwright_flowmusic(
            prompt="p", output_path=tmp_path / "out.mp3"
        )

        assert result is True
        assert env.inst_el.clicks == 0

    def test_prompt_with_instrumental_not_appended(self, tmp_path, monkeypatch):
        env = self._setup(
            monkeypatch, tmp_path, gen_effect=self._valid_gen_effect(b"V" * 40000)
        )

        result = env.bot._run_human_playwright_flowmusic(
            prompt="Epic INSTRUMENTAL drone", output_path=tmp_path / "out.mp3"
        )

        assert result is True
        assert env.desc_el.typed == [("Epic INSTRUMENTAL drone", 10)]

    def test_compose_failure_is_tolerated(self, tmp_path, monkeypatch):
        env = self._setup(
            monkeypatch, tmp_path, compose_raises=True,
            gen_effect=self._valid_gen_effect(b"V" * 40000),
        )

        result = env.bot._run_human_playwright_flowmusic(
            prompt="p", output_path=tmp_path / "out.mp3"
        )

        assert result is True
        assert env.compose_el.clicks == 0

    def test_audio_tag_fallback_downloads_first_valid_src(self, tmp_path, monkeypatch):
        audios = [
            _FakeElement(attrs={"src": None}),
            _FakeElement(attrs={"src": "https://cdn/empty"}),
            _FakeElement(attrs={"src": "https://cdn/track.mp3"}),
        ]
        env = self._setup(monkeypatch, tmp_path, audios=audios)
        downloads: list = []

        def fake_urlretrieve(url, dst):
            downloads.append((url, dst))
            Path(dst).write_bytes(b"T" * 40000)

        monkeypatch.setattr(music_flow_bot.urllib.request, "urlretrieve", fake_urlretrieve)
        output = tmp_path / "out.mp3"

        result = env.bot._run_human_playwright_flowmusic(prompt="p", output_path=output)

        assert result is True
        temp = output.with_suffix(".tmp.audio")
        assert downloads == [("https://cdn/track.mp3", str(temp))]
        assert output.read_bytes() == b"T" * 40000
        assert env.page.query_all_calls == ["audio"]

    def test_wav_conversion_success_exact_command(self, tmp_path, monkeypatch):
        env = self._setup(
            monkeypatch, tmp_path, gen_effect=self._valid_gen_effect(b"A" * 40000)
        )
        commands: list = []

        def fake_run(cmd, **kwargs):
            commands.append((cmd, kwargs))
            Path(cmd[-1]).write_bytes(b"WAVOUT")
            return types.SimpleNamespace(returncode=0)

        monkeypatch.setattr(music_flow_bot.subprocess, "run", fake_run)
        output = tmp_path / "out.wav"
        temp = output.with_suffix(".tmp.audio")

        result = env.bot._run_human_playwright_flowmusic(prompt="p", output_path=output)

        assert result is True
        assert output.read_bytes() == b"WAVOUT"
        assert not temp.exists()
        assert len(commands) == 1
        cmd, kwargs = commands[0]
        assert cmd == [
            env.bot.ffmpeg_bin, "-y", "-i", str(temp), "-ar", "44100", "-ac", "2", str(output),
        ]
        assert kwargs["check"] is False

    def test_wav_conversion_failure_returns_false_and_unlinks_temp(
        self, tmp_path, monkeypatch
    ):
        env = self._setup(
            monkeypatch, tmp_path, gen_effect=self._valid_gen_effect(b"A" * 40000)
        )

        def fake_run(cmd, **kwargs):
            return types.SimpleNamespace(returncode=3)

        monkeypatch.setattr(music_flow_bot.subprocess, "run", fake_run)
        output = tmp_path / "out.wav"

        result = env.bot._run_human_playwright_flowmusic(prompt="p", output_path=output)

        assert result is False
        assert not output.exists()
        assert not output.with_suffix(".tmp.audio").exists()
        assert env.context.closed is True

    def test_response_handler_content_type_branch_and_body_exception(
        self, tmp_path, monkeypatch
    ):
        def gen_effect(page):
            handler = page.handlers["response"]
            bad = types.SimpleNamespace(
                url="https://cdn/x.mp3",
                headers={"content-type": "text/html"},
                body=lambda: (_ for _ in ()).throw(RuntimeError("boom")),
            )
            handler(bad)  # swallowed: captured stays empty
            handler(self._response("https://cdn/noext", "audio/mpeg", b"C" * 40000))

        env = self._setup(monkeypatch, tmp_path, gen_effect=gen_effect)
        output = tmp_path / "out.mp3"

        result = env.bot._run_human_playwright_flowmusic(prompt="p", output_path=output)

        assert result is True
        assert output.read_bytes() == b"C" * 40000

    def test_poll_timeout_returns_false(self, tmp_path, monkeypatch):
        env = self._setup(monkeypatch, tmp_path, audios=[])
        state = {"t": 1000.0}

        def fake_time():
            value = state["t"]
            state["t"] += 31.0
            return value

        monkeypatch.setattr(music_flow_bot.time, "time", fake_time)
        output = tmp_path / "out.mp3"

        result = env.bot._run_human_playwright_flowmusic(prompt="p", output_path=output)

        assert result is False
        assert env.context.closed is True
        assert not output.exists()
