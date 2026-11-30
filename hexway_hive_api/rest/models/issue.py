"""Pydantic model of a Hive issue."""

from typing import Optional, Union
from uuid import UUID

import pydantic


class Issue(pydantic.BaseModel):
    """A Hive issue.

    Built from an item of ``get_issues``: ``Issue(**item)``. Fields have snake_case
    names; Hive's camelCase names are accepted too.
    """

    id: Union[str, UUID] = pydantic.Field(default=None, alias='uuid')
    name: str
    status: str
    assets: Optional[list[dict]] = pydantic.Field(default=None)
    weakness_type: Optional[str] = pydantic.Field(default=None, alias='weaknessType')
    project_id: Optional[Union[str, UUID]] = pydantic.Field(default=None)

    cvss_score: Optional[float] = pydantic.Field(default=None, alias='cvssScore')
    cvss_vector: Optional[str] = pydantic.Field(default=None, alias='cvssVector')

    requests: Optional[list[dict]] = pydantic.Field(default=None)
    files: Optional[list[dict]] = pydantic.Field(default=None)

    additional_fields: Optional[dict] = pydantic.Field(default=None, alias='additionalFields')
    model_config = pydantic.ConfigDict(populate_by_name=True)
