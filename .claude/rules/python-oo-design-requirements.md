---
paths:
  - "**/*.py"
---

# Object-Oriented Design Requirements

**Updated:** 2026-12-25

These rules close the gap between "code that passes style checks" and "code
that is actually object-oriented." They work in both directions: state with
behavior belongs in a class (PY-OO-1, PY-OO-5), and code without state does
not need one (PY-OO-7).

## PY-OO-1: Domain Entities Must Be Classes

**Statement**: Every noun in the domain that has both data and behavior must be
modeled as a class with private state and methods. Functions operating on the
same data structure are a code smell — that data and those functions belong in
a class together.

**Symptoms of violation**:

- A `dict` or `TypedDict` passed through 3+ functions as the first argument
- A module with 5+ functions that all take the same parameter type
- Data created in one function and mutated in another via return values

**Criterion**:

- Pass: domain concepts (User, Order, Invoice, etc.) are classes with encapsulated state
- Fail: domain logic lives in top-level functions operating on raw data structures

**Tooling**:

- `oo-ratchet design list <src>` — `feature-envy` and `data-clump` name the
  functions and the shared data
- AST check: functions with 4+ parameters of the same TypedDict type → flag
- LLM review: "Could these functions be methods on a class?"

## PY-OO-2: Module Size and Cohesion Limits

**Statement**: A module holds one concept: the classes and functions that change
together. Cohesion decides what goes in it, not a count of classes. A module
over 400 code lines probably holds more than one concept and should be reviewed for
a split.

**A class with one user belongs in its user's module.** When a class is alone in
its module and only one other module uses it, move it there, unless the merged
module would exceed the size or complexity limit or the class crosses a layer.
Splitting it out costs every reader a second file and every change a second
edit.

**There is no limit on classes per module.** A closed family (a set of related
errors, message types, or states) reads best in one file. Never create a module
to stay under a class count.

**Exception**: Standalone scripts with `if __name__ == "__main__":` (CLI tools,
one-off utilities) may exceed 400 code lines if everything in the module
collaborates directly and the module has no external consumers.

**Criterion**:

- Pass: one concept per module; module <= 400 code lines; its classes and functions
  collaborate or form one family
- Fail: a module over 500 lines; unrelated classes in one module; a module that
  exists only to hold one class for one user

**Tooling**:

- `oo-ratchet oo show --per-file <src>` — `module_size`
- `oo-ratchet design list <src>` — `misplaced-class`, `split-cohesion`
- `git log --oneline -- a.py b.py` — two files that nearly always change in the
  same commit are one module

## PY-OO-3: Function Parameter Count Limit

**Statement**: A function or method with more than 4 positional parameters
(excluding `self`/`cls`) is a sign that its parameters should be grouped into
an object. Use a class, dataclass, or TypedDict to bundle related parameters.

**Exception**: `**kwargs` with `Unpack[TypedDict]` is acceptable for Builder
pattern setters.

**Criterion**:

- Pass: methods have <= 4 positional parameters
- Fail: method signature has 5+ positional parameters

**Tooling**:

- AST check: count `ast.arg` nodes in function signatures (exclude self/cls)
- ruff: `PLR0913` (too-many-arguments) — set max-args = 4
- `ruff check --select PLR0913`

## PY-OO-4: No Raw Data Structures for Domain Concepts

**Statement**: Do not use `dict`, `list`, `tuple`, or `TypedDict` as the primary
representation of a domain concept that has behavior. These are acceptable as
internal implementation details of a class, but not as the public interface for
domain entities.

**When TypedDict IS appropriate**: for snapshot/memento data, for kwargs typing,
for serialization boundaries.
**When TypedDict is NOT appropriate**: as a substitute for a class that should
have methods, validation, and invariants.

**Criterion**:

- Pass: domain entities are classes; TypedDicts used only for data transfer
- Fail: `TypedDict` with 5+ fields passed through multiple functions that
  mutate it

**Tooling**:

- LLM review: TypedDicts that appear in 3+ function signatures → should be a class
- AST check: TypedDict usage outside of `TYPE_CHECKING` blocks and internal state

## PY-OO-5: State + Behavior = Class

**Statement**: When you find yourself writing a function that (a) takes a data
structure, (b) reads multiple fields from it, and (c) returns a modified version,
that function should be a method on a class that owns that data.

This is the fundamental OO design heuristic: data and the operations on that
data belong together.

**Symptoms requiring refactoring to a class**:

- `def activate(order: dict) -> dict` — this should be `order.activate()`
- `def total_price(items: list[dict]) -> Decimal` — this should be on a
  collection class
- Multiple functions importing and operating on the same TypedDict

**Criterion**:

- Pass: operations on data are methods of the class owning that data
- Fail: functions reach into other objects' data to perform logic

**Tooling**:

- LLM review: "Does this function access another object's internal state?"
- Heuristic: function body with 3+ accesses to fields of its first parameter →
  candidate for method extraction

## PY-OO-6: Recognize When Patterns Apply

**Statement**: The design patterns in PY-DP-1 through PY-DP-11 are not optional
decorations — they are mandatory when their trigger condition is met. An agent
must actively identify these conditions:

| Trigger | Required Pattern |
|---------|-----------------|
| Object caching for immutable values | Flyweight (PY-DP-1) |
| One class owns another's creation data | Factory (PY-DP-2) |
| Object that changes behavior by state | State Pattern (PY-DP-3) |
| Object data set incrementally | Builder (PY-DP-4) |
| Undo/restore needed | Memento (PY-DP-5) |
| Clone with different identity | Prototype (PY-DP-6) |
| Exactly one global instance | Singleton (PY-DP-7) |
| Loose coupling between event and handler | PubSub (PY-DP-8) |
| "Do nothing" stand-in for an interface | Null Object (PY-DP-9) |
| Single entry point to a subsystem | Facade (PY-DP-10) |
| Interface with exactly one abstract method | Single-Method Interface (PY-DP-11) |

**Criterion**:

- Pass: trigger condition met → pattern applied
- Fail: trigger condition present but pattern not recognized or applied

**Tooling**:

- LLM review with explicit checklist: "For each class, does any trigger apply?"
- This cannot be automated — it requires domain understanding

## PY-OO-7: A Class Earns Its Place; So Does a Function

**Statement**: Use a class when there is state to keep together with its
behavior. Use a module function when there is not. Both mistakes are fake OO: a
method left outside its class, and a function wrapped in one.

**A class earns its place** when at least one of these is true:

1. A caller keeps the instance and calls it more than once.
2. Its methods change its fields, or a class attribute it owns.
3. It validates a value once so that no other code has to. An identifier or an
   amount that cannot be constructed wrong is a class, however small.
4. It is one of several implementations of an interface a caller depends on, or
   it is passed as a value.
5. It is a value type: a frozen dataclass, an enum, an exception.

**Otherwise write a function.** These are functions written as classes:

- `Name(a, b).run(c)` at every call site, with no instance kept. Write
  `run_name(a, b, c)`.
- A class of static methods with no state. Write module functions; the module is
  already the namespace.
- A class that wraps one value and only forwards to it. Use the value.

**A function belongs on a class** when at least one of these is true:

1. It reads three or more fields of an instance it is given. Move it to that
   class (`Color.merged_with`, not `merge_colors(a, b)`).
2. It is an alternative constructor for a class in the same module. Make it a
   `@classmethod` (PY-CC-5).
3. It is one of several functions that all take the same group of values. Give
   the group a class and make them methods (PY-OO-3).

A function that does none of these is fine beside a class. Sharing a file, a
word in its name, or one primitive argument with a class is not a reason to
move it.

**Examples**:

```python
# Bad: a function written as a class. No state survives the call.
class SessionIdGuard:
    __slots__ = ("_where",)

    def __new__(cls, where: str) -> Self: ...
    def require(self, value: object) -> str: ...


session = SessionIdGuard("stop").require(raw)


# Good
def require_session_id(value: object, where: str) -> str: ...


session = require_session_id(raw, "stop")
```

```python
# Bad: behavior outside the class whose fields it reads
def heeds_reminders(view: SessionView) -> bool:
    return view.enabled and view.vibe_mode == "auto" and view.notify != "n"


# Good
class SessionView:
    @property
    def heeds_reminders(self) -> bool: ...
```

**Criterion**:

- Pass: every class meets one of the five conditions; no function meets one of
  the three
- Fail: a class added to raise a score, to satisfy a one-class-per-module
  habit, or to hold functions; a function that takes apart another class's
  fields

**Tooling**:

- `oo-ratchet design list <src>` — `hollow-class`, `stateless-function-bag`,
  `thin-wrapper` and `misplaced-class` find the first mistake; `feature-envy`,
  `envied-data` and `misplaced-function` find the second
- LLM review: "If this class were a function, what would be lost?" If the answer
  is nothing, it is a function

**Relation to other rules**:

- PY-OO-1 and PY-OO-5 say when data and functions must become a class. This rule
  adds the limit: no state, no class.
- PY-DP-11 covers interfaces with one abstract method. They are values with
  several implementations, so condition 4 covers them.

## PY-OO-8: A Finding Is Evidence, Not an Order

**Statement**: A design finding from a tool points at a possible code smell. A
smell does not always mean there is a problem. Decide what the reader gains
before changing the code, and never change it only to clear the finding.

**Before applying a finding**, name the smell it points at and check that the
change removes it:

| Finding | Smell | Act when | Leave it when |
|---------|-------|----------|---------------|
| `hollow-class` | Lazy element | No instance is kept | It validates a value or is one of several implementations |
| `stateless-function-bag` | Lazy element | It is only a namespace | It holds class-level state or is passed as a value |
| `misplaced-class` | Shotgun surgery | The two files change together | The merged file would hold two concepts |
| `feature-envy` | Feature envy | The logic is about the other object | It combines several objects, or crosses a layer |
| `data-clump` | Data clumps | The values are passed on together | The names only coincide, as in fields of separate wire messages |
| `primitive-params` | Primitive obsession | A primitive carries a rule checked in several places | The arguments are a key and a value, or a name and a flag |
| `envied-data` | Data class | A reader computes something the data could answer | The data is a message built on one side and read on the other |
| High LCOM | Divergent change | The method groups change for different reasons | The class is an enum or a value type with independent lookups |

**When you leave a finding**, count it in the goal allowance and say why in the
change that decided it. Do not suppress it, and do not raise the allowance to
make room for new code.

**Criterion**:

- Pass: each cleared finding leaves less code or a clearer owner; each one left
  has a stated reason
- Fail: a change that clears a finding and adds a class, a module or a
  parameter object with no behavior of its own

**Tooling**:

- `oo-ratchet goal show <src>` — the counts against the allowance
- LLM review: "Would I make this change if no tool had asked for it?"
