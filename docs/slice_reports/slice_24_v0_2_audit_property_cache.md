# Slice 24 Report: v0.2 Audit and Property Cache

Status: `[done]`

## Audit result

The implementation is suitable for a v0.2 development preview demonstrating coupled conservation and TXV regimes. It is not ready for predictive design or stable engineering release.

See `docs/v0_2_architecture_model_audit.md` for the conformance matrix, model review, architecture assessment, profile, and remaining release conditions.

## Property-cache change

Added exact, local memoization around the refrigerant backend. The cache is new for each public solve, does not round inputs, does not cache failures, and does not survive between runs.

Nominal counting-proxy results:

- Fixed v0.1: 145 to 114 delegated property calls.
- Coupled v0.2: 4553 to 2283 delegated property calls.
- Representative coupled wall time: 0.985 to 0.665 s.

Timing is environment-specific. The call-count reduction is the reliable result. No physical equation changed.

## User demo/test procedure

```bash
PYTHONPATH=src python -m reef.cli examples/nominal_v0_1.json --backend coolprop --compact
PYTHONPATH=src python -m reef.cli examples/coupled_v0_2.json --backend coolprop --compact
PYTHONPATH=src python -m unittest tests.test_properties -v
```

Expected: unchanged numerical output and two passing cache-scope tests.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass, 52 tests.

## Comparison impact

None. Exact cache keys return the same property values. v0.1 comparison results and v0.2 non-validation status are unchanged.

## Next steps

1. `[next]` Add typed condenser solve diagnostics and expose nested bounds/iterations.
2. `[next]` Test coupled compressor-map applicability explicitly.
3. `[later]` Define formal preview acceptance and JSON Schema.
4. `[blocked]` Predictive validation requires applicable R290 valve and matched system data.

## Known limitations

- CoolProp scalar state construction remains call-heavy.
- Timing was measured once in the local environment, not as a controlled benchmark.
- Custom property backends are assumed deterministic over a solve.
