import asyncio
import logging
import typing as t
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

import lsp_types
from lsp_types import session as session_module
from lsp_types.pool import LSPProcessPool
from lsp_types.process import Error, LSPProcess, ProcessLaunchInfo
from lsp_types.pyrefly.backend import PyreflyBackend
from lsp_types.pyrefly.config_schema import Model as PyreflyConfig
from lsp_types.pyright.backend import PyrightBackend
from lsp_types.session import Session
from lsp_types.ty.backend import TyBackend
from lsp_types.ty.config_schema import Model as TyConfig
from lsp_types.zuban.backend import ZubanBackend


def _diagnostic_text(diagnostic: lsp_types.Diagnostic) -> str:
    """Normalize a diagnostic message to text.

    Since LSP 3.18 ``Diagnostic.message`` is ``str | MarkupContent`` (guarded by
    the ``markupMessageSupport`` client capability, which this client does not
    advertise). At runtime it is always ``str``; this keeps the type checker happy.
    """
    message = diagnostic.get("message", "")
    if isinstance(message, dict):  # MarkupContent
        return message.get("value", "")
    return message


def test_requires_file_on_disk_protocol():
    """Test that requires_file_on_disk returns correct values for each backend"""
    # All backends support virtual documents (ty since 0.0.16)
    assert PyrightBackend().requires_file_on_disk() is False
    assert PyreflyBackend().requires_file_on_disk() is False
    assert ZubanBackend().requires_file_on_disk() is False
    assert TyBackend().requires_file_on_disk() is False


@pytest.mark.parametrize(
    "raw, expected",
    [
        (None, {"items": [], "isIncomplete": False}),
        (
            [{"label": "foo"}, {"label": "bar"}],
            {"items": [{"label": "foo"}, {"label": "bar"}], "isIncomplete": False},
        ),
        (
            {"items": [{"label": "baz"}], "isIncomplete": True},
            {"items": [{"label": "baz"}], "isIncomplete": True},
        ),
    ],
    ids=["none", "bare_list", "completion_list_passthrough"],
)
async def test_get_completion_normalizes_response_shape(raw, expected):
    """Session normalizes all three LSP-spec completion shapes to CompletionList."""
    process = MagicMock()
    process.send.completion = AsyncMock(return_value=raw)
    session = Session(
        process,
        MagicMock(),
        Path("/doesnt-matter"),
        pool=MagicMock(),
    )

    result = await session.get_completion(lsp_types.Position(line=0, character=0))
    assert result == expected


def test_consumes_did_change_configuration_protocol():
    """Each backend declares whether it consumes workspace/didChangeConfiguration."""
    # Pyright and Pyrefly consume the notification (default).
    assert PyrightBackend().consumes_did_change_configuration() is True
    assert PyreflyBackend().consumes_did_change_configuration() is True

    # ty (ty.toml) and Zuban (pyproject.toml) configure themselves from disk
    # and would log the notification as unhandled if we sent it.
    assert TyBackend().consumes_did_change_configuration() is False
    assert ZubanBackend().consumes_did_change_configuration() is False


async def test_ty_no_file_written(tmp_path: Path):
    """Test that ty backend does NOT write file to disk (virtual docs work)"""
    backend = TyBackend()
    code = "x: int = 'not an int'"

    file_path = tmp_path / "new.py"
    assert not file_path.exists()

    session = await lsp_types.Session.create(
        backend, base_path=tmp_path, initial_code=code
    )

    # File should NOT exist - ty supports virtual documents since 0.0.16
    assert not file_path.exists(), "ty should not write file to disk"

    # The virtual document must still be fully analyzed
    diagnostics = await session.get_diagnostics()
    assert diagnostics, "virtual document should still produce diagnostics"

    # Updates flow through didChange without touching the disk
    new_code = "y: str = 'hello'"
    await session.update_code(new_code)
    diagnostics = await session.get_diagnostics()
    assert not diagnostics, "updated virtual document should be clean"
    assert not file_path.exists(), "ty should not write file on code change"

    await session.shutdown()


async def test_pyright_no_file_written(tmp_path: Path):
    """Test that pyright backend does NOT write file to disk (virtual docs work)"""
    backend = PyrightBackend()
    code = "x: int = 42"

    file_path = tmp_path / "new.py"
    assert not file_path.exists()

    session = await lsp_types.Session.create(
        backend, base_path=tmp_path, initial_code=code
    )

    # File should NOT exist - Pyright uses virtual documents
    assert not file_path.exists(), "Pyright should not write file to disk"

    await session.shutdown()


async def test_session_with_dynamic_environment(lsp_backend, tmp_path: Path):
    """Test LSP session with a dynamic temporary environment"""

    module_path = tmp_path / "mymodule"
    module_path.mkdir()

    # Create a utils.py file with a simple function
    utils_file = module_path / "utils.py"
    utils_content = """\
def add_numbers(a: int, b: int) -> int:
    '''Add two numbers together.'''
    return a + b
"""
    utils_file.write_text(utils_content)
    module_path.joinpath("__init__.py").touch()

    # Create code that imports from the utils.py file
    code = """\
from mymodule.utils import add_numbers

result = add_numbers(5, 10)
print(f"The result is: {result}")
"""

    # Create a session with the temporary directory as the base_path
    session = await lsp_types.Session.create(
        lsp_backend,
        base_path=tmp_path,
        initial_code=code,
    )

    # Get diagnostics to check for any errors
    diagnostics = await session.get_diagnostics()

    # Verify no errors are reported
    assert len(diagnostics) == 0, f"Expected no diagnostics, but got: {diagnostics}"

    # Shutdown the session
    await session.shutdown()


