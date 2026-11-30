"""Pydantic model of a Hive project."""
from typing import Optional, Union, Any
from uuid import UUID

import pydantic


class Project(pydantic.BaseModel):
    """A Hive project.

    Built from the answer of ``get_project``: ``Project(**answer, id=answer["projectId"])``.
    Fields have snake_case names; Hive's camelCase names are accepted too.
    """

    id: Union[UUID, str]
    group_id: Union[UUID, str] = pydantic.Field(alias='projectGroupId')
    description: Optional[str] = pydantic.Field(default=None, alias='projectDescription')
    name: str = pydantic.Field(alias='projectName')
    start_date: str = pydantic.Field(alias='projectStartDate')
    end_date: str = pydantic.Field(alias='projectEndDate')
    data: Optional[dict] = pydantic.Field(default=None)

    model_config = pydantic.ConfigDict(populate_by_name=True)

    @pydantic.model_validator(mode='before')
    def preparing(cls, values: Any) -> Any:
        """Take ``projectGroupId`` from the nested ``group`` unless it is given."""
        if isinstance(values, dict) and 'projectGroupId' not in values and 'group_id' not in values:
            group = values.get('group')
            if isinstance(group, dict) and 'id' in group:
                values = {**values, 'projectGroupId': group['id']}
        return values

    @pydantic.model_serializer(when_used='always')
    def serialize(self) -> dict:
        """Return the project in Hive's format: camelCase names, no ``id``."""
        return {
            'projectName': self.name,
            'projectDescription': self.description,
            'projectStartDate': self.start_date,
            'projectEndDate': self.end_date,
            'projectGroupId': self.group_id,
            'data': self.data
        }
