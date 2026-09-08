import unittest
from math import sqrt

from reef.expansion_device import ExpansionDeviceConfig, IncompressibleOrificeExpansionDevice
from reef.properties import IdealR290Backend


class ExpansionDeviceTests(unittest.TestCase):
    def setUp(self):
        self.backend = IdealR290Backend()
        self.upstream_pressure = self.backend.saturation_pressure(313.15)
        self.upstream = self.backend.state_pt(self.upstream_pressure, 310.15)
        self.device = IncompressibleOrificeExpansionDevice(
            ExpansionDeviceConfig(maximum_effective_area_m2=2.0e-7)
        )

    def test_mass_flow_and_isenthalpic_outlet(self):
        downstream_pressure = self.upstream_pressure - 200_000.0
        result = self.device.evaluate(self.backend, self.upstream, downstream_pressure, 0.4)
        expected_area = 0.4 * 2.0e-7
        expected_flow = expected_area * sqrt(
            2.0 * self.upstream.density_kg_per_m3 * (self.upstream_pressure - downstream_pressure)
        )
        self.assertAlmostEqual(result.effective_area_m2, expected_area)
        self.assertAlmostEqual(result.mass_flow_kg_s, expected_flow)
        self.assertAlmostEqual(result.outlet.enthalpy_j_per_kg, self.upstream.enthalpy_j_per_kg)
        self.assertEqual(result.flow_model, "incompressible_inlet_quadratic_orifice")

    def test_flow_scales_linearly_with_opening_and_as_pressure_drop_square_root(self):
        base = self.device.evaluate(self.backend, self.upstream, self.upstream_pressure - 100_000.0, 0.25)
        double_opening = self.device.evaluate(self.backend, self.upstream, self.upstream_pressure - 100_000.0, 0.5)
        four_times_drop = self.device.evaluate(self.backend, self.upstream, self.upstream_pressure - 400_000.0, 0.25)
        self.assertAlmostEqual(double_opening.mass_flow_kg_s, 2.0 * base.mass_flow_kg_s)
        self.assertAlmostEqual(four_times_drop.mass_flow_kg_s, 2.0 * base.mass_flow_kg_s)

    def test_rejects_invalid_configuration_and_operating_conditions(self):
        with self.assertRaisesRegex(ValueError, "finite and positive"):
            IncompressibleOrificeExpansionDevice(ExpansionDeviceConfig(maximum_effective_area_m2=0.0))
        limited = IncompressibleOrificeExpansionDevice(
            ExpansionDeviceConfig(2.0e-7, minimum_opening_fraction=0.1, maximum_opening_fraction=0.8)
        )
        with self.assertRaisesRegex(ValueError, "outside configured bounds"):
            limited.evaluate(self.backend, self.upstream, self.upstream_pressure - 100_000.0, 0.9)
        with self.assertRaisesRegex(ValueError, "upstream pressure above"):
            self.device.evaluate(self.backend, self.upstream, self.upstream_pressure, 0.5)
        vapor = self.backend.state_pt(self.upstream_pressure, 318.15)
        with self.assertRaisesRegex(ValueError, "liquid inlet"):
            self.device.evaluate(self.backend, vapor, self.upstream_pressure - 100_000.0, 0.5)


if __name__ == "__main__":
    unittest.main()