async def test_session_diagnostics(lsp_backend, backend_name, tmp_path: Path):
    """Test diagnostic reporting for type errors"""

    code = """\
def greet(name: str) -> str:
    return name + 123
"""

    session = await lsp_types.Session.create(
        lsp_backend, base_path=tmp_path, initial_code=code
    )

    diagnostics = await session.get_diagnostics()
    assert len(diagnostics) > 0, "Expected type error diagnostic"

    # Calling get_diagnostics again should give the same result
    diagnostics = await session.get_diagnostics()
    assert len(diagnostics) > 0, "Expected type error diagnostic"

    # Verify the type error diagnostic
    error = diagnostics[0]
    assert error.get("severity", 0) == 1  # Error severity
    message = _diagnostic_text(error)
    assert "str" in message, "Expected type error message about str return type"

    code = """\
def greet(name: str) -> str:
    return f"Hello, {name}"

print(greet("world"))
"""

    assert await session.update_code(code) == 2

    diagnostics = await session.get_diagnostics()
    assert len(diagnostics) == 0, "Expected no diagnostics after fixing type error"

    await session.shutdown()


async def test_session_hover(lsp_backend, backend_name, tmp_path: Path):
    """Test hover information for symbols"""
    code = """\
def greet(name: str) -> str:
    return f"Hello, {name}"

result = greet("world")
"""
    session = await lsp_types.Session.create(
        lsp_backend, base_path=tmp_path, initial_code=code
    )

    # Hover over the function name
    fn_position = lsp_types.Position(line=0, character=4)
    hover_info = await session.get_hover_info(fn_position)
    assert hover_info is not None

    contents = hover_info.get("contents")
    assert isinstance(contents, dict)  # MarkupContent
    assert contents.get("kind") == lsp_types.MarkupKind.Markdown
    hover_text = contents.get("value", "")
    assert "greet" in hover_text
    assert "str" in hover_text
    # Every backend must surface a range — synthesized to a zero-width range
    # at the request position when the backend itself omits it (Pyrefly).
    assert "range" in hover_info
    if backend_name == "pyrefly":
        assert hover_info["range"] == {"start": fn_position, "end": fn_position}

    # Hover over the variable
    var_position = lsp_types.Position(line=3, character=0)
    hover_info = await session.get_hover_info(var_position)
    assert hover_info is not None

    contents = hover_info.get("contents")
    assert isinstance(contents, dict)  # MarkupContent
    assert contents.get("kind") == lsp_types.MarkupKind.Markdown
    hover_text = contents.get("value", "")
    # ty shows just the type, not "variable: type" format
    if backend_name != "ty":
        assert "result" in hover_text
    assert "str" in hover_text
    assert "range" in hover_info

    # On Pyrefly the range is the synthesized fallback at the request position.
    if backend_name == "pyrefly":
        assert hover_info["range"] == {"start": var_position, "end": var_position}

    await session.shutdown()


async def test_session_rename(lsp_backend, backend_name, tmp_path: Path):
    """Test symbol renaming functionality"""

    code = """\
def greet(name: str) -> str:
    return f"Hello, {name}"

result = greet("world")
print(result)
"""
    session = await lsp_types.Session.create(
        lsp_backend, base_path=tmp_path, initial_code=code
    )

    # Rename the function
    rename_edits = await session.get_rename_edits(
        lsp_types.Position(line=0, character=4), "say_hello"
    )
    assert rename_edits is not None

    # Handle backend-specific response formats
    if backend_name in ("pyrefly", "ty"):
        # Pyrefly and ty use "changes" format
        assert "changes" in rename_edits
        changes = next(iter(rename_edits["changes"].values()))

        assert any(change["newText"] == "say_hello" for change in changes), (
            "Expected to find 'say_hello' in changes"
        )
    else:
        # Pyright uses "documentChanges" format
        assert "documentChanges" in rename_edits
        changes = rename_edits["documentChanges"]

        assert any(
            edit["newText"] == "say_hello"
            for change in changes
            if "edits" in change
            for edit in change["edits"]
            if "newText" in edit
        ), "Expected to find 'say_hello' in changes"

    # Rename the variable
    rename_edits = await session.get_rename_edits(
        lsp_types.Position(line=3, character=0), "greeting"
    )
    assert rename_edits is not None

    # Handle backend-specific response formats
    if backend_name in ("pyrefly", "ty"):
        # Pyrefly and ty use "changes" format
        assert "changes" in rename_edits
        changes = next(iter(rename_edits["changes"].values()))

        assert any(change["newText"] == "greeting" for change in changes), (
            "Expected to find 'greeting' in changes"
        )
    else:
        # Pyright uses "documentChanges" format
        assert "documentChanges" in rename_edits
        changes = rename_edits["documentChanges"]

        assert any(
            edit["newText"] == "greeting"
            for change in changes
            if "edits" in change
            for edit in change["edits"]
            if "newText" in edit
        ), "Expected to find 'greeting' in changes"

    await session.shutdown()


