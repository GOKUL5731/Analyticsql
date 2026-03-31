import json
from pathlib import Path


class SessionManager:
    def __init__(self, session_dir: str = "analyticsql_agent/sessions") -> None:
        self.session_dir = Path(session_dir)
        self.session_dir.mkdir(parents=True, exist_ok=True)

    def save(self, session_name: str, payload: dict) -> Path:
        path = self.session_dir / f"{session_name}.json"
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return path

    def load(self, session_name: str) -> dict:
        path = self.session_dir / f"{session_name}.json"
        return json.loads(path.read_text(encoding="utf-8"))
