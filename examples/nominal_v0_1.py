from pprint import pprint

from reef import (
    AirSideConfig,
    CompressorConfig,
    CondenserConfig,
    ControlConfig,
    EvaporatorConfig,
    IdealR290Backend,
    ReceiverConfig,
    SimulationConfig,
    solve_residential_ac,
)

config = SimulationConfig(
    charge_kg=0.35,
    control=ControlConfig(evaporator_saturation_temperature_c=5.0, superheat_k=5.0, subcooling_k=3.0),
    compressor=CompressorConfig(
        # 25 cm3/rev at 3600 rev/min. This is a physical swept-volume
        # assumption, not a fit to the validation envelope.
        swept_volume_m3_per_rev=0.000025,
        speed_rev_per_s=60.0,
        isentropic_efficiency=0.65,
        volumetric_efficiency=0.75,
        motor_efficiency=0.90,
    ),
    evaporator=EvaporatorConfig(
        ua_w_per_k=900.0,
        air=AirSideConfig(airflow_m3_per_s=0.19, inlet_dry_bulb_c=26.7, inlet_dewpoint_c=15.6),
        internal_volume_m3=0.0008,
    ),
    condenser=CondenserConfig(
        ua_w_per_k=700.0,
        air=AirSideConfig(airflow_m3_per_s=0.50, inlet_dry_bulb_c=35.0, inlet_dewpoint_c=20.0),
        internal_volume_m3=0.0010,
    ),
    receiver=ReceiverConfig(volume_m3=0.0003),
)

# Development smoke test only; use CoolPropBackend for engineering comparison.
pprint(solve_residential_ac(config, IdealR290Backend())["performance"])