async def test_session_signature_help(lsp_backend, tmp_path: Path):
    """Test function signature help"""

    code = """\
def complex_function(a: int, b: str, c: float = 1.0) -> None:
    pass

complex_function(
"""
    session = await lsp_types.Session.create(
        lsp_backend, base_path=tmp_path, initial_code=code
    )

    # Get signature help inside the function call
    sig_help = await session.get_signature_help(
        lsp_types.Position(line=3, character=17)
    )
    assert sig_help is not None
    signatures = sig_help.get("signatures", [])
    assert len(signatures) > 0

    first_sig = signatures[0]
    sig_label = first_sig.get("label", "")
    assert "a: int" in sig_label
    assert "b: str" in sig_label

    await session.shutdown()


async def test_session_completion(lsp_backend, backend_name, tmp_path: Path):
    """Test code completion and completion item resolution"""

    code = """\
class MyClass:
    def my_method(self) -> None:
        'Method documentation.'

obj = MyClass()
obj.
"""
    session = await lsp_types.Session.create(
        lsp_backend, base_path=tmp_path, initial_code=code
    )

    # Get completions after the dot — Session normalizes every backend's
    # response to a CompletionList regardless of the underlying server's shape.
    completions = await session.get_completion(lsp_types.Position(line=5, character=4))
    assert "items" in completions
    assert "isIncomplete" in completions

    # Find my_method in completions
    method_items = [
        item for item in completions["items"] if item.get("label") == "my_method"
    ]
    assert len(method_items) > 0, "my_method not found in completion items"

    # Resolve a completion item for more details.
    # ty is the only backend that cannot: it answers completionItem/resolve with
    # -32601. Pyrefly answers, but as a pure echo (see its KNOWN_LIMITATIONS).
    if backend_name != "ty":
        method_completion = method_items[0]
        resolved = await session.resolve_completion(method_completion)
        assert resolved is not None
        assert resolved.get("label") == "my_method"
        if backend_name == "pyrefly":
            assert resolved == method_completion
        else:
            assert "Method documentation." in str(resolved.get("documentation"))
            assert resolved.get("documentation") != method_completion.get(
                "documentation"
            )
    else:
        with pytest.raises(Error, match="-32601"):
            await session.resolve_completion(method_items[0])

    await session.shutdown()


async def test_session_semantic_tokens(lsp_backend, microsoft_pyright, tmp_path: Path):
    """Test semantic token retrieval"""
    code = """\
def greet(name: str) -> str:
    return f"Hello, {name}"

result = greet("world")
"""
    session = await lsp_types.Session.create(
        lsp_backend, base_path=tmp_path, initial_code=code
    )

    # Get semantic tokens
    if microsoft_pyright:
        try:
            with pytest.raises(Error, match="-32601"):
                await session.get_semantic_tokens()
        finally:
            await session.shutdown()
        return
    tokens = await session.get_semantic_tokens()
    assert tokens is not None
    token_data = tokens.get("data", [])
    # Verify we have the expected number of tokens
    # Each line should generate multiple tokens for syntax highlighting
    assert len(token_data) >= 8, "Expected at least 8 semantic tokens"

    await session.shutdown()


async def test_session_semantic_tokens_normalized(
    lsp_backend, microsoft_pyright, tmp_path: Path
):
    """Test normalized semantic token retrieval with canonical legend"""
    code = """\
def greet(name: str) -> str:
    return f"Hello, {name}"

result = greet("world")
"""
    session = await lsp_types.Session.create(
        lsp_backend, base_path=tmp_path, initial_code=code
    )

    # Check that canonical_legend is available
    canonical_legend = session.canonical_legend
    assert canonical_legend is not None
    assert "tokenTypes" in canonical_legend
    assert "tokenModifiers" in canonical_legend

    # Check that backend_legend is available for normalization.
    backend_legend = session.backend_legend
    if microsoft_pyright:
        try:
            assert backend_legend is None
            with pytest.raises(Error, match="-32601"):
                await session.get_semantic_tokens(normalize=True)
        finally:
            await session.shutdown()
        return
    assert backend_legend is not None

    # Get raw tokens
    raw_tokens = await session.get_semantic_tokens()
    assert raw_tokens is not None
    raw_data = raw_tokens.get("data", [])
    assert len(raw_data) >= 8

    # Get normalized tokens
    normalized_tokens = await session.get_semantic_tokens(normalize=True)
    assert normalized_tokens is not None
    normalized_data = normalized_tokens.get("data", [])

    # Token count should be the same
    assert len(normalized_data) == len(raw_data)

    # Verify that tokens have different indices (due to remapping)
    # but same positions (deltaLine, deltaStart, length stay the same)
    for i in range(0, min(len(raw_data), 10), 5):  # Check first 2 tokens
        # Position values should be identical
        assert normalized_data[i] == raw_data[i]  # deltaLine
        assert normalized_data[i + 1] == raw_data[i + 1]  # deltaStart
        assert normalized_data[i + 2] == raw_data[i + 2]  # length
        # Token type and modifiers may differ due to remapping
        # (they could be same if backend uses same indices as canonical)

    await session.shutdown()


async def test_session_semantic_tokens_canonical_legend_consistency(
    lsp_backend, tmp_path: Path
):
    """Test that canonical legend is consistent across backends"""
    session = await lsp_types.Session.create(
        lsp_backend, base_path=tmp_path, initial_code="x = 1"
    )

    # The canonical legend should be the same regardless of backend
    canonical = session.canonical_legend
    assert canonical["tokenTypes"][0] == "namespace"
    assert canonical["tokenTypes"][2] == "class"
    assert canonical["tokenTypes"][8] == "variable"
    assert canonical["tokenTypes"][12] == "function"
    assert canonical["tokenTypes"][22] == "decorator"

    assert canonical["tokenModifiers"][0] == "declaration"
    assert canonical["tokenModifiers"][1] == "definition"
    assert canonical["tokenModifiers"][6] == "async"

    await session.shutdown()


