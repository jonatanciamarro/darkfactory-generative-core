"""IMP-0036 / ADR-028 Fatia 1 — contracts for the DarkFactory agent-native surface.

RED first: ``src.agent_surface`` does not exist yet. These tests pin the
immutable tool contracts that the domain CLI (Fatia 2) and the DarkFactory MCP
server (Fatia 3) must consume:

- ``ToolSpec``: declarative, frozen tool metadata with strict input schema and
  mutation classification (read-only by default at the surface level).
- ``ToolError`` / ``ToolResult``: deterministic envelope with fail-closed
  invariants (never ``ok=True`` with an error, never ``ok=False`` without one).
- ``ToolCatalog``: duplicate-free, deterministically ordered registry that can
  be serialized into MCP ``tools/list`` payloads.
"""

from __future__ import annotations

import copy

import pytest
from pydantic import BaseModel, ConfigDict, ValidationError

from src.agent_surface import (
    SCHEMA_VERSION,
    TOOL_NAME_PATTERN,
    SideEffect,
    ToolCatalog,
    ToolDomain,
    ToolError,
    ToolErrorCode,
    ToolResult,
    ToolSpec,
    tool_error,
    tool_ok,
)

INPUT_SCHEMA = {
    "type": "object",
    "properties": {"episode_code": {"type": "string"}},
    "additionalProperties": False,
}


def _spec(
    name: str = "editorial_qa_run",
    *,
    side_effect: SideEffect = SideEffect.READ_ONLY,
    domain: ToolDomain = ToolDomain.EDITORIAL,
) -> ToolSpec:
    return ToolSpec(
        name=name,
        description="Roda o gate editorial deterministico em um episodio.",
        domain=domain,
        side_effect=side_effect,
        input_schema=INPUT_SCHEMA,
    )


# ---------------------------------------------------------------------------
# ToolSpec
# ---------------------------------------------------------------------------


def test_tool_spec_is_frozen_and_forbids_extra_fields():
    spec = _spec()

    with pytest.raises(ValidationError):
        spec.name = "other_tool"  # type: ignore[misc]

    with pytest.raises(ValidationError):
        ToolSpec(
            name="editorial_qa_run",
            description="Descricao valida.",
            domain=ToolDomain.EDITORIAL,
            side_effect=SideEffect.READ_ONLY,
            input_schema=INPUT_SCHEMA,
            unexpected_field=True,  # type: ignore[call-arg]
        )


@pytest.mark.parametrize(
    "bad_name",
    ["", "FlowAudit", "flow-audit", "1flow", "flow audit", "flow.audit", "a" * 65],
)
def test_tool_spec_rejects_invalid_names(bad_name: str):
    with pytest.raises(ValidationError):
        _spec(bad_name)


@pytest.mark.parametrize("good_name", ["ab", "flow_audit_inventory", "t1", "a" * 64])
def test_tool_spec_accepts_snake_case_names(good_name: str):
    spec = _spec(good_name)
    assert spec.name == good_name
    assert TOOL_NAME_PATTERN


def test_tool_spec_rejects_trailing_newline_name():
    with pytest.raises(ValidationError):
        _spec("flow_audit\n")


@pytest.mark.parametrize(
    "bad_schema",
    [
        {"type": "array"},
        {"type": "object"},
        {"type": "object", "properties": ["not", "a", "dict"]},
        {"properties": {}},
        "not-a-dict",
    ],
)
def test_tool_spec_requires_object_input_schema(bad_schema):
    with pytest.raises(ValidationError):
        ToolSpec(
            name="editorial_qa_run",
            description="Descricao valida.",
            domain=ToolDomain.EDITORIAL,
            side_effect=SideEffect.READ_ONLY,
            input_schema=bad_schema,  # type: ignore[arg-type]
        )


@pytest.mark.parametrize("bad_description", ["", "   ", "\n\t "])
def test_tool_spec_rejects_blank_description(bad_description: str):
    with pytest.raises(ValidationError):
        ToolSpec(
            name="editorial_qa_run",
            description=bad_description,
            domain=ToolDomain.EDITORIAL,
            side_effect=SideEffect.READ_ONLY,
            input_schema=INPUT_SCHEMA,
        )


def test_tool_spec_trims_description_whitespace():
    spec = ToolSpec(
        name="editorial_qa_run",
        description="  Gate editorial deterministico.  ",
        domain=ToolDomain.EDITORIAL,
        side_effect=SideEffect.READ_ONLY,
        input_schema=INPUT_SCHEMA,
    )
    assert spec.description == "Gate editorial deterministico."


def test_tool_spec_mutation_classification():
    read_only = _spec(side_effect=SideEffect.READ_ONLY)
    local_write = _spec(side_effect=SideEffect.LOCAL_WRITE)
    external = _spec(side_effect=SideEffect.EXTERNAL_ACTION)

    assert read_only.mutating is False
    assert read_only.needs_mutation_opt_in is False
    assert local_write.mutating is True
    assert local_write.needs_mutation_opt_in is True
    assert external.mutating is True
    assert external.needs_mutation_opt_in is True


