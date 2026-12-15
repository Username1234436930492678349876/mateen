"""Server configuration (environment variables / CLI).  Safe defaults: localhost only."""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load_env_file(path: Path) -> list[str]:
    """Read KEY=VALUE lines from a ``.env`` file into os.environ (existing variables win).

    Only ``MATEEN_*`` keys are accepted.  Returns the keys that were set.  Deliberately tiny:
    no interpolation, no export syntax, ``#`` starts a comment line.
    """
    if not path.is_file():
        return []
    set_keys: list[str] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = (x.strip() for x in line.split("=", 1))
        if not key.startswith("MATEEN_"):
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key not in os.environ:
            os.environ[key] = value
            set_keys.append(key)
    return set_keys


@dataclass
class Settings:
    host: str = "127.0.0.1"          # loopback only by default
    port: int = 8765
    data_dir: Path = field(default_factory=lambda: ROOT / "userdata")
    matn_dir: Path = field(default_factory=lambda: ROOT / "data" / "matn")
    web_dir: Path = field(default_factory=lambda: ROOT / "web")
    engine: str = "faster-whisper"    # faster-whisper | nemo | none
    model: str = "large-v3-turbo"
    device: str = "auto"
    compute_type: str = "auto"
    beam_size: int = 3
    # Where speech models are cached (scripts/download-model.ps1 puts them here).  Using a fixed
    # project folder by default means running `python -m mateen_server` directly finds the model
    # downloaded by the script instead of fetching a second copy into the Hugging Face cache.
    model_dir: Path | None = field(default_factory=lambda: ROOT / "models")
    local_files_only: bool = False
    token: str = ""

    @classmethod
    def from_env(cls) -> Settings:
        s = cls()
        e = os.environ
        s.host = e.get("MATEEN_HOST", s.host)
        s.port = int(e.get("MATEEN_PORT", s.port))
        if e.get("MATEEN_DATA_DIR"):
            s.data_dir = Path(e["MATEEN_DATA_DIR"])
        s.engine = e.get("MATEEN_ENGINE", s.engine)
        s.model = e.get("MATEEN_MODEL", s.model)
        s.device = e.get("MATEEN_DEVICE", s.device)
        s.compute_type = e.get("MATEEN_COMPUTE_TYPE", s.compute_type)
        s.beam_size = int(e.get("MATEEN_BEAM_SIZE", s.beam_size))
        if e.get("MATEEN_MODEL_DIR"):
            s.model_dir = Path(e["MATEEN_MODEL_DIR"])
        s.local_files_only = e.get("MATEEN_OFFLINE", "0") == "1"
        return s

    def ensure_token(self) -> str:
        """Random access token stored in the data dir; required by every API/WebSocket call."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        p = self.data_dir / "access_token.txt"
        if p.exists():
            self.token = p.read_text(encoding="utf-8").strip()
        if not self.token:
            self.token = secrets.token_urlsafe(18)
            p.write_text(self.token, encoding="utf-8")
        return self.token

    @property
    def imports_dir(self) -> Path:
        return self.data_dir / "imports"

    @property
    def audio_dir(self) -> Path:
        return self.data_dir / "audio"
