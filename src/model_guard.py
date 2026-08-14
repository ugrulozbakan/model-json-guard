from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

@dataclass(frozen=True)
class FieldError:
    path: str
    message: str

    def as_dict(self) -> dict[str, str]:
        return {'path': self.path, 'message': self.message}

@dataclass(frozen=True)
class SchemaNode:
    type_name: str | None = None
    required: tuple[str, ...] = ()
    properties: dict[str, 'SchemaNode'] = field(default_factory=dict)
    items: 'SchemaNode | None' = None
    enum: tuple[Any, ...] = ()
    min_length: int | None = None
    max_length: int | None = None
    minimum: float | None = None
    maximum: float | None = None
    min_items: int | None = None
    max_items: int | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> 'SchemaNode':
        if not isinstance(data, dict):
            raise ValueError('schema node must be an object')
        type_name = data.get('type')
        if type_name is not None and not isinstance(type_name, str):
            raise ValueError('schema type must be a string')
        raw_properties = data.get('properties', {})
        if not isinstance(raw_properties, dict):
            raise ValueError('schema properties must be an object')
        raw_items = data.get('items')
        items = cls.from_dict(raw_items) if isinstance(raw_items, dict) else None
        required = data.get('required', ())
        if not isinstance(required, (list, tuple)) or not all(isinstance(item, str) for item in required):
            raise ValueError('schema required must be a string list')
        enum = data.get('enum', ())
        if not isinstance(enum, (list, tuple)):
            raise ValueError('schema enum must be a list')
        return cls(
            type_name=type_name,
            required=tuple(required),
            properties={name: cls.from_dict(value) for name, value in raw_properties.items()},
            items=items,
            enum=tuple(enum),
            min_length=_optional_int(data, 'minLength'),
            max_length=_optional_int(data, 'maxLength'),
            minimum=_optional_number(data, 'minimum'),
            maximum=_optional_number(data, 'maximum'),
            min_items=_optional_int(data, 'minItems'),
            max_items=_optional_int(data, 'maxItems'),
        )

def _optional_int(data: dict[str, Any], key: str) -> int | None:
    value = data.get(key)
    if value is None:
        return None
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f'{key} must be an integer')
    return value

def _optional_number(data: dict[str, Any], key: str) -> float | None:
    value = data.get(key)
    if value is None:
        return None
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ValueError(f'{key} must be a number')
    return float(value)

def _matches_type(value: Any, type_name: str) -> bool:
    if type_name == 'object':
        return isinstance(value, dict)
    if type_name == 'array':
        return isinstance(value, list)
    if type_name == 'string':
        return isinstance(value, str)
    if type_name == 'integer':
        return isinstance(value, int) and not isinstance(value, bool)
    if type_name == 'number':
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if type_name == 'boolean':
        return isinstance(value, bool)
    if type_name == 'null':
        return value is None
    return False

def validate(value: Any, node: SchemaNode, path: str = '$') -> list[FieldError]:
    errors: list[FieldError] = []
    if node.type_name is not None and not _matches_type(value, node.type_name):
        errors.append(FieldError(path, f'expected {node.type_name}'))
        return errors
    if node.enum and value not in node.enum:
        errors.append(FieldError(path, 'value not in enum'))
    if isinstance(value, str):
        if node.min_length is not None and len(value) < node.min_length:
            errors.append(FieldError(path, f'string shorter than {node.min_length}'))
        if node.max_length is not None and len(value) > node.max_length:
            errors.append(FieldError(path, f'string longer than {node.max_length}'))
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        if node.minimum is not None and value < node.minimum:
            errors.append(FieldError(path, f'number below {node.minimum}'))
        if node.maximum is not None and value > node.maximum:
            errors.append(FieldError(path, f'number above {node.maximum}'))
    if isinstance(value, list):
        if node.min_items is not None and len(value) < node.min_items:
            errors.append(FieldError(path, f'array shorter than {node.min_items}'))
        if node.max_items is not None and len(value) > node.max_items:
            errors.append(FieldError(path, f'array longer than {node.max_items}'))
        if node.items is not None:
            for index, item in enumerate(value):
                errors.extend(validate(item, node.items, f'{path}[{index}]'))
    if isinstance(value, dict):
        for key in node.required:
            if key not in value:
                errors.append(FieldError(f'{path}.{key}', 'missing required field'))
        for key, child in node.properties.items():
            if key in value:
                errors.extend(validate(value[key], child, f'{path}.{key}'))
    return errors

def load_schema(path: Path) -> SchemaNode:
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError('schema root must be an object')
    return SchemaNode.from_dict(data)
