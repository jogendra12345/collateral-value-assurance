"""`ObjectStorage` port (CVA-SPEC §8.2, PLT-003)."""

from typing import Protocol


class ObjectStorage(Protocol):
    """Stored objects: PDFs, page images, source documents and audit anchor files
    (CVA-SPEC §8.3, ADR-0005, D-19).

    No methods yet: they are added by the first change that uses this port.
    """
