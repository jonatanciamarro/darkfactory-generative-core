
import json
from pathlib import Path

from src.factory import runninghub_bot as rb


def test_load_next_pending_minimax_prompt_returns_typed_model(tmp_path: Path, monkeypatch) -> None:
    q = tmp_path / "q.json"
    q.write_text(json.dumps([{"status":"pending","prompt":"hello"}]), encoding="utf-8")
    monkeypatch.setattr(rb, "MINIMAX_T2V_QUEUE_FILE", q)
    item = rb._load_next_pending_minimax_prompt()
    assert item is not None
    assert type(item).__name__ == "MinimaxPendingPrompt"
    assert item.prompt == "hello"
    assert item["index"] == 0
