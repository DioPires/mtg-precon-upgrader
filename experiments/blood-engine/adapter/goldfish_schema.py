"""How what crosses the goldfish's boundary is checked: the exporter's set-up
(goldfish_tables.py), a request and an answer (goldfish_wire.py).

What each may hold is declared, as a tree of the kinds below; ``held`` walks a
value and its kind together and refuses the first part that is not of its kind,
naming the path to it. It is the one check of types, containers, keys and ranges,
and it goes through every entry there is, whether or not another part of the value
names it. What is left to the callers is what one part says of another (a total
that is the sum, a deal that is the decklist).

A type is meant exactly: True is no 1, 1.0 is no 1, a Counter is no dict, a tuple
is no list and a subclass is not its class, of a dict's keys too. A key that is not declared is refused,
and so is one that is declared and not there, but for those of ``may_lack``.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, is_dataclass
from types import NoneType, UnionType
from typing import Annotated, Any, Literal, Union, get_args, get_origin, get_type_hints

MOST = 2**31 - 1
LEFT_OUT = "left out when it says nothing"      # of a dataclass's field, in its hint


# --- The kinds ---


@dataclass(frozen=True)
class Whole:
    least: int = 0
    most: int = MOST

    def __str__(self):
        return f"a whole number from {self.least} to {self.most}"


@dataclass(frozen=True)
class Flag:
    def __str__(self):
        return "True or False"


@dataclass(frozen=True)
class Text:
    """A text that UTF-8 can write: a surrogate with no other is no letter."""
    ascii: bool = False
    least: int = 0

    def __str__(self):
        many = f" of {self.least} or more letters" * bool(self.least)
        return ("an ASCII text" if self.ascii else "a UTF-8 text") + many


@dataclass(frozen=True)
class Letters:
    """A set of letters as a text: some of ``of``, in its order, none twice."""
    of: str
    least: int = 0

    def __str__(self):
        return f"a text of {f'{self.least} or more ' * bool(self.least)}letters of {self.of}, in that order, none twice"


@dataclass(frozen=True)
class Only:
    """This value and no other, its members included if it is a tuple, a list, a set or a dict."""
    value: object

    def __str__(self):
        return repr(self.value)


@dataclass(frozen=True)
class Unread:
    """Any value, or any of the class ``of``: it is not carried, for the reason said."""
    why: str
    of: type = object

    def __str__(self):
        return f"an instance of {self.of.__name__}"


@dataclass(frozen=True)
class OneOf:
    kinds: tuple

    def __str__(self):
        return " or ".join(map(str, self.kinds))


@dataclass(frozen=True)
class Each:
    """A list, tuple, set or frozenset, every member of which is of ``kind``."""
    container: type
    kind: Any
    least: int = 0
    most: int | None = None
    once: bool = False

    def __str__(self):
        match self.least, self.most:
            case 0, None:
                many = ""
            case least, None:
                many = f"{least} or more "
            case least, most:
                many = f"{most} " if least == most else f"{least} to {most} "
        return f"a {self.container.__name__} of {many}({self.kind})" + ", none twice" * self.once


@dataclass(frozen=True)
class Row(Each):
    """An ``Each`` of a ``Whole``, for the many short lists of a chunk's figures: looked at
    as a list, and number by number only when one is wrong, for the refusal to name it."""

    def all_right(self, value: list) -> bool:
        return not value or (set(map(type, value)) == {int} and self.kind.least <= min(value)
                             and max(value) <= self.kind.most)


@dataclass(frozen=True)
class Items:
    """A tuple of one value of each kind, in order; ``of``: of this class of named tuples."""
    kinds: tuple
    of: type = tuple

    def __str__(self):
        return f"a {self.of.__name__} of ({'), ('.join(map(str, self.kinds))})"


@dataclass(frozen=True)
class ByName:
    """A dict of values of ``kind`` by name, each a ``Text`` and none empty; ``own``: the key under which each
    says its name again."""
    kind: Any
    own: str | None = None

    def __str__(self):
        return f"a dict by name of ({self.kind})" + (f", whose {self.own} is its key" if self.own else "")


@dataclass(frozen=True)
class Keys:
    """A dict of these keys, each with its kind."""
    keys: dict[str, Any]
    may_lack: frozenset[str] = field(default=frozenset())

    def __str__(self):
        return f"a dict of the keys {', '.join(self.keys)}"


@dataclass(frozen=True)
class Record:
    """An instance of the dataclass ``of``, with its fields and no more."""
    of: type
    keys: dict[str, Any]

    def __str__(self):
        return f"an instance of {self.of.__name__}"


def kind_of(hint, on_wire: bool = False):
    """The kind that a type hint of the contract's dataclasses says; with
    ``on_wire``, that of the JSON object which a dataclass is written as.
    ``Annotated[..., kind]`` is ``kind``, for what a hint cannot say; ``LEFT_OUT`` there:
    the object may lack the key."""
    if is_dataclass(hint):
        hints = get_type_hints(hint, include_extras=True)
        keys = {name: kind_of(each, on_wire) for name, each in hints.items()}
        return Keys(keys, left_out(hint)) if on_wire else Record(hint, keys)
    origin, args = get_origin(hint), get_args(hint)
    if origin is Annotated:
        return kind_of(args[0], on_wire) if isinstance(args[1], str) else args[1]
    if origin is Literal:
        return OneOf(tuple(map(Only, args)))
    if origin in (Union, UnionType):
        return OneOf(tuple(kind_of(each, on_wire) for each in args))
    if origin is list:
        return Each(list, kind_of(args[0], on_wire))
    return {int: Whole(), bool: Flag(), str: Text(), NoneType: Only(None)}[hint]


def left_out(of: type) -> frozenset[str]:
    """The fields of a dataclass whose hint has ``LEFT_OUT``."""
    return frozenset(name for name, hint in get_type_hints(of, include_extras=True).items()
                     if LEFT_OUT in getattr(hint, "__metadata__", ()))


# --- The walk ---


class Refused(ValueError):
    """What is there is not what is declared. ``path``: the keys that lead to it."""

    def __init__(self, value, kind):
        super().__init__(value, kind)       # by which a pool makes it again: it waits for ever on one that it cannot
        self.value, self.kind, self.path = value, kind, []

    def names_keys(self) -> bool:
        return isinstance(self.kind, Keys) and type(self.value) is dict

    def __str__(self):
        path = ": ".join(map(str, self.path))
        if self.names_keys():
            unknown = sorted(map(str, self.value.keys() - self.kind.keys.keys()))
            missing = sorted(self.kind.keys.keys() - self.value.keys() - self.kind.may_lack)
            return f"{path}: keys that are not known: {unknown}; keys that are not there: {missing}"
        return f"{path}={self.value!r:.300} is not {self.kind}"


def same(found, value) -> bool:
    if type(found) is not type(value) or found != value:
        return False
    if isinstance(value, (dict, set, frozenset)):
        keys = {key: key for key in found}
        return all(same(keys[key], key) for key in value) and (
            not isinstance(value, dict) or all(same(found[key], each) for key, each in value.items()))
    return not isinstance(value, (tuple, list)) or all(map(same, found, value))


def written(text: str) -> bool:
    try:
        text.encode()
    except UnicodeEncodeError:
        return False
    return True


def is_of(value, kind) -> bool:
    """Whether ``value`` is of ``kind`` by itself, whatever its parts are."""
    match kind:
        case Whole():
            return type(value) is int and kind.least <= value <= kind.most
        case Flag():
            return type(value) is bool
        case Text():
            return type(value) is str and len(value) >= kind.least and (
                value.isascii() or not kind.ascii and written(value))
        case Letters():
            return type(value) is str and len(value) >= kind.least and value == "".join(
                letter for letter in kind.of if letter in value)
        case Only():
            return same(value, kind.value)
        case Unread():
            return isinstance(value, kind.of)
        case Each():
            return type(value) is kind.container and kind.least <= len(value) and (
                kind.most is None or len(value) <= kind.most)
        case Items():
            return type(value) is kind.of and len(value) == len(kind.kinds)
        case ByName():
            return type(value) is dict and all(is_of(name, Text(least=1)) for name in value)
        case Keys():
            return type(value) is dict and all(type(name) is str for name in value) and (
                value.keys() <= kind.keys.keys() <= value.keys() | kind.may_lack)
        case Record():
            return type(value) is kind.of and vars(value).keys() == kind.keys.keys()
    raise TypeError(f"no kind there is: {kind!r}")


def parts(value, kind) -> Iterator[tuple[object, object, object]]:
    """The parts of a ``value`` that ``is_of`` its ``kind``: the key that leads to
    each, the part and its kind."""
    match kind:
        case Each():
            return ((index, each, kind.kind) for index, each in enumerate(value))
        case Items():
            return ((index, each, of) for index, (each, of) in enumerate(zip(value, kind.kinds)))
        case ByName():
            return ((name, each, kind.kind) for name, each in value.items())
        case Keys():
            return ((key, each, kind.keys[key]) for key, each in value.items())
        case Record():
            return ((key, each, kind.keys[key]) for key, each in vars(value).items())
    return iter(())


def walked(value, kind) -> None:
    if isinstance(kind, OneOf):
        refusals = []
        for each in kind.kinds:
            try:
                return walked(value, each)
            except Refused as refusal:
                # How far a tuple was right, too: its first member says which it is.
                refusals.append((len(refusal.path), refusal.names_keys(),
                                 refusal.path[0] if isinstance(each, Items) and refusal.path else 0, refusal))
        # Of the alternative that the value got furthest into; a dict's keys say more than the dict.
        *_, nearest = max(refusals, key=lambda refusal: refusal[:-1])
        raise nearest if nearest.path or nearest.names_keys() else Refused(value, kind)
    if not is_of(value, kind):
        raise Refused(value, kind)
    if isinstance(kind, Row) and kind.all_right(value):
        return
    for key, part, of in parts(value, kind):
        try:
            walked(part, of)
        except Refused as refusal:
            refusal.path.insert(0, key)
            raise
    if isinstance(kind, Each) and kind.once and any(list(value).count(each) > 1 for each in value):
        raise Refused(value, kind)
    if isinstance(kind, ByName) and kind.own:
        for name, each in value.items():
            if each[kind.own] != name:
                refusal = Refused(each[kind.own], f"its key, {name!r}")
                refusal.path = [name, kind.own]
                raise refusal


@contextmanager
def below(*keys) -> Iterator[None]:
    """The path of a refusal in here begins with ``keys``."""
    try:
        yield
    except Refused as refusal:
        refusal.path[:0] = keys
        raise


def held(where: str, value, kind):
    """``value``, once all of it is what ``kind`` declares; ``where`` begins the
    path of a refusal."""
    with below(where):
        walked(value, kind)
    return value
