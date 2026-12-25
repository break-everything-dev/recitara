"""Settings by their names: what there is, what each one does, and what may be chosen.

A setting is described once, where it is defined: ``Field(description=…)``, its limits, and in
``json_schema_extra`` its ``unit``, the ``choices`` for a number, or what it ``accepts`` where the
type cannot say. Everything here is read from there, for the settings of a book and for the
defaults alike, so a new field shows up by itself wherever settings are shown.
"""

import types
from collections.abc import Collection, Iterator, Mapping
from difflib import get_close_matches
from enum import Enum, StrEnum
from typing import Any, Union, get_args, get_origin

from pydantic import Field, JsonValue, TypeAdapter, ValidationError
from pydantic.fields import FieldInfo

from recitara.contract.errors import InvalidChangeError
from recitara.contract.services import Preferences
from recitara.domain.base import Model
from recitara.domain.book import BookMetadata
from recitara.domain.settings import ProductionSettings

_YES = frozenset({"on", "yes", "true", "1"})
_NO = frozenset({"off", "no", "false", "0"})


class SettingKind(StrEnum):
    """What a setting is chosen with."""

    SWITCH = "switch"
    CHOICE = "choice"
    """One of ``choices``."""
    CHOICES = "choices"
    """Any number of ``choices``, but at least one."""
    NUMBER = "number"
    TEXT = "text"


class Setting(Model):
    """One thing that can be chosen, and all a person needs to choose it."""

    name: str = Field(description="As in `pauses.sentence`")
    value: JsonValue
    default: JsonValue
    changed: bool = Field(description="Whether the value differs from the default")
    about: str = Field(description="What it does, in words for a listener")
    accepts: str = Field(description="What may be chosen, in words")
    kind: SettingKind
    choices: tuple[str, ...] = ()
    least: float | None = None
    most: float | None = None
    unit: str = Field(default="", description="`share` is a part of 1, best shown in per cent")


# --- What there is -------------------------------------------------------------------------


def list_settings(values: Model, defaults: Model) -> tuple[Setting, ...]:
    """Describe every setting in ``values``, those inside of groups included."""
    return tuple(_described(name, field, values, defaults) for name, field in _fields(type(values)))


def setting_names(model: type[Model]) -> tuple[str, ...]:
    """Return the names of all settings, such as ``pauses.sentence``."""
    return tuple(name for name, _ in _fields(model))


def names_meant(model: type[Model], name: str) -> tuple[str, ...]:
    """Return the setting of this name, or all those of the group that is called so."""
    found = tuple(n for n in setting_names(model) if n == name or n.startswith(f"{name}."))
    if not found:
        raise _unknown(model, name)
    return found


def book_defaults(metadata: BookMetadata, preferences: Preferences) -> ProductionSettings:
    """Return the settings a book starts out with."""
    return ProductionSettings(engine=preferences.engine, language=metadata.language or "en")


def value_of(values: Model, name: str) -> JsonValue:
    """Return one setting as plain data."""
    found: JsonValue = values.model_dump(mode="json")
    for part in name.split("."):
        assert isinstance(found, dict)
        found = found[part]
    return found


def in_words(value: JsonValue) -> str:
    """Write a value the way ``understand`` reads it."""
    match value:
        case None:
            return ""
        case bool():
            return "on" if value else "off"
        case float():
            return f"{value:g}"
        case list():
            return ",".join(map(in_words, value))
    return str(value)


# --- What somebody chooses -----------------------------------------------------------------


def understand(model: type[Model], name: str, text: str) -> JsonValue:
    """Turn what a person typed for a setting into its value.

    Raises ``InvalidChangeError`` with a sentence that says what would have been right.
    """
    field = dict(_fields(model)).get(name)
    if field is None:
        raise _unknown(model, name)
    said = text.strip()
    try:
        if not said and _may_be_empty(field):
            return None
        adapter: TypeAdapter[Any] = TypeAdapter(field.rebuild_annotation())
        value = adapter.validate_python(_plain(field, said))
        kept: JsonValue = adapter.dump_python(value, mode="json")
        if (choices := _numbers_to_choose(field)) and kept not in choices:
            raise ValueError
    except (ValidationError, ValueError):
        raise InvalidChangeError(
            f"“{text}” does not fit {name}. It takes {_accepts(field)}."
        ) from None
    return kept


def understand_all(model: type[Model], entries: Collection[str]) -> dict[str, JsonValue]:
    """Read ``NAME=VALUE`` entries, and return the values by name."""
    chosen: dict[str, JsonValue] = {}
    for entry in entries:
        name, equals, text = entry.partition("=")
        if not equals:
            raise InvalidChangeError(f"“{entry}” is not of the form NAME=VALUE.")
        chosen[name.strip()] = understand(model, name.strip(), text)
    return chosen


def as_change(values: Mapping[str, JsonValue]) -> dict[str, JsonValue]:
    """Return ``{"pauses.sentence": 1}`` as ``{"pauses": {"sentence": 1}}``, as a patch has it."""
    change: dict[str, JsonValue] = {}
    for name, value in values.items():
        *groups, last = name.split(".")
        inner = change
        for group in groups:
            deeper = inner.setdefault(group, {})
            assert isinstance(deeper, dict)
            inner = deeper
        inner[last] = value
    return change


