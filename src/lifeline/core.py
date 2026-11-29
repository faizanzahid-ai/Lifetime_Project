"""Shared types: the Result every algorithm returns, and the error classes."""
from dataclasses import dataclass, field

OK, INFEASIBLE, UNKNOWN = "OK", "INFEASIBLE", "UNKNOWN"


class InvalidInput(ValueError):
    """The input breaks the contract of the module (never answered with a guess)."""


class DataError(ValueError):
    """A data file is missing, has the wrong columns, or holds a malformed cell."""


@dataclass
class Result:
    status: str                 # OK, INFEASIBLE (proved) or UNKNOWN (search budget spent)
    value: object = None        # objective value
    data: dict = field(default_factory=dict)   # the decision itself
    ops: dict = field(default_factory=dict)    # operation counters, see README
    prep: dict = field(default_factory=dict)   # preprocessing counters

    @property
    def total_ops(self):
        return sum(self.ops.values())


def require_int(x, name, lo=None, hi=None):
    if type(x) is not int:
        raise InvalidInput(f"{name} must be an integer, got {x!r}")
    if lo is not None and x < lo:
        raise InvalidInput(f"{name} = {x} is below {lo}")
    if hi is not None and x > hi:
        raise InvalidInput(f"{name} = {x} is above {hi}")
    return x