async def test_session_server_info(
    lsp_backend, backend_name, microsoft_pyright, tmp_path: Path
):
    """Test that serverInfo from the initialize response is exposed on the session"""
    session = await lsp_types.Session.create(
        lsp_backend, base_path=tmp_path, initial_code="x = 1"
    )

    server_info = session.server_info
    if microsoft_pyright:
        try:
            assert server_info is None  # Optional in LSP; Microsoft omits it.
        finally:
            await session.shutdown()
        return
    assert server_info is not None, (
        f"{backend_name} should report serverInfo in initialize response"
    )

    name = server_info.get("name", "")
    assert name, "serverInfo.name should be a non-empty string"
    assert backend_name in name.lower(), (
        f"serverInfo.name ({name!r}) should identify the {backend_name} backend"
    )

    await session.shutdown()


async def test_session_recycling_basic(lsp_backend, microsoft_pyright, tmp_path: Path):
    """Test basic session recycling functionality"""
    pool = LSPProcessPool(max_size=2)

    try:
        # Create first session with pool
        session1 = await lsp_types.Session.create(
            lsp_backend,
            base_path=tmp_path,
            initial_code="def func1(): return 1",
            pool=pool,
        )
        first_server_info = session1.server_info
        first_backend_legend = session1.backend_legend
        if microsoft_pyright:
            assert first_server_info is None
            assert first_backend_legend is None
        else:
            assert first_server_info is not None
            assert first_backend_legend is not None

        # Verify it works
        hover_info = await session1.get_hover_info(
            lsp_types.Position(line=0, character=4)
        )
        assert hover_info is not None
        assert "func1" in str(hover_info)

        # Recycle the session
        await session1.shutdown()

        # Pool should have one available session now
        assert pool.available_count == 1

        # Create second session - should reuse the recycled one
        session2 = await lsp_types.Session.create(
            lsp_backend,
            base_path=tmp_path,
            initial_code="def func2(): return 2",
            pool=pool,
        )

        # Initialization metadata belongs to the reused process, not the factory
        # closure (which is deliberately skipped when the process is recycled).
        assert pool.current_size == 1
        assert session2.server_info == first_server_info
        assert session2.backend_legend == first_backend_legend

        # Verify new code is active
        hover_info = await session2.get_hover_info(
            lsp_types.Position(line=0, character=4)
        )
        assert hover_info is not None
        assert "func2" in str(hover_info)

        await session2.shutdown()
    finally:
        await pool.cleanup()


async def test_shutdown_session_cannot_mutate_reused_process(
    lsp_backend, tmp_path: Path
):
    """A closed session cannot act through a process leased to its successor."""
    pool = LSPProcessPool(max_size=1)
    backend = lsp_backend
    initial_code = "value: int = 1"

    try:
        first_session = await lsp_types.Session.create(
            backend,
            base_path=tmp_path,
            initial_code=initial_code,
            pool=pool,
        )
        process = first_session._process
        await first_session.shutdown()

        second_session = await lsp_types.Session.create(
            backend,
            base_path=tmp_path,
            initial_code=initial_code,
            pool=pool,
        )
        assert second_session._process is process

        with pytest.raises(RuntimeError, match="Session has been shut down"):
            await first_session.update_code('value: int = "invalid"')

        assert first_session._document_text == initial_code
        assert first_session._document_version == 1
        assert await second_session.get_diagnostics() == []

        await second_session.shutdown()
    finally:
        await pool.cleanup()


async def test_post_shutdown_operations_fail_before_mutation(tmp_path: Path):
    """Closed-session operations fail before touching local, disk, or server state."""
    process = MagicMock()
    pool = MagicMock(spec=LSPProcessPool)
    pool.release = AsyncMock()
    legend: lsp_types.SemanticTokensLegend = {
        "tokenTypes": ["variable"],
        "tokenModifiers": [],
    }
    server_info: lsp_types.ServerInfo = {"name": "test-server"}
    session = Session(
        process,
        MagicMock(),
        tmp_path,
        pool=pool,
        legend=legend,
        server_info=server_info,
    )
    session._document_text = "original"
    session._file_on_disk = True
    session._file_path.write_text("original")
    canonical_legend = session.canonical_legend

    await session.shutdown()

    position = lsp_types.Position(line=0, character=0)
    operations: list[tuple[str, t.Callable[[], t.Awaitable[t.Any]]]] = [
        ("update_code", lambda: session.update_code("mutated")),
        ("get_diagnostics", session.get_diagnostics),
        ("get_hover_info", lambda: session.get_hover_info(position)),
        ("get_rename_edits", lambda: session.get_rename_edits(position, "renamed")),
        ("get_signature_help", lambda: session.get_signature_help(position)),
        ("get_completion", lambda: session.get_completion(position)),
        (
            "resolve_completion",
            lambda: session.resolve_completion({"label": "value"}),
        ),
        ("get_semantic_tokens", session.get_semantic_tokens),
        ("_open_document", lambda: session._open_document("mutated")),
    ]

    for operation_name, operation in operations:
        try:
            await operation()
        except RuntimeError as error:
            assert str(error) == "Session has been shut down", operation_name
        else:
            pytest.fail(f"{operation_name} succeeded after shutdown")

    assert session._document_text == "original"
    assert session._document_version == 1
    assert session._file_path.read_text() == "original"
    assert process.mock_calls == []
    pool.release.assert_awaited_once_with(process)

    # Informational metadata remains useful after the process lease is revoked.
    assert session.server_info == server_info
    assert session.backend_legend == legend
    assert session.canonical_legend is canonical_legend


