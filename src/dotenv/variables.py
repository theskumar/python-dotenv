import re
from abc import ABCMeta, abstractmethod
from typing import Iterator, Mapping, Optional, Pattern

_name_end: Pattern[str] = re.compile(r"[}:-]")


class Atom(metaclass=ABCMeta):
    def __ne__(self, other: object) -> bool:
        result = self.__eq__(other)
        if result is NotImplemented:
            return NotImplemented
        return not result

    @abstractmethod
    def resolve(self, env: Mapping[str, Optional[str]]) -> str: ...


class Literal(Atom):
    def __init__(self, value: str) -> None:
        self.value = value

    def __repr__(self) -> str:
        return f"Literal(value={self.value})"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, self.__class__):
            return NotImplemented
        return self.value == other.value

    def __hash__(self) -> int:
        return hash((self.__class__, self.value))

    def resolve(self, env: Mapping[str, Optional[str]]) -> str:
        return self.value


class Variable(Atom):
    """
    A reference to a variable: `${name}`, `${name:-default}` or `${name-default}`.

    As in POSIX, the default is used if the variable is unset or, with a colon, empty.
    """

    def __init__(self, name: str, default: Optional[str], colon: bool = True) -> None:
        self.name = name
        self.default = default
        self.colon = colon

    def __repr__(self) -> str:
        return f"Variable(name={self.name}, default={self.default}, colon={self.colon})"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, self.__class__):
            return NotImplemented
        return (self.name, self.default, self.colon) == (
            other.name,
            other.default,
            other.colon,
        )

    def __hash__(self) -> int:
        return hash((self.__class__, self.name, self.default, self.colon))

    def resolve(self, env: Mapping[str, Optional[str]]) -> str:
        value = env.get(self.name)
        if value is None or (self.colon and not value):
            return self.default or ""
        return value


def parse_variables(value: str) -> Iterator[Atom]:
    """
    Split a value into literals and variables: `${name}`, `${name:-default}` or
    `${name-default}`.

    This scans the value once, which is faster than searching with a regex.
    """
    cursor = 0
    search_from = 0

    while True:
        start = value.find("${", search_from)
        if start == -1:
            break

        name_end = _name_end.search(value, start + 2)
        if name_end is None:
            break

        end = name_end.start()
        name = value[start + 2 : end]
        default: Optional[str] = None
        colon = True

        if value[end] != "}":
            colon = value[end] == ":"
            if colon and not value.startswith(":-", end):
                # Any other `${` before this colon would fail here too.
                search_from = end
                continue
            default_start = end + (2 if colon else 1)
            end = value.find("}", default_start)
            if end == -1:
                break
            default = value[default_start:end]

        if start > cursor:
            yield Literal(value=value[cursor:start])

        yield Variable(name=name, default=default, colon=colon)
        cursor = search_from = end + 1

    if cursor < len(value):
        yield Literal(value=value[cursor:])