def test_tool_spec_from_model_derives_json_schema():
    class _ResearchRequest(BaseModel):
        model_config = ConfigDict(extra="forbid")

        episode_code: str
        depth: int = 1

    spec = ToolSpec.from_model(
        name="research_run",
        description="Executa pesquisa grounded para um episodio.",
        domain=ToolDomain.RESEARCH,
        side_effect=SideEffect.LOCAL_WRITE,
        model=_ResearchRequest,
    )

    schema = spec.input_schema
    assert schema["type"] == "object"
    assert set(schema["properties"]) == {"episode_code", "depth"}
    assert schema["additionalProperties"] is False
    assert schema["required"] == ["episode_code"]
    assert spec.mutating is True


def test_tool_spec_from_model_rejects_non_pydantic_models():
    with pytest.raises(TypeError):
        ToolSpec.from_model(
            name="research_run",
            description="Executa pesquisa grounded.",
            domain=ToolDomain.RESEARCH,
            side_effect=SideEffect.READ_ONLY,
            model=dict,  # type: ignore[arg-type]
        )

    with pytest.raises(TypeError):
        ToolSpec.from_model(
            name="research_run",
            description="Executa pesquisa grounded.",
            domain=ToolDomain.RESEARCH,
            side_effect=SideEffect.READ_ONLY,
            model=object(),  # type: ignore[arg-type]
        )


def test_tool_spec_to_mcp_tool_shape_and_annotations():
    read_only = _spec(side_effect=SideEffect.READ_ONLY).to_mcp_tool()
    assert read_only == {
        "name": "editorial_qa_run",
        "description": "Roda o gate editorial deterministico em um episodio.",
        "inputSchema": INPUT_SCHEMA,
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "openWorldHint": False,
        },
    }

    local_write = _spec(
        name="motion_compile", side_effect=SideEffect.LOCAL_WRITE
    ).to_mcp_tool()
    assert local_write["annotations"] == {
        "readOnlyHint": False,
        "destructiveHint": True,
        "openWorldHint": False,
    }

    external = _spec(
        name="flow_generate_scene", side_effect=SideEffect.EXTERNAL_ACTION
    ).to_mcp_tool()
    assert external["annotations"] == {
        "readOnlyHint": False,
        "destructiveHint": True,
        "openWorldHint": True,
    }

    # The MCP payload must not alias the frozen spec's input schema.
    read_only["inputSchema"]["properties"]["injected"] = {"type": "string"}
    assert "injected" not in _spec().input_schema["properties"]


# ---------------------------------------------------------------------------
# ToolError / ToolResult
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "code",
    [
        ToolErrorCode.INVALID_INPUT,
        ToolErrorCode.NOT_ALLOWED,
        ToolErrorCode.NOT_FOUND,
        ToolErrorCode.CONFLICT,
    ],
)
def test_tool_error_rejects_retryable_for_deterministic_codes(code: ToolErrorCode):
    with pytest.raises(ValidationError):
        ToolError(code=code, message="falha deterministica", retryable=True)

    err = ToolError(code=code, message="falha deterministica")
    assert err.retryable is False


@pytest.mark.parametrize(
    "code",
    [
        ToolErrorCode.TIMEOUT,
        ToolErrorCode.UPSTREAM_ERROR,
        ToolErrorCode.INTERNAL_ERROR,
    ],
)
def test_tool_error_allows_retryable_for_transient_codes(code: ToolErrorCode):
    err = ToolError(code=code, message="falha transitoria", retryable=True)
    assert err.retryable is True
    assert err.model_dump(mode="json")["code"] == code.value


@pytest.mark.parametrize("bad_message", ["", "   "])
def test_tool_error_rejects_blank_message(bad_message: str):
    with pytest.raises(ValidationError):
        ToolError(code=ToolErrorCode.INVALID_INPUT, message=bad_message)


def test_tool_error_is_frozen_and_forbids_extra_fields():
    err = ToolError(code=ToolErrorCode.NOT_FOUND, message="episodio ausente")

    with pytest.raises(ValidationError):
        err.retryable = True  # type: ignore[misc]

    with pytest.raises(ValidationError):
        ToolError(
            code=ToolErrorCode.NOT_FOUND,
            message="episodio ausente",
            extra="nope",  # type: ignore[call-arg]
        )


def test_tool_result_invariants():
    with pytest.raises(ValidationError):
        ToolResult(
            tool="editorial_qa_run",
            ok=True,
            error=ToolError(code=ToolErrorCode.INTERNAL_ERROR, message="x"),
        )

    with pytest.raises(ValidationError):
        ToolResult(tool="editorial_qa_run", ok=False)

    with pytest.raises(ValidationError):
        ToolResult(tool="editorial_qa_run", ok=False, data={"passed": True})

    with pytest.raises(ValidationError):
        ToolResult(tool="editorial_qa_run", ok=False, data={"passed": True})

    ok_without_data = ToolResult(tool="audio_master", ok=True)
    assert ok_without_data.data is None
    assert ok_without_data.error is None

    failed = ToolResult(
        tool="audio_master",
        ok=False,
        error=ToolError(code=ToolErrorCode.TIMEOUT, message="ffmpeg timeout"),
    )
    assert failed.data is None
    assert failed.error is not None


