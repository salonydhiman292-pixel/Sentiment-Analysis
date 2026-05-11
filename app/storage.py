from __future__ import annotations

import json
import uuid
from dataclasses import asdict
from pathlib import Path

from app.sentiment import AnalysisResult


class WorkspaceStorage:
    def __init__(self, base_dir: Path) -> None:
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def save_run(self, result: AnalysisResult) -> str:
        run_id = uuid.uuid4().hex
        run_dir = self.base_dir / run_id
        run_dir.mkdir(parents=True, exist_ok=True)

        (run_dir / "result.json").write_text(json.dumps(result.to_json(), indent=2), encoding="utf-8")
        (run_dir / "wordcloud.png").write_bytes(result.artifacts["wordcloud.png"])
        (run_dir / "sentiment_distribution.png").write_bytes(result.artifacts["sentiment_distribution.png"])

        return run_id

    def get_artifact_path(self, run_id: str, name: str) -> Path:
        path = (self.base_dir / run_id / name).resolve()
        if self.base_dir.resolve() not in path.parents:
            raise ValueError("Invalid run id/path.")
        return path

    def load_result_json(self, run_id: str) -> dict:
        path = (self.base_dir / run_id / "result.json").resolve()
        if not path.exists():
            raise FileNotFoundError("Result not found.")
        return json.loads(path.read_text(encoding="utf-8"))

