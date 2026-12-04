
from typing import Any, Dict

class SchemaValidator:

    @classmethod
    def validate(cls, data: Dict[str, Any], schema: Dict[str, Any]) -> bool:
        if not isinstance(data, dict):
            return False
        req = schema.get("required", [])
        for r in req:
            if r not in data:
                return False
        return True
