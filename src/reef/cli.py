from __future__ import annotations

import argparse
import sys

from .compressor_map import load_compressor_map_json
from .coupled_solver import solve_residential_ac_coupled
from .expansion_device import IncompressibleOrificeExpansionDevice
from .io import load_scenario_json, result_to_json
from .properties import CoolPropBackend, IdealR290Backend
from .solver import solve_residential_ac
from .validation import compare_to_envelope, load_validation_fixture


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Solve a fixed-suction v0.1 or coupled-TXV v0.2 residential AC scenario.")
    parser.add_argument("scenario", help="path to JSON scenario file")
    parser.add_argument(
        "--backend",
        choices=("ideal", "coolprop"),
        default="coolprop",
        help="refrigerant property backend; default: coolprop (ideal is development-only)",
    )
    parser.add_argument("--compact", action="store_true", help="emit compact JSON")
    parser.add_argument("--compare", metavar="FIXTURE", help="add a non-authoritative screening comparison")
    parser.add_argument("--compressor-map", metavar="MAP", help="use a validated compressor map JSON file")
    parser.add_argument(
        "--map-power-to-refrigerant-fraction",
        type=float,
        help="required map-mode fraction of compressor electrical power transferred to refrigerant",
    )
    args = parser.parse_args(argv)

    try:
        scenario = load_scenario_json(args.scenario)
        config = scenario.config
        backend = CoolPropBackend(config.refrigerant) if args.backend == "coolprop" else IdealR290Backend()
        compressor_map = load_compressor_map_json(args.compressor_map) if args.compressor_map else None
        if scenario.cycle_model == "coupled_txv_v0_2":
            assert scenario.expansion_device is not None
            assert scenario.coupled_solver is not None
            result = solve_residential_ac_coupled(
                config,
                backend,
                IncompressibleOrificeExpansionDevice(scenario.expansion_device),
                scenario.coupled_solver,
                compressor_map=compressor_map,
                map_power_to_refrigerant_fraction=args.map_power_to_refrigerant_fraction,
            )
        else:
            result = solve_residential_ac(
                config,
                backend,
                compressor_map=compressor_map,
                map_power_to_refrigerant_fraction=args.map_power_to_refrigerant_fraction,
            )
        if args.compare:
            result["comparison"] = compare_to_envelope(result, load_validation_fixture(args.compare))
    except Exception as exc:
        print(f"reef: error: {exc}", file=sys.stderr)
        return 2

    print(result_to_json(result, indent=None if args.compact else 2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
