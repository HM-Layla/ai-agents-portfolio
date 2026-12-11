"""Turn plain Python functions into Claude tool definitions.

    @tool
    def get_order(order_id: str) -> str:
        '''Look up an order by its id.'''

Type hints become a strict JSON schema; the docstring becomes the description.
"""
from __future__ import annotations

import inspect
import json
import typing
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

_PY_TO_JSON = {str: "string", int: "integer", float: "number", bool: "boolean"}


def _json_type(annotation: Any) -> dict[str, Any]:
    origin = typing.get_origin(annotation)
    if origin is list:
        (item,) = typing.get_args(annotation) or (str,)
        return {"type": "array", "items": _json_type(item)}
    if origin is typing.Literal:
        return {"type": "string", "enum": list(typing.get_args(annotation))}
    if annotation in _PY_TO_JSON:
        return {"type": _PY_TO_JSON[annotation]}
    raise TypeError(f"Unsupported tool parameter type: {annotation!r}")


@dataclass
class Tool:
    fn: Callable[..., Any]
    name: str
    description: str
    input_schema: dict[str, Any]
    requires_approval: bool = False
    _hints: dict[str, Any] = field(default_factory=dict, repr=False)

    def to_api(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
            "strict": True,
        }

    def validate(self, args: dict[str, Any]) -> None:
        """Defensive validation: never run a tool on malformed model output."""
        props = self.input_schema["properties"]
        missing = [k for k in self.input_schema["required"] if k not in args]
        extra = [k for k in args if k not in props]
        if missing or extra:
            raise ValueError(f"Invalid arguments. Missing: {missing}, unexpected: {extra}")

    def __call__(self, **kwargs: Any) -> str:
        self.validate(kwargs)
        result = self.fn(**kwargs)
        return result if isinstance(result, str) else json.dumps(result, default=str)


def tool(fn: Callable[..., Any] | None = None, *, requires_approval: bool = False):
    """Decorator. `requires_approval=True` routes the call through a human-in-the-loop gate."""

    def wrap(f: Callable[..., Any]) -> Tool:
        hints = typing.get_type_hints(f)
        hints.pop("return", None)
        sig = inspect.signature(f)
        properties = {name: _json_type(hints[name]) for name in sig.parameters}
        return Tool(
            fn=f,
            name=f.__name__,
            description=inspect.cleandoc(f.__doc__ or f.__name__),
            input_schema={
                "type": "object",
                "properties": properties,
                # strict mode: every property is required, nothing else allowed
                "required": list(properties),
                "additionalProperties": False,
            },
            requires_approval=requires_approval,
            _hints=hints,
        )

    return wrap(fn) if fn is not None else wrap
