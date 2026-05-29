from __future__ import annotations


class CgError(Exception):
    """Base for every domain-level error in cg."""


class ConfigError(CgError):
    pass


class IngestError(CgError):
    pass


class RateLimited(IngestError):
    def __init__(self, retry_after: int | None = None):
        super().__init__(f"GitHub rate limited (retry_after={retry_after})")
        self.retry_after = retry_after


class NotFound(IngestError):
    def __init__(self, resource: str):
        super().__init__(f"Not found: {resource}")
        self.resource = resource


class NetworkError(IngestError):
    def __init__(self, cause: Exception):
        super().__init__(f"Network error: {cause}")
        self.cause = cause


class AssembleError(CgError):
    pass


class MissingTimeline(AssembleError):
    def __init__(self, issue_id: int):
        super().__init__(f"Missing timeline for issue {issue_id}")
        self.issue_id = issue_id


class AmbiguousLinkage(AssembleError):
    def __init__(self, issue_id: int, candidates: list[int]):
        super().__init__(f"Ambiguous PR linkage for issue {issue_id}: {candidates}")
        self.issue_id = issue_id
        self.candidates = candidates


class ExtractorFailure(AssembleError):
    def __init__(self, stage: str, cause: Exception | None = None):
        super().__init__(f"Extractor stage failed: {stage} ({cause})")
        self.stage = stage
        self.cause = cause


class PersistError(CgError):
    pass


class MigrationError(PersistError):
    pass


class WriteConflict(PersistError):
    pass
