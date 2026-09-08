import unittest

from reef import IdealR290Backend, load_config_json
from reef.compressor import build_compressor_model
from reef.cycle import evaluate_cycle_at_condensing_temperature, solve_condensing_temperature
from reef.inventory import InventoryEstimate, estimate_inventory


class InventoryComponentTests(unittest.TestCase):
    def test_typed_inventory_serializes_existing_accounting_contract(self):
        config = load_config_json("examples/nominal_v0_1.json")
        backend = IdealR290Backend()
        compressor = build_compressor_model(config, None, None)
        evaporating_temperature = 278.15
        evaporator_pressure = backend.saturation_pressure(evaporating_temperature)
        suction = backend.state_pt(evaporator_pressure, evaporating_temperature + 5.0)
        condensing_temperature = solve_condensing_temperature(
            config, backend, suction, evaporating_temperature, compressor, None
        )
        cycle = evaluate_cycle_at_condensing_temperature(
            config, backend, suction, condensing_temperature, compressor
        )
        expansion_outlet = backend.state_ph(
            evaporator_pressure, cycle.condenser_outlet.enthalpy_j_per_kg
        )
        inventory = estimate_inventory(
            config,
            backend,
            suction,
            cycle.discharge,
            cycle.condenser_outlet,
            expansion_outlet,
        )
        self.assertIsInstance(inventory, InventoryEstimate)
        encoded = inventory.to_dict()
        component_total = sum(
            encoded[name]
            for name in (
                "evaporator_liquid_kg",
                "evaporator_vapor_kg",
                "condenser_liquid_kg",
                "condenser_vapor_kg",
                "receiver_liquid_kg",
            )
        )
        self.assertAlmostEqual(component_total, encoded["total_estimated_modeled_inventory_kg"])
        self.assertTrue(encoded["approximate"])
        self.assertEqual(encoded["charge_assessment"]["classification"], "indeterminate")


if __name__ == "__main__":
    unittest.main()
