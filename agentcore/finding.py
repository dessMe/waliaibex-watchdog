# Structured finding record. Every scan produces these. The report
# module renders them to Markdown.

from __future__ import annotations
import hashlib, time                                  # ID hash and timestamp.
from dataclasses import dataclass, field, asdict      # Dataclass plumbing.


@dataclass
class Finding:
    # Core fields every finding has.
    type: str                    # "sensitive_exposure", "known_cve", etc.
    target: str                  # Domain or hostname.
    evidence: str                # Human-readable proof (status, size, etc).
    severity: str = "info"       # critical / high / medium / low / info

    # Optional fields. Filled when known.
    url: str | None = None
    request: dict | None = None
    response: dict | None = None
    cve: str | None = None
    notes: str | None = None

    # Auto-populated.
    discovered_at: float = field(default_factory=time.time)
    id: str = ""

    def __post_init__(self):
        # Deterministic ID from type + URL + evidence. Two runs against
        # the same target produce the same ID, so duplicates can be
        # filtered by keeping only the first occurrence.
        if not self.id:
            h = hashlib.sha256(
                f"{self.type}|{self.url or self.target}|{self.evidence}".encode()
            ).hexdigest()[:12]
            self.id = h

    def to_dict(self):
        # Serialize for JSON output.
        return asdict(self)