async def test_concurrent_shutdown_releases_process_once(tmp_path: Path):
    """The session revokes access before awaiting its single process release."""
    process = MagicMock()
    pool = MagicMock(spec=LSPProcessPool)
    release_started = asyncio.Event()
    allow_release = asyncio.Event()

    async def release(_process):
        release_started.set()
        await allow_release.wait()

    pool.release = AsyncMock(side_effect=release)
    session = Session(process, MagicMock(), tmp_path, pool=pool)

    first_shutdown = asyncio.create_task(session.shutdown())
    await release_started.wait()

    # The lease is already revoked even though the release is still suspended.
    with pytest.raises(RuntimeError, match="Session has been shut down"):
        await session.get_diagnostics()

    await asyncio.gather(session.shutdown(), session.shutdown())
    allow_release.set()
    await first_shutdown
    await session.shutdown()

    pool.release.assert_awaited_once_with(process)


async def test_shutdown_release_failure_leaves_session_closed(tmp_path: Path):
    """A failed release cannot restore access to a partially transferred process."""
    process = MagicMock()
    pool = MagicMock(spec=LSPProcessPool)
    pool.release = AsyncMock(side_effect=RuntimeError("release failed"))
    server_info: lsp_types.ServerInfo = {"name": "test-server"}
    session = Session(
        process,
        MagicMock(),
        tmp_path,
        pool=pool,
        server_info=server_info,
    )

    with pytest.raises(RuntimeError, match="release failed"):
        await session.shutdown()

    with pytest.raises(RuntimeError, match="Session has been shut down"):
        await session.get_diagnostics()

    # A retry is a no-op: releasing twice could stop a process already handed off.
    await session.shutdown()
    pool.release.assert_awaited_once_with(process)
    assert process.mock_calls == []
    assert session.server_info == server_info


class _GatedProcess(LSPProcess):
    """A process whose requests stay suspended until the test releases them."""

    def __init__(self) -> None:
        super().__init__(ProcessLaunchInfo(cmd=["stub-lsp-process"]))
        self.request_started = asyncio.Event()
        self.allow_response = asyncio.Event()
        self.stop_count = 0
        self.alive = True

    @property
    def is_alive(self) -> bool:
        return self.alive

    async def _send_request(self, method: str, params: t.Any = None) -> t.Any:
        self.request_started.set()
        await self.allow_response.wait()
        return None

    async def reset(self) -> None:
        return None

    async def stop(self) -> None:
        self.stop_count += 1
        self.alive = False


async def test_shutdown_waits_for_borrowed_operation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """A process borrowed by a running operation is not returned to the pool."""
    # The drain must outlast any real-time stall so the assertions below stay
    # event-gated rather than racing the production timeout.
    monkeypatch.setattr(session_module, "_INFLIGHT_DRAIN_TIMEOUT", 3_600.0)
    pool = LSPProcessPool(max_size=2)
    created: list[_GatedProcess] = []

    async def create_process() -> LSPProcess:
        process = _GatedProcess()
        created.append(process)
        return process

    try:
        leased = await pool.acquire(
            create_process, str(tmp_path), compatibility_key=("gated",)
        )
        process = created[0]
        session = Session(leased, MagicMock(), tmp_path, pool=pool)

        hover = asyncio.create_task(
            session.get_hover_info(lsp_types.Position(line=0, character=0))
        )
        await process.request_started.wait()

        shutdown = asyncio.create_task(session.shutdown())
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(asyncio.shield(shutdown), timeout=0.05)

        # The lease is revoked, but the process stays checked out: a successor
        # asking for the same process family must get a different process.
        assert pool.available_count == 0
        successor = await pool.acquire(
            create_process, str(tmp_path), compatibility_key=("gated",)
        )
        assert successor is not leased
        await pool.release(successor)

        process.allow_response.set()
        assert await hover is None
        await shutdown

        assert process.stop_count == 0, "a drained process is reusable"
        assert leased in pool._available
    finally:
        await pool.cleanup()