# --- Reading the fields --------------------------------------------------------------------


def _fields(model: type[Model], group: str = "") -> Iterator[tuple[str, FieldInfo]]:
    for name, field in model.model_fields.items():
        inner = field.annotation
        if isinstance(inner, type) and issubclass(inner, Model):
            yield from _fields(inner, f"{group}{name}.")
        elif _is_simple(field):
            yield f"{group}{name}", field


def _is_simple(field: FieldInfo) -> bool:
    """Whether it can be typed. The keys among the defaults have a command of their own."""
    return get_origin(field.annotation) is not dict


def _described(name: str, field: FieldInfo, values: Model, defaults: Model) -> Setting:
    value, default = value_of(values, name), value_of(defaults, name)
    extra = _extra(field)
    return Setting(
        name=name,
        value=value,
        default=default,
        changed=value != default,
        about=field.description or "",
        accepts=_accepts(field),
        kind=_kind(field),
        choices=_choices(field),
        least=_limit(field, "ge"),
        most=_limit(field, "le"),
        unit=str(extra.get("unit", "")),
    )


def _extra(field: FieldInfo) -> dict[str, Any]:
    extra = field.json_schema_extra
    return dict(extra) if isinstance(extra, dict) else {}


def _limit(field: FieldInfo, name: str) -> float | None:
    return next((getattr(m, name) for m in field.metadata if hasattr(m, name)), None)


def _may_be_empty(field: FieldInfo) -> bool:
    return type(None) in get_args(field.annotation)


def _type(field: FieldInfo) -> Any:
    """Return the type of a value, or of each value in a list."""
    kind: Any = field.annotation
    if get_origin(kind) in {types.UnionType, Union}:
        kind = next(part for part in get_args(kind) if part is not type(None))
    return get_args(kind)[0] if get_origin(kind) is tuple else kind


def _choices(field: FieldInfo) -> tuple[str, ...]:
    kind = _type(field)
    if isinstance(kind, type) and issubclass(kind, Enum):
        return tuple(str(member.value) for member in kind)
    return tuple(map(str, _numbers_to_choose(field)))


def _numbers_to_choose(field: FieldInfo) -> list[int]:
    return list(_extra(field).get("choices", ()))


def _kind(field: FieldInfo) -> SettingKind:
    if _type(field) is bool:
        return SettingKind.SWITCH
    if _choices(field):
        several = get_origin(field.annotation) is tuple
        return SettingKind.CHOICES if several else SettingKind.CHOICE
    return SettingKind.NUMBER if _type(field) in {int, float} else SettingKind.TEXT


def _accepts(field: FieldInfo) -> str:
    extra, kind = _extra(field), _kind(field)
    if "accepts" in extra:
        return str(extra["accepts"])
    unit = str(extra.get("unit", ""))
    match kind:
        case SettingKind.SWITCH:
            return "on or off"
        case SettingKind.CHOICE:
            return f"{_either(_choices(field))} {unit}".rstrip()
        case SettingKind.CHOICES:
            return f"one or more of {', '.join(_choices(field))}, with commas between them"
        case SettingKind.TEXT:
            return "text"
    if unit == "share":
        return "0 to 1, or 0% to 100%"
    least, most = _limit(field, "ge"), _limit(field, "le")
    number = "a whole number" if _type(field) is int else "a number"
    if least is not None and most is not None:
        number += f" from {least:.15g} to {most:.15g}"
    elif least is not None:
        number += f" from {least:.15g} upwards"
    empty = ", or nothing" if _may_be_empty(field) else ""
    return f"{number} {unit}".rstrip() + empty


def _either(words: Collection[str]) -> str:
    *others, last = words
    return f"{', '.join(others)} or {last}" if others else last


def _plain(field: FieldInfo, said: str) -> object:
    """Bring what was typed into a form that can be validated. Raises ``ValueError``."""
    kind = _kind(field)
    if kind is SettingKind.SWITCH:
        if said.lower() not in _YES | _NO:
            raise ValueError
        return said.lower() in _YES
    if kind is SettingKind.CHOICES:
        names = [_as_choice(name) for name in said.split(",") if name.strip()]
        if not names:
            raise ValueError
        return list(dict.fromkeys(names))
    if kind is SettingKind.CHOICE:
        return _as_choice(said)
    if kind is SettingKind.NUMBER and said.endswith("%") and _extra(field).get("unit") == "share":
        return round(float(said[:-1]) / 100, 6)
    return said


def _as_choice(said: str) -> str:
    return said.strip().lower().replace("-", "_").replace(" ", "_")


def _unknown(model: type[Model], name: str) -> InvalidChangeError:
    names = setting_names(model)
    close = [known for known in names if name and name in known]
    close = close or get_close_matches(name, names, n=1, cutoff=0.6)
    hint = f"Did you mean {_either(close)}?" if close else f"There are: {', '.join(names)}."
    return InvalidChangeError(f"There is no setting “{name}”. {hint}")
