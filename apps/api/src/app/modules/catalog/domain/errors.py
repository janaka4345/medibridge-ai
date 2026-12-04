class CatalogDomainError(Exception):
    """Base error for catalog domain rule violations."""


class SpecialtyNotFoundError(CatalogDomainError):
    """Raised when a referenced specialty does not exist."""


class HospitalNotFoundError(CatalogDomainError):
    """Raised when a referenced hospital does not exist."""


class DoctorNotFoundError(CatalogDomainError):
    """Raised when a referenced doctor does not exist."""


class AffiliationNotFoundError(CatalogDomainError):
    """Raised when a referenced doctor-hospital affiliation does not exist."""


class ScheduleNotFoundError(CatalogDomainError):
    """Raised when a referenced published schedule does not exist."""


class DuplicateCatalogRecordError(CatalogDomainError):
    """Raised when a unique catalog constraint would be violated."""


class InvalidCatalogStateError(CatalogDomainError):
    """Raised when an invalid catalog state transition is attempted."""
