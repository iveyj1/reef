# Slice 5 Report: Partial Primary-Source Acquisition

Status: `[done]`

## Changes

- Added `.pi/extensions/reference-research.ts` with read-only Crossref/Brave search and guarded HTTPS retrieval.
- Added `tests/fixtures/r290_inverter_ac_wu_2021_partial.json`.
- Extended screening comparison to compressor discharge temperature.

## Source

Wu et al., “Experimental study on the performance of inverter air conditioner using R290,” Energy Proceedings 19 (2021), DOI `10.46855/energy-proceedings-9279`.

The downloaded PDF hash is recorded in the fixture. The paper reports a 2.6 kW rated R290 inverter split AC. Across 29-43 C outdoor cooling tests it reports 2.96-3.33 kW capacity, about 1.473-1.546 kW unit power, EER 1.91-2.26, discharge temperature within the reported 58.7-74.3 C endpoint span, and 7.4-12 C supply air.

## Comparison and exclusions

At the model’s 35 C point:

- Compressor discharge temperature: 67.4 C; within the paper’s outdoor-sweep span.
- Cooling capacity: 3.57 kW; above the paper’s 2.96-3.33 kW span.

The discrepancy is retained. No model parameter was changed to improve agreement.

Whole-unit power/EER are not compared because the model omits fan/control power. Supply-air temperature is not compared because the paper does not numerically report indoor inlet condition or airflow. The tested inverter frequency, displacement, charge, UA, superheat, and subcooling are also unavailable, so this remains a partial order-of-magnitude comparison.

## User demo/test procedure

1. Reload Pi to activate the project extension:

   ```text
   /reload
   ```

2. Search from Pi with `web_search_references`, or run the recorded comparison:

   ```bash
   PYTHONPATH=src python -m reef.cli examples/nominal_v0_1.json \
     --backend coolprop \
     --compare tests/fixtures/r290_inverter_ac_wu_2021_partial.json
   ```

Expected: discharge temperature is in range, capacity is out of range, and validation claim remains false.

## Automated checks

`PYTHONPATH=src python -m unittest discover -s tests -v`: pass; the partial-reference test explicitly preserves the capacity discrepancy.

Extension load check:

```bash
pi -e ./.pi/extensions/reference-research.ts --list-models
```

Result: pass.

## Next steps

1. `[next]` Add fan/control power and separate compressor COP from whole-unit EER.
2. `[next]` Seek complete indoor and compressor operating conditions.
3. `[later]` Introduce a cited variable-speed compressor map without fitting to this partial case alone.

## Known risks

- DNS validation before `fetch` reduces but cannot completely eliminate DNS-rebinding risk.
- Search metadata and snippets are discovery aids, not evidence.
- The paper’s accessible numeric data are incomplete for a matched simulation.