def test_tool_result_rejects_invalid_tool_names():
    with pytest.raises(ValidationError):
        ToolResult(tool="EditorialQA", ok=True)


def test_tool_result_is_frozen_and_forbids_extra_fields():
    result = tool_ok("editorial_qa_run", {"passed": True})

    with pytest.raises(ValidationError):
        result.ok = False  # type: ignore[misc]

    with pytest.raises(ValidationError):
        ToolResult(
            tool="editorial_qa_run",
            ok=True,
            unknown="field",  # type: ignore[call-arg]
        )


def test_tool_result_envelope_is_deterministic_and_roundtrips():
    result = tool_ok("editorial_qa_run", {"passed": True, "issues": []})
    envelope = result.to_envelope()

    assert list(envelope) == ["schema_version", "tool", "ok", "data"]
    assert envelope == {
        "schema_version": SCHEMA_VERSION,
        "tool": "editorial_qa_run",
        "ok": True,
        "data": {"passed": True, "issues": []},
    }
    assert ToolResult.model_validate(envelope) == result

    empty_envelope = tool_ok("audio_master").to_envelope()
    assert list(empty_envelope) == ["schema_version", "tool", "ok"]
    assert "data" not in empty_envelope
    assert ToolResult.model_validate(empty_envelope) == tool_ok("audio_master")

    error_envelope = tool_error(
        "audio_master",
        ToolErrorCode.TIMEOUT,
        "ffmpeg timeout",
        retryable=True,
    ).to_envelope()
    assert list(error_envelope) == ["schema_version", "tool", "ok", "error"]
    assert error_envelope["ok"] is False
    assert "data" not in error_envelope
    assert error_envelope["error"] == {
        "code": "timeout",
        "message": "ffmpeg timeout",
        "retryable": True,
        "details": {},
    }
    rebuilt = ToolResult.model_validate(error_envelope)
    assert rebuilt.ok is False
    assert rebuilt.error is not None
    assert rebuilt.error.code is ToolErrorCode.TIMEOUT


def test_tool_error_helper_defaults_and_details():
    result = tool_error(
        "flow_sync_clips",
        ToolErrorCode.NOT_ALLOWED,
        "mutacoes exigem allow_mutations=True",
        details={"tool": "flow_sync_clips"},
    )
    assert result.ok is False
    assert result.error is not None
    assert result.error.code is ToolErrorCode.NOT_ALLOWED
    assert result.error.retryable is False
    assert result.error.details == {"tool": "flow_sync_clips"}


# ---------------------------------------------------------------------------
# ToolCatalog
# ---------------------------------------------------------------------------


def test_tool_catalog_rejects_duplicate_names():
    spec = _spec("editorial_qa_run")
    with pytest.raises(ValidationError):
        ToolCatalog(tools=(spec, spec))


def test_tool_catalog_orders_deterministically_and_serializes_mcp():
    zeta = _spec("z_tool", domain=ToolDomain.SYSTEM)
    alpha = _spec("a_tool", domain=ToolDomain.RESEARCH)
    catalog = ToolCatalog(tools=(zeta, alpha))

    assert catalog.names() == ("a_tool", "z_tool")
    assert len(catalog) == 2
    assert catalog.get("z_tool") == zeta
    assert catalog.get("missing_tool") is None

    mcp_tools = catalog.to_mcp_tools()
    assert [tool["name"] for tool in mcp_tools] == ["a_tool", "z_tool"]
    assert all("inputSchema" in tool for tool in mcp_tools)

    with pytest.raises(ValidationError):
        catalog.tools = ()  # type: ignore[misc]


def test_tool_catalog_accepts_empty_and_default():
    empty = ToolCatalog()
    assert empty.names() == ()
    assert len(empty) == 0
    assert empty.to_mcp_tools() == []


def test_schema_version_is_pinned_and_envelope_rejects_other_versions():
    assert SCHEMA_VERSION == "1.0"

    with pytest.raises(ValidationError):
        ToolResult(tool="editorial_qa_run", ok=True, schema_version="9.9")


def test_public_surface_exports_and_input_schema_copy_is_isolated():
    import src.agent_surface as surface

    for name in [
        "SCHEMA_VERSION",
        "TOOL_NAME_PATTERN",
        "SideEffect",
        "ToolCatalog",
        "ToolDomain",
        "ToolError",
        "ToolErrorCode",
        "ToolResult",
        "ToolSpec",
        "tool_error",
        "tool_ok",
    ]:
        assert name in surface.__all__
        assert hasattr(surface, name)

    original = copy.deepcopy(INPUT_SCHEMA)
    spec = _spec()
    dumped = spec.to_mcp_tool()
    dumped["inputSchema"]["properties"].clear()
    assert spec.input_schema == original
