"""Request body models (SEC-50, PLT-028).

Strict mode refuses a UUID, date, datetime, Decimal or enum sent as a JSON
string. The first body that needs one adds a shared field type that accepts only
a JSON string in the right format; `StrictModel` itself is never loosened.
"""

from pydantic import BaseModel, ConfigDict


class StrictModel(BaseModel):
    """The base of every request body model: no unknown fields, no conversion."""

    model_config = ConfigDict(strict=True, extra="forbid")
