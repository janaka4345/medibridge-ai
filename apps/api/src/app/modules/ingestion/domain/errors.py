class IngestionDomainError(Exception):
    """Base error for the ingestion module."""


class DataSourceNotFoundError(IngestionDomainError):
    """Raised when a Data Source does not exist."""


class DuplicateDataSourceError(IngestionDomainError):
    """Raised when a Data Source code already exists."""


class DataSourceNotApprovedError(IngestionDomainError):
    """Raised when attempting to dispatch a Data Source without approved legal clearance."""


class CrawlRunNotFoundError(IngestionDomainError):
    """Raised when a Crawl Run does not exist."""


class StagedChangeNotFoundError(IngestionDomainError):
    """Raised when a Staged Change does not exist."""


class InvalidIngestionStateError(IngestionDomainError):
    """Raised when an invalid ingestion or review state transition is attempted."""