async def test_shutdown_discards_process_when_operation_never_drains(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    """A stuck operation poisons the process instead of returning it to the pool."""
    monkeypatch.setattr(session_module, "_INFLIGHT_DRAIN_TIMEOUT", 0.05)
    pool = LSPProcessPool(max_size=2)
    created: list[_GatedProcess] = []

    async def create_process() -> LSPProcess:
        process = _GatedProcess()
        created.append(process)
        return process

    hover: asyncio.Task[t.Any] | None = None
    try:
        leased = await pool.acquire(
            create_process, str(tmp_path), compatibility_key=("gated",)
        )
        process = created[0]
        session = Session(leased, MagicMock(), tmp_path, pool=pool)

        hover = asyncio.create_task(
            session.get_hover_info(lsp_types.Position(line=0, character=0))
        )
        await process.request_started.wait()

        with caplog.at_level(logging.WARNING, logger="lsp-types"):
            await session.shutdown()

        assert process.stop_count == 1
        assert pool.current_size == 0
        assert pool.available_count == 0
        assert leased not in pool._metadata
        assert any("borrowed" in record.getMessage() for record in caplog.records), (
            caplog.text
        )
    finally:
        # The stub never answers, so the stranded request is cancelled here; a
        # real process would have failed it when stop() closed the connection.
        if hover is not None:
            hover.cancel()
            await asyncio.gather(hover, return_exceptions=True)
        await pool.cleanup()


async def test_cancelled_shutdown_discards_borrowed_process(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Cancelling shutdown mid-drain still removes the process from the pool."""
    # The drain must outlast any real-time stall so cancel() always lands while
    # the shutdown task is still draining.
    monkeypatch.setattr(session_module, "_INFLIGHT_DRAIN_TIMEOUT", 3_600.0)
    pool = LSPProcessPool(max_size=2)
    created: list[_GatedProcess] = []

    async def create_process() -> LSPProcess:
        process = _GatedProcess()
        created.append(process)
        return process

    hover: asyncio.Task[t.Any] | None = None
    try:
        leased = await pool.acquire(
            create_process, str(tmp_path), compatibility_key=("gated",)
        )
        process = created[0]
        session = Session(leased, MagicMock(), tmp_path, pool=pool)

        hover = asyncio.create_task(
            session.get_hover_info(lsp_types.Position(line=0, character=0))
        )
        await process.request_started.wait()

        shutdown = asyncio.create_task(session.shutdown())
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(asyncio.shield(shutdown), timeout=0.05)

        shutdown.cancel()
        with pytest.raises(asyncio.CancelledError):
            await shutdown

        assert process.stop_count == 1
        assert pool.current_size == 0
        assert leased not in pool._metadata
    finally:
        if hover is not None:
            hover.cancel()
            await asyncio.gather(hover, return_exceptions=True)
        await pool.cleanup()


async def test_session_recycling_with_diagnostics(
    lsp_backend, backend_name, tmp_path: Path
):
    """Test that recycling properly clears old state"""

    pool = LSPProcessPool(max_size=1)

    try:
        # First session with error
        session1 = await lsp_types.Session.create(
            lsp_backend,
            base_path=tmp_path,
            initial_code="undefined_variable",
            pool=pool,
        )

        diagnostics = await session1.get_diagnostics()
        assert len(diagnostics) > 0  # Should have error

        await session1.shutdown()

        # Second session with valid code
        session2 = await lsp_types.Session.create(
            lsp_backend, base_path=tmp_path, initial_code="x = 42", pool=pool
        )

        diagnostics = await session2.get_diagnostics()
        assert len(diagnostics) == 0  # Should be clean

        await session2.shutdown()
    finally:
        await pool.cleanup()


async def test_session_recycling_reuses_process(lsp_backend, tmp_path: Path):
    """Sequential compatible sessions reuse the same pooled process."""
    pool = LSPProcessPool(max_size=1)

    try:
        first_session = await lsp_types.Session.create(
            lsp_backend,
            base_path=tmp_path,
            initial_code="first = True",
            pool=pool,
        )
        [pooled_process] = pool._active
        await first_session.shutdown()

        for i in range(3):
            session = await lsp_types.Session.create(
                lsp_backend,
                base_path=tmp_path,
                initial_code=f"value_{i} = {i}",
                pool=pool,
            )
            assert pool._active == {pooled_process}
            assert pool.available_count == 0
            await session.shutdown()
            assert list(pool._available) == [pooled_process]

    finally:
        await pool.cleanup()


# Pyrefly-specific configuration tests
async def test_pyrefly_session_with_config_options(tmp_path: Path):
    """Test Pyrefly session creation with various configuration options"""
    # Only run for Pyrefly backend
    backend = PyreflyBackend()

    # Test with verbose and threading options
    options: PyreflyConfig = {
        "verbose": True,
        "threads": 2,
        "indexing_mode": "lazy-non-blocking-background",
        "color": "always",
    }

    code = """\
def test_function(x: int) -> int:
    return x * 2

result = test_function(5)
"""

    session = await lsp_types.Session.create(
        backend, base_path=tmp_path, initial_code=code, options=options
    )

    # Verify session works with options
    hover_info = await session.get_hover_info(lsp_types.Position(line=0, character=4))
    assert hover_info is not None
    assert "test_function" in str(hover_info)

    # Check diagnostics
    diagnostics = await session.get_diagnostics()
    assert len(diagnostics) == 0, "Expected no diagnostics for valid code"

    await session.shutdown()


async def test_pyrefly_session_with_minimal_config(tmp_path: Path):
    """Test Pyrefly session with minimal configuration"""
    # Only run for Pyrefly backend
    backend = PyreflyBackend()
    from lsp_types.pyrefly.config_schema import Model as PyreflyConfig

    # Test with minimal options
    options: PyreflyConfig = {
        "verbose": False,
        "threads": 0,  # Auto-detect
    }

    code = "x = 42"

    session = await lsp_types.Session.create(
        backend, base_path=tmp_path, initial_code=code, options=options
    )

    # Basic functionality test
    diagnostics = await session.get_diagnostics()
    assert len(diagnostics) == 0, "Expected no diagnostics for simple valid code"

    await session.shutdown()


async def test_pyrefly_arbitrary_config_fields(tmp_path):
    """Test Pyrefly backend supports arbitrary configuration fields"""
    backend = PyreflyBackend()

    # Config with both known and arbitrary fields
    config: PyreflyConfig = {
        "verbose": True,
        "threads": 4,
    }

    config |= t.cast(
        PyreflyConfig,
        {
            "custom_field": "test_value",  # Arbitrary field
            "experimental_flag": True,  # Arbitrary field
            "nested_config": {  # Arbitrary nested field
                "mode": "test",
                "value": 42,
            },
        },
    )

    # Write config file
    backend.write_config(tmp_path, config)

    # Verify TOML file was created and contains all fields
    config_path = tmp_path / "pyrefly.toml"
    assert config_path.exists(), "Config file should be created"

    # Parse TOML to verify correctness
    import tomllib

    parsed = tomllib.loads(config_path.read_text())

    assert "verbose" not in parsed
    assert "threads" not in parsed

    # Verify arbitrary fields were serialized (now in kebab-case)
    assert parsed["custom-field"] == "test_value"
    assert parsed["experimental-flag"] is True

    # Verify nested config (keys converted to kebab-case)
    assert parsed["nested-config"]["mode"] == "test"
    assert parsed["nested-config"]["value"] == 42


async def test_pyrefly_comprehensive_config_options(tmp_path):
    """Test Pyrefly session with comprehensive configuration options"""
    backend = PyreflyBackend()
    from lsp_types.pyrefly.config_schema import Model as PyreflyConfig

    # Test comprehensive config covering all major categories
    options: PyreflyConfig = {
        # Core options
        "verbose": True,
        "threads": 4,
        "color": "always",
        # LSP options
        "indexing_mode": "lazy-blocking",
        "disable_type_errors_in_ide": False,
        # File selection
        "project_includes": ["**/*.py", "**/*.pyi"],
        "project_excludes": ["**/tests/**", "**/venv/**"],
        "use_ignore_files": True,
        # Python environment (USER REQUESTED)
        "search_path": ["./src", "./lib"],
        "python_version": "3.12.0",
        "python_platform": "linux",
        "site_package_path": ["./site-packages"],
        "disable_search_path_heuristics": False,
        # Type checking behavior
        "untyped_def_behavior": "check-and-infer-return-type",
        "infer_with_first_use": True,
        "ignore_errors_in_generated_code": True,
        "permissive_ignores": False,
        "enabled_ignores": ["type", "pyrefly"],
        # Import handling
        "ignore_missing_imports": ["external_*", "legacy_*"],
        "replace_imports_with_any": ["deprecated_module"],
        "ignore_missing_source": False,
        # Error configuration
        "errors": {
            "bad-assignment": False,
            "bad-return": True,
            "undefined-variable": True,
        },
        # Advanced
        "typeshed_path": "/custom/typeshed",
    }

    # Write config and verify TOML serialization
    backend.write_config(tmp_path, options)
    config_path = tmp_path / "pyrefly.toml"
    assert config_path.exists(), "Config file should be created"

    # Parse and verify fields
    import tomllib

    parsed = tomllib.loads(config_path.read_text())

    # Launch switches belong on the command line. Pyrefly warns about them in TOML.
    assert {"verbose", "threads", "color", "indexing-mode"}.isdisjoint(parsed)
    assert backend.create_process_launch_info(tmp_path, options).cmd == [
        "pyrefly",
        "lsp",
        "--verbose",
        "--threads",
        "4",
        "--color",
        "always",
        "--indexing-mode",
        "lazy-blocking",
    ]

    # Verify user-requested fields (now in kebab-case)
    assert parsed["search-path"] == ["./src", "./lib"]
    assert parsed["python-version"] == "3.12.0"
    assert parsed["python-platform"] == "linux"

    # Verify file selection (now in kebab-case)
    assert parsed["project-includes"] == ["**/*.py", "**/*.pyi"]
    assert parsed["project-excludes"] == ["**/tests/**", "**/venv/**"]

    # Verify type checking (now in kebab-case)
    assert parsed["untyped-def-behavior"] == "check-and-infer-return-type"
    assert parsed["infer-with-first-use"] is True

    # Verify error config (unchanged - dict keys not affected)
    assert parsed["errors"]["bad-assignment"] is False
    assert parsed["errors"]["bad-return"] is True

    # Verify import handling (now in kebab-case)
    assert parsed["ignore-missing-imports"] == ["external_*", "legacy_*"]
    assert parsed["replace-imports-with-any"] == ["deprecated_module"]


async def test_pyrefly_search_path_configuration():
    """Test that search_path configuration enables custom import resolution"""
    backend = PyreflyBackend()
    import tempfile

    from lsp_types.pyrefly.config_schema import Model as PyreflyConfig

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)

        # Create custom module directory outside base path
        lib_path = tmp_path / "custom_lib"
        lib_path.mkdir()
        (lib_path / "__init__.py").touch()

        # Create custom module
        custom_module = lib_path / "my_utils.py"
        custom_module.write_text("""
def helper_function(x: int) -> str:
    '''Convert int to string.'''
    return str(x)
""")

        # Code that imports from custom location
        code = """
from my_utils import helper_function

result = helper_function(42)
print(result)
"""

        # Configure with search_path pointing to lib directory
        options: PyreflyConfig = {
            "search_path": [str(lib_path)],
            "verbose": False,
        }

        session = await lsp_types.Session.create(
            backend,
            base_path=tmp_path,
            initial_code=code,
            options=options,
        )

        # Verify no import errors
        diagnostics = await session.get_diagnostics()
        import_errors = [
            d
            for d in diagnostics
            if "import" in _diagnostic_text(d).lower()
            or "module" in _diagnostic_text(d).lower()
        ]

        # Should succeed because search_path includes lib/
        assert len(import_errors) == 0, (
            f"Expected no import errors with search_path configured, got: {import_errors}"
        )

        await session.shutdown()


# ty-specific configuration tests
async def test_ty_session_with_config_options(tmp_path: Path):
    """Test ty session creation with various configuration options"""
    backend = TyBackend()

    options: TyConfig = {
        "environment": {
            "python_version": "3.12",
        },
        "rules": {
            "possibly-unresolved-reference": "warn",
        },
    }

    code = """\
def test_function(x: int) -> int:
    return x * 2

result = test_function(5)
"""
    session = await lsp_types.Session.create(
        backend, base_path=tmp_path, initial_code=code, options=options
    )

    hover_info = await session.get_hover_info(lsp_types.Position(line=0, character=4))
    assert hover_info is not None
    assert "test_function" in str(hover_info)

    diagnostics = await session.get_diagnostics()
    assert len(diagnostics) == 0, "Expected no diagnostics for valid code"

    await session.shutdown()


async def test_ty_nested_config_serialization(tmp_path: Path):
    """Test ty backend correctly serializes nested config sections"""
    backend = TyBackend()

    config: TyConfig = {
        "environment": {
            "python_version": "3.12",
            "extra_paths": ["./lib", "./src"],
            "python_platform": "linux",
        },
        "src": {
            "include": ["**/*.py"],
            "exclude": ["**/tests/**"],
            "respect_ignore_files": True,
        },
        "rules": {
            "unused-ignore-comment": "warn",
            "possibly-unresolved-reference": "error",
        },
        "terminal": {
            "output_format": "full",
            "error_on_warning": False,
        },
    }

    backend.write_config(tmp_path, config)

    # Verify TOML file
    import tomllib

    config_path = tmp_path / "ty.toml"
    assert config_path.exists()

    parsed = tomllib.loads(config_path.read_text())

    # Verify nested sections with kebab-case keys
    assert parsed["environment"]["python-version"] == "3.12"
    assert parsed["environment"]["extra-paths"] == ["./lib", "./src"]
    assert parsed["src"]["respect-ignore-files"] is True
    assert parsed["rules"]["unused-ignore-comment"] == "warn"
    assert parsed["terminal"]["output-format"] == "full"


async def test_ty_extra_paths_configuration(tmp_path: Path):
    """Test that extra_paths configuration enables custom import resolution"""
    backend = TyBackend()

    # Create custom module directory outside base path
    lib_path = tmp_path / "custom_lib"
    lib_path.mkdir()
    (lib_path / "__init__.py").touch()

    # Create custom module
    custom_module = lib_path / "my_utils.py"
    custom_module.write_text("""
def helper_function(x: int) -> str:
    '''Convert int to string.'''
    return str(x)
""")

    # Code that imports from custom location
    code = """
from my_utils import helper_function

result = helper_function(42)
print(result)
"""
    # Configure with extra_paths pointing to lib directory
    options: TyConfig = {
        "environment": {
            "extra_paths": [str(lib_path)],
        },
    }

    session = await lsp_types.Session.create(
        backend,
        base_path=tmp_path,
        initial_code=code,
        options=options,
    )

    # Verify no import errors
    diagnostics = await session.get_diagnostics()
    import_errors = [
        d
        for d in diagnostics
        if "import" in _diagnostic_text(d).lower()
        or "module" in _diagnostic_text(d).lower()
    ]

    # Should succeed because extra_paths includes lib/
    assert len(import_errors) == 0, (
        f"Expected no import errors with extra_paths configured, got: {import_errors}"
    )

    await session.shutdown()


async def test_zuban_empty_table_selects_default_mode(tmp_path: Path):
    """An empty [tool.zuban] overrides [tool.mypy] and selects `default` mode.

    This pins why `write_config` must write the table even when `options` is
    empty. Zuban picks its mode from the config file: [tool.mypy] alone forces
    the weaker Mypy-compatible mode, in which the bodies of untyped functions
    are not checked. Adding an empty [tool.zuban] flips it back to `default`.

    Note the discriminator is only observable through `zuban server` -- the
    `zuban check` subcommand pins `default` mode regardless of configuration,
    which is what made this caveat easy to mis-verify.
    """
    from lsp_types.zuban.backend import ZubanBackend

    class _NoWriteZubanBackend(ZubanBackend):
        """Lets the test own pyproject.toml instead of Session.create."""

        def write_config(self, base_path: Path, options) -> None:  # type: ignore[override]
            return None

    # An error in the body of an *untyped* function: reported in `default` mode,
    # not reported in Mypy-compatible mode.
    code = "def untyped(x):\n    y: int = 'nope'\n    return y\n"

    async def codes_for(config: str) -> set[str]:
        (tmp_path / "pyproject.toml").write_text(config)
        session = await lsp_types.Session.create(
            _NoWriteZubanBackend(), base_path=tmp_path, initial_code=code
        )
        try:
            return {str(d.get("code")) for d in await session.get_diagnostics()}
        finally:
            await session.shutdown()

    mypy_only = await codes_for("[tool.mypy]\n")
    with_empty_zuban = await codes_for("[tool.mypy]\n\n[tool.zuban]\n")

    assert "assignment" not in mypy_only, (
        f"[tool.mypy] alone should not check untyped bodies, got {mypy_only}"
    )
    assert "assignment" in with_empty_zuban, (
        f"empty [tool.zuban] should restore default mode, got {with_empty_zuban}"
    )
