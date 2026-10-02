import json
import unittest
from dataclasses import replace
from pathlib import Path

from reef.edu.catalog import READING_KEYS
from reef.edu.components import crossflow_effectiveness, dewpoint_from_rh, wet_bulb_c
from reef.edu.faults import FAULTS, SIGNATURE_READINGS, apply_faults
from reef.edu.inventory import two_phase_mean_density, zivi_void_fraction
from reef.edu.props import Fluid
from reef.edu.service import Trainer, load_fidelity_register
from reef.edu.solver import SolveFailure, calibrate, solve
from reef.edu.system import PISTON_DESIGN, TXV_DESIGN, design_inputs
from reef.edu.timeline import Event, blend, horizon, parse_events, values_at
from reef.air import state_from_dry_bulb_dewpoint

# Smallest change counted as movement; "flat" TXV superheat allows the proportional band.
TOLERANCE = {
    "suction_pressure_pa": 5_000.0,
    "head_pressure_pa": 10_000.0,
    "superheat_k": 0.3,
    "subcooling_k": 0.3,
    "discharge_c": 0.5,
    "indoor_delta_t_k": 0.2,
    "compressor_current_a": 0.1,
    "capacity_w": 100.0,
}
FLAT_BAND = {"superheat_k": 1.5}


def direction(key, delta):
    if delta > TOLERANCE[key]:
        return "up"
    if delta < -TOLERANCE[key]:
        return "down"
    return "flat"


class PropertyAndComponentTests(unittest.TestCase):
    def test_pseudo_pure_two_phase_state_from_enthalpy(self):
        fluid = Fluid("R410A")
        sat = fluid.saturation(1.0e6)
        state = fluid.ph(1.0e6, sat.liquid_enthalpy + 0.25 * sat.latent_heat)
        self.assertAlmostEqual(state.quality, 0.25)
        self.assertEqual(state.phase, "two_phase")
        self.assertLess(sat.liquid_density, 1500)
        self.assertGreater(state.density, sat.vapor_density)
        self.assertLess(state.density, sat.liquid_density)
        self.assertLess(sat.dew_temperature_k - sat.bubble_temperature_k, 0.2)

    def test_crossflow_effectiveness_limits(self):
        self.assertAlmostEqual(crossflow_effectiveness(1.0, 0.0), 1 - 2.718281828**-1, places=6)
        self.assertLess(crossflow_effectiveness(1.0, 1.0), crossflow_effectiveness(1.0, 0.5))
        self.assertEqual(crossflow_effectiveness(0.0, 0.5), 0.0)

    def test_psychrometric_helpers(self):
        dewpoint = dewpoint_from_rh(26.7, 0.51)
        self.assertAlmostEqual(dewpoint, 15.8, delta=0.3)
        self.assertAlmostEqual(wet_bulb_c(state_from_dry_bulb_dewpoint(26.7, dewpoint)), 19.4, delta=0.3)

    def test_zivi_void_fraction_holds_more_liquid_than_homogeneous(self):
        sat = Fluid("R410A").saturation(2.7e6)
        self.assertEqual(zivi_void_fraction(0.0, 1, 10), 0.0)
        self.assertEqual(zivi_void_fraction(1.0, 1, 10), 1.0)
        homogeneous = 1.0 / (0.5 / sat.vapor_density + 0.5 / sat.liquid_density)
        self.assertGreater(two_phase_mean_density(sat, 0.5, 0.5), homogeneous)
        full = two_phase_mean_density(sat, 0.0, 1.0)
        self.assertGreater(full, sat.vapor_density)
        self.assertLess(full, sat.liquid_density)


class ChargeCoupledModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fluid = Fluid("R410A")
        cls.calibrations = {d.metering_device: calibrate(cls.fluid, d) for d in (TXV_DESIGN, PISTON_DESIGN)}
        cls.baselines = {
            d.metering_device: solve(cls.fluid, d, cls.calibrations[d.metering_device], design_inputs(d))
            for d in (TXV_DESIGN, PISTON_DESIGN)
        }

    def test_design_point_reproduces_installation_targets(self):
        for design in (TXV_DESIGN, PISTON_DESIGN):
            readings = self.baselines[design.metering_device]["readings"]
            self.assertAlmostEqual(readings["superheat_k"], design.design_superheat_k, delta=0.05)
            self.assertAlmostEqual(readings["subcooling_k"], design.design_subcooling_k, delta=0.05)
            # representative 3-ton system at AHRI A conditions
            self.assertGreater(readings["capacity_w"], 9000)
            self.assertLess(readings["capacity_w"], 11500)
            self.assertGreater(readings["evaporating_c"], 4.0)
            self.assertLess(readings["evaporating_c"], 10.0)
            self.assertGreater(readings["condensing_c"], 42.0)
            self.assertLess(readings["condensing_c"], 50.0)

    def test_solution_inventory_matches_charge(self):
        for device, result in self.baselines.items():
            charge = result["charge"]
            self.assertAlmostEqual(charge["modeled_total_kg"], charge["configured_kg"], delta=0.002)
            self.assertAlmostEqual(sum(result["zones"]["condenser"].values()), 1.0, places=9)
            self.assertAlmostEqual(sum(result["zones"]["evaporator"].values()), 1.0, places=9)

    def test_readings_catalog_keys_present_and_energy_consistent(self):
        for design in (TXV_DESIGN, PISTON_DESIGN):
            readings = self.baselines[design.metering_device]["readings"]
            self.assertTrue(set(READING_KEYS) <= set(readings))
            capacity = readings["capacity_w"]
            self.assertAlmostEqual(readings["sensible_capacity_w"] + readings["latent_capacity_w"], capacity, delta=1e-6 * capacity)
            self.assertAlmostEqual(readings["sensible_heat_ratio"], readings["sensible_capacity_w"] / capacity)
            # condensed water carries the latent load (latent heat of water near coil temperature)
            self.assertGreater(readings["condensate_kg_s"], 0)
            self.assertAlmostEqual(readings["condensate_kg_s"] * 2.47e6, readings["latent_capacity_w"], delta=0.06 * readings["latent_capacity_w"])
            # condenser rejects capacity plus compressor work reaching the refrigerant
            refrigerant_work = readings["compressor_power_w"] * design.motor_efficiency
            self.assertAlmostEqual(readings["heat_rejection_w"], capacity + refrigerant_work, delta=0.01 * capacity)
            self.assertAlmostEqual(readings["cop"], capacity / readings["compressor_power_w"])
            self.assertAlmostEqual(readings["eer_compressor"], readings["cop"] * 3.412142, places=9)

    def test_liquid_vapor_split_is_consistent(self):
        for device, result in self.baselines.items():
            charge = result["charge"]
            for region, phases in charge["phases_kg"].items():
                self.assertGreaterEqual(phases["liquid"], 0.0)
                self.assertGreaterEqual(phases["vapor"], 0.0)
                self.assertAlmostEqual(phases["liquid"] + phases["vapor"], charge["regions_kg"][region], places=12)
            sides = charge["sides_kg"]
            side_total = sum(sum(side.values()) for side in sides.values())
            self.assertAlmostEqual(side_total, charge["modeled_total_kg"], places=12)
            r = result["readings"]
            self.assertAlmostEqual(r["high_side_share"] + r["low_side_share"], 1.0, places=12)
            self.assertAlmostEqual(r["high_side_liquid_share"] + r["high_side_vapor_share"], r["high_side_share"], places=12)
            self.assertAlmostEqual(r["low_side_liquid_share"] + r["low_side_vapor_share"], r["low_side_share"], places=12)
            # most charge sits in the condenser and liquid line, mostly as liquid
            self.assertGreater(r["high_side_share"], 0.7)
            self.assertGreater(r["high_side_liquid_share"], r["high_side_vapor_share"])

    def test_leak_lowers_high_side_liquid_share(self):
        calibration = self.calibrations["txv"]
        healthy = self.baselines["txv"]["readings"]["high_side_liquid_share"]
        leaked = solve(self.fluid, TXV_DESIGN, calibration, replace(design_inputs(TXV_DESIGN), charge_fraction=0.75))
        self.assertLess(leaked["readings"]["high_side_liquid_share"], healthy - 0.05)

    def test_subcooling_increases_with_charge(self):
        previous = None
        for fraction in (0.95, 1.0, 1.1, 1.2):
            result = solve(self.fluid, TXV_DESIGN, self.calibrations["txv"], replace(design_inputs(TXV_DESIGN), charge_fraction=fraction))
            subcooling = result["readings"]["subcooling_k"]
            if previous is not None:
                self.assertGreater(subcooling, previous)
            previous = subcooling

    def test_piston_superheat_falls_with_outdoor_temperature(self):
        calibration = self.calibrations["piston"]
        cool = solve(self.fluid, PISTON_DESIGN, calibration, replace(design_inputs(PISTON_DESIGN), outdoor_c=27.0))
        hot = solve(self.fluid, PISTON_DESIGN, calibration, replace(design_inputs(PISTON_DESIGN), outdoor_c=40.0))
        self.assertGreater(cool["readings"]["superheat_k"], hot["readings"]["superheat_k"] + 1.0)

    def test_txv_holds_superheat_across_outdoor_temperature(self):
        calibration = self.calibrations["txv"]
        for outdoor in (27.0, 40.0):
            result = solve(self.fluid, TXV_DESIGN, calibration, replace(design_inputs(TXV_DESIGN), outdoor_c=outdoor))
            self.assertAlmostEqual(result["readings"]["superheat_k"], TXV_DESIGN.design_superheat_k, delta=1.5)

    def test_fault_key_symptoms_match_registry_at_full_severity(self):
        for design in (TXV_DESIGN, PISTON_DESIGN):
            device = design.metering_device
            base = self.baselines[device]["readings"]
            for fault in FAULTS:
                if device not in fault.devices:
                    continue
                with self.subTest(device=device, fault=fault.id):
                    inputs = apply_faults(design_inputs(design), {fault.id: 1.0}, device)
                    readings = solve(self.fluid, design, self.calibrations[device], inputs)["readings"]
                    signature = fault.signature_for(device)
                    for key in fault.key:
                        delta = readings[key] - base[key]
                        expected = signature[key]
                        if expected == "flat":
                            self.assertLess(abs(delta), FLAT_BAND.get(key, TOLERANCE[key]), key)
                        else:
                            self.assertEqual(direction(key, delta), expected, key)

    def test_signature_keys_are_declared_readings(self):
        for fault in FAULTS:
            for device in fault.devices:
                self.assertEqual(set(fault.signature_for(device)), set(SIGNATURE_READINGS))
            self.assertTrue(set(fault.key) <= set(SIGNATURE_READINGS))

    def test_leak_empties_condenser_before_evaporator_starves(self):
        """Quasi-steady leak: subcooling collapses before superheat rises (TXV)."""
        calibration = self.calibrations["txv"]
        first_zero_subcooling = first_high_superheat = None
        for step, fraction in enumerate([1.0 - 0.025 * i for i in range(17)]):
            result = solve(self.fluid, TXV_DESIGN, calibration, replace(design_inputs(TXV_DESIGN), charge_fraction=fraction))
            readings = result["readings"]
            if first_zero_subcooling is None and readings["subcooling_k"] < 0.2:
                first_zero_subcooling = step
                self.assertFalse(result["flags"]["metering_device_wide_open"])
            if first_high_superheat is None and readings["superheat_k"] > TXV_DESIGN.design_superheat_k + 2.0:
                first_high_superheat = step
        self.assertIsNotNone(first_zero_subcooling)
        self.assertIsNotNone(first_high_superheat)
        self.assertLess(first_zero_subcooling, first_high_superheat)

    def test_impossible_conditions_fail_with_message(self):
        inputs = replace(design_inputs(TXV_DESIGN), outdoor_airflow_fraction=0.03)
        with self.assertRaises(SolveFailure) as context:
            solve(self.fluid, TXV_DESIGN, self.calibrations["txv"], inputs)
        self.assertIn("head pressure", str(context.exception))

    def test_fault_validation(self):
        with self.assertRaises(ValueError):
            apply_faults(design_inputs(PISTON_DESIGN), {"txv_bulb_loose": 0.5}, "piston")
        with self.assertRaises(ValueError):
            apply_faults(design_inputs(TXV_DESIGN), {"undercharge": 1.5}, "txv")
        with self.assertRaises(ValueError):
            apply_faults(design_inputs(TXV_DESIGN), {"nonsense": 0.5}, "txv")


