# Per-Solve Refrigerant Property Cache

## Problem

Nested coupled bisection repeats exact saturation and state queries, especially condenser lower bounds and final reporting states. A nominal coupled CoolProp profile made 4553 backend calls and took about 0.99 s in the audit environment.

## Design

`CachedRefrigerantBackend` delegates the existing backend protocol and memoizes results by exact method name and arguments. Each public solve wraps its supplied backend in a newly created cache. Passing an already cached backend unwraps its base and creates another fresh cache.

Properties are treated as deterministic functions of refrigerant identity and SI inputs. Returned `RefrigerantState` values are frozen. Exceptions are not cached.

## Non-goals

- No rounded or tolerance-based cache keys.
- No cache shared across solves.
- No disk cache or mutable global state.
- No change from `PropsSI` to CoolProp `AbstractState` in this slice.

## Risk controls

Exact float keys can only reuse identical queries; they cannot merge nearby root iterates. Fresh per-solve scope prevents stale state and unbounded cross-run growth. Backends used with the simulator are required to behave as deterministic property providers.

## Verification

- Repeated identical query delegates once and returns the same immutable result.
- A second solve cache delegates again, even when constructed from a cached backend.
- Fixed and coupled numerical regressions remain unchanged.
- Full suite and CoolProp integration pass.