class TimelineTests(unittest.TestCase):
    def test_values_ramp_and_chain(self):
        events = (Event("fault:undercharge", 1.0, 10.0, 10.0), Event("fault:undercharge", 0.0, 30.0, 0.0))
        initial = {"fault:undercharge": 0.0}
        self.assertEqual(values_at(initial, events, 5.0)["fault:undercharge"], 0.0)
        self.assertAlmostEqual(values_at(initial, events, 15.0)["fault:undercharge"], 0.5)
        self.assertEqual(values_at(initial, events, 25.0)["fault:undercharge"], 1.0)
        self.assertEqual(values_at(initial, events, 31.0)["fault:undercharge"], 0.0)
        self.assertGreater(horizon(events), 30.0)

    def test_blend_numeric_trees(self):
        merged = blend({"a": 0.0, "b": {"c": 10.0}, "flag": False}, {"a": 2.0, "b": {"c": 20.0}, "flag": True}, 0.25)
        self.assertEqual(merged, {"a": 0.5, "b": {"c": 12.5}, "flag": False})

    def test_parse_events_rejects_bad_targets(self):
        with self.assertRaises(ValueError):
            parse_events([{"target": "x", "value": 1, "start": 0}])
        with self.assertRaises(ValueError):
            parse_events([{"target": "fault:undercharge", "value": 1, "start": -1}])

    def test_service_timeline_modes(self):
        trainer = Trainer()
        events = [{"target": "fault:dirty_condenser", "value": 0.8, "start": 5, "duration": 10}]
        quasi = trainer.timeline("txv", {}, {}, events, "quasi_steady", 7)
        interp = trainer.timeline("txv", {}, {}, events, "interpolate", 7)
        self.assertEqual(len(quasi["frames"]), 7)
        self.assertTrue(all(frame["ok"] for frame in quasi["frames"] + interp["frames"]))
        first = quasi["frames"][0]["result"]["readings"]["head_pressure_pa"]
        last = quasi["frames"][-1]["result"]["readings"]["head_pressure_pa"]
        self.assertGreater(last, first)
        self.assertAlmostEqual(interp["frames"][-1]["result"]["readings"]["head_pressure_pa"], last, delta=1.0)
        with self.assertRaises(ValueError):
            trainer.timeline("txv", {}, {}, [{"target": "fault:nope", "value": 1, "start": 0}], "interpolate", 5)


class FidelityRegisterTests(unittest.TestCase):
    def test_register_entries_are_complete_and_documented(self):
        register = load_fidelity_register()
        ids = [entry["id"] for entry in register]
        self.assertEqual(len(ids), len(set(ids)))
        doc = Path("docs/fidelity_register.md").read_text(encoding="utf-8")
        for entry in register:
            self.assertTrue({"id", "title", "tier", "summary", "represents", "good_for", "compromises", "topics"} <= set(entry))
            self.assertIn(entry["tier"], {"A", "B", "C", "-"})
            self.assertIn(entry["title"], doc)

    def test_register_is_valid_json_package_data(self):
        json.loads(Path("src/reef/edu/fidelity.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
