# Trainer Model Fidelity Register

Generated from `src/reef/edu/fidelity.json`, which also feeds the trainer's help drawer.
Regenerate with `PYTHONPATH=src python -m reef.edu.fidelity_doc > docs/fidelity_register.md`.

| Element | Tier | Summary |
|---|---|---|
| How to read fidelity tiers | - | Each model element is graded so you know how far to trust it. |
| The modelled system | B | A representative 3-ton R-410A split air conditioner with a 15 ft line set and no receiver. |
| Refrigerant properties (R-410A) | A | CoolProp reference equation of state for R-410A treated as a pseudo-pure fluid. |
| Compressor | B | Fixed displacement with a clearance-volume volumetric efficiency and a constant isentropic efficiency. |
| Condenser zones | B | Three-zone (desuperheat, condensing, subcooling) coil; each zone gets the share of the coil it needs, and the subcooling zone gets what is left. |
| Evaporator zones and wet coil | B | Two-zone (boiling, superheating) coil with an enthalpy-based wet-coil model. |
| Airflow effects | B | Changing airflow changes both the air heat capacity and the coil UA (UA ∝ airflow^0.6). |
| TXV | C | Proportional valve: 70 % open at the superheat setpoint, full stroke over a 4 K (7 °F) band. |
| Piston (fixed orifice) | C | Fixed orifice sized at the design point; flow = area × √(2 ρ ΔP). |
| Charge and refrigerant distribution | B | The operating point is solved so the refrigerant held in every zone and line adds up to the charge in the system. |
| Two-phase density (void fraction) | B | Zivi slip void fraction averaged along each two-phase zone. |
| Line set and compressor volumes | B | 15 ft of 3/8 in liquid line, 7/8 in suction line, plus discharge line and compressor shell gas. |
| Liquid-line restriction | C | A pressure drop at the condenser outlet (e.g. filter drier) proportional to flow squared. |
| Non-condensables | C | Air adds partial pressure to the condenser and blankets some of its surface. |
| Fault definitions and expected symptoms | C | Each fault turns a severity (0-100 %) into changes of model inputs. Expected symptoms come from common field-diagnostic guidance. |
| Timeline: interpolated | C | Solves only at the start and end of each event and draws straight lines between them. |
| Timeline: quasi-steady | B | Solves a full steady state at every time step as inputs ramp. |
| Not modelled | - | Things the trainer leaves out on purpose. |

## How to read fidelity tiers

Tier: **-**

A: standard engineering method; direction and rough size of change are dependable. B: simplified but physically grounded; direction dependable, size approximate. C: illustrative; chosen to show plausible behaviour, treat as qualitative.

Compromises:

- The trainer is built to show trends and cause-and-effect, not to predict a particular unit's numbers.

## The modelled system

Tier: **B**

Fixed-speed scroll compressor, outdoor condenser, liquid line, TXV or piston, indoor evaporator, suction line. Component sizes are typical values, not one product. At the design point (95 °F outdoor, 80 °F / 67 °F wet bulb indoor) the system makes about 2.9 tons with 45 °F evaporating and 113 °F condensing.

Shows well:

- Typical pressures, temperatures, superheat and subcooling for a healthy system
- Comparing TXV and piston behaviour on the same hardware

Compromises:

- No accumulator, receiver, crankcase heater, or oil
- No pressure drop in lines or coils
- Single refrigerant circuit; no distributor maldistribution

## Refrigerant properties (R-410A)

Tier: **A**

Pressures, temperatures, enthalpies and densities from the Lemmon pseudo-pure R-410A formulation. Superheat uses the dew temperature and subcooling the bubble temperature, as on a PT chart; for R-410A the two differ by about 0.2 °F.

Shows well:

- Pressure-temperature relationships
- Densities used for charge distribution

Compromises:

- Inside the dome, temperature is interpolated linearly between bubble and dew; negligible for R-410A

## Compressor

Tier: **B**

Mass flow = volumetric efficiency × displacement × suction density. Volumetric efficiency falls as compression ratio rises. Discharge enthalpy follows from a constant 70 % isentropic efficiency; current is electrical power / (230 V × 0.92 power factor).

Shows well:

- Lower suction pressure → less mass flow → less capacity
- Higher head pressure → more amps and higher discharge temperature
- Valve leakage (pumping loss) symptoms

Compromises:

- Real scroll efficiencies vary with operating point
- No motor heat into suction gas, no shell heat loss
- If liquid floods back, the model compresses the wet mixture without damage or slugging

## Condenser zones

Tier: **B**

Each zone is treated as a cross-flow heat exchanger receiving outdoor air in proportion to its area. Single-phase zones transfer heat less well per unit area than condensing zones (factors 0.6 vapour, 0.8 liquid). If condensing needs more than the remaining coil, refrigerant leaves two-phase.

Shows well:

- How subcooling grows when liquid backs up (overcharge, restriction)
- How subcooling collapses and the condenser outlet goes two-phase with undercharge
- Head pressure response to outdoor temperature and airflow

Compromises:

- Air passes zones in parallel; real coils have rows in series
- Zone conductance factors are representative, not measured
- No condenser pressure drop

## Evaporator zones and wet coil

Tier: **B**

The boiling zone is driven by the larger of the dry temperature difference or the moist-air enthalpy difference to saturated air at refrigerant temperature (Braun-style enthalpy method, half of the resistance on the refrigerant/fin side). The superheat zone uses the remaining area. If boiling needs the whole coil, liquid leaves the evaporator (floodback). Supply air is found with the apparatus-dewpoint / bypass-factor method.

Shows well:

- Evaporator TD, superheat and temperature split trends
- Latent vs sensible split with indoor humidity
- Floodback with low airflow on piston systems

Compromises:

- No frost build-up: below-freezing coils are flagged, not modelled
- Partially wet coils are treated as fully wet or fully dry
- Single circuit; real coils feed several circuits unevenly

## Airflow effects

Tier: **B**

Air-side heat transfer dominates finned coils, and the air-side coefficient scales roughly with velocity to the 0.6 power.

Shows well:

- Dirty filter / dirty coil / failing fan trends

Compromises:

- Fan curves and duct static pressure are not modelled; faults set airflow directly

## TXV

Tier: **C**

Flow = opening × port area × √(2 ρ ΔP) with the inlet density of whatever enters the valve. The port is sized so the design point needs 70 % opening. The bulb reads the evaporator outlet superheat plus any bulb fault offset.

Shows well:

- Superheat held near setpoint across load and charge changes
- Valve going wide open, then superheat rising, as charge leaks out
- Power-head failure and loose-bulb symptoms

Compromises:

- No bulb thermal lag, hunting, or external equaliser
- Flash gas reduces valve capacity only through lower inlet density
- Before the valve goes wide open, the model shows suction pressure creeping up slightly with flash gas; field data more often shows a small fall (distributor maldistribution is not modelled)

## Piston (fixed orifice)

Tier: **C**

Flow rises with head pressure and liquid density and falls with flash gas. Superheat floats with load and outdoor temperature, which is why piston systems are charged by superheat.

Shows well:

- Superheat rising with indoor load and falling with outdoor temperature
- Overcharge and low airflow causing floodback
- Undercharge starving the evaporator

Compromises:

- Real short-tube orifices choke, so their flow barely depends on suction pressure; this one does not choke
- Magnitudes of superheat change are approximate

## Charge and refrigerant distribution

Tier: **B**

Condensing temperature is adjusted until modelled inventory equals the charge. Subcooling is therefore an output: adding charge backs liquid up in the condenser; removing it empties the condenser first, then flash gas reaches the metering device. Nominal charge is whatever gives the design subcooling and superheat at the design point. Refrigerant distribution splits the charge by pressure side (high side: condenser, liquid line, discharge line and compressor shell; low side: evaporator and suction line) and by phase, using the same void fraction to divide two-phase zones into liquid and vapor mass.

Shows well:

- Where refrigerant sits and how it moves with conditions and faults
- The order of symptoms during a leak

Compromises:

- Absolute charge (about 5 lb) depends on assumed coil and line volumes
- No refrigerant dissolved in oil
- No accumulator or receiver to buffer charge
- The high/low split assumes a high-side compressor shell, as in most residential scrolls; the short line between metering device and evaporator is not counted

## Two-phase density (void fraction)

Tier: **B**

Vapour moves faster than liquid in two-phase flow, so more liquid is held than a well-mixed (homogeneous) model predicts. Quality is assumed to vary linearly along each zone.

Shows well:

- Realistic share of charge held in the condenser vs evaporator

Compromises:

- Zivi is one of several correlations; others can shift zone masses by 10-30 %

## Line set and compressor volumes

Tier: **B**

Each volume holds refrigerant at its line state. The liquid line holds about 10 % of the charge, so flash gas in the liquid line removes a noticeable amount of mass from the high side.

Shows well:

- Why long line sets need added charge
- Liquid-line flashing with restrictions or low charge

Compromises:

- No line heat gain/loss or pressure drop
- No line-length adjustment in the UI yet

## Liquid-line restriction

Tier: **C**

Liquid downstream of the restriction can flash, lowering density at the metering device. Subcooling is measured upstream at the condenser outlet; the temperature drop across the restriction appears as a lower liquid temperature at the metering device.

Shows well:

- High subcooling + high superheat + low suction signature
- Temperature drop across a plugged drier

Compromises:

- Restriction location is fixed
- No sweating/frosting of the drier

## Non-condensables

Tier: **C**

The compressor and head gauge see refrigerant saturation pressure plus air partial pressure. Condenser UA is reduced by 1 / (1 + p_air / 400 kPa). Subcooling calculated from the gauge reads high because the gauge pressure no longer matches the refrigerant saturation temperature.

Shows well:

- High head pressure with high apparent subcooling

Compromises:

- Air does not move, dissolve, or collect at the condenser outlet as it does in practice
- Blanketing factor is illustrative

## Fault definitions and expected symptoms

Tier: **C**

Severity maps are chosen so that 100 % is a clearly symptomatic but solvable fault. Key symptoms are regression-tested against the model; secondary symptoms may differ from the table in some conditions.

Shows well:

- Comparing fault signatures side by side
- Seeing how TXV and piston systems disguise or reveal faults differently

Compromises:

- Severity scales are not calibrated to measured fault intensity
- Expected-symptom tables are teaching guidance, not data from one unit

## Timeline: interpolated

Tier: **C**

A quick view of where the system ends up and how big the change is.

Shows well:

- Fast before/after comparison

Compromises:

- Every reading changes at the same time and rate, which is not what happens: it cannot show which symptom appears first

## Timeline: quasi-steady

Tier: **B**

Correct for changes slower than the system settles (minutes), such as leaks and fouling. Because charge distribution is solved each step, the sequence of symptoms emerges: during a leak subcooling falls first, then flash gas reaches the metering device, and only then does the evaporator starve.

Shows well:

- Order and timing of symptoms for slow faults
- Watching charge migrate between components

Compromises:

- No thermal mass or refrigerant-migration lag: sudden events (fan failure, start-up) jump straight to the new steady state
- The time axis is abstract; it is not minutes

## Not modelled

Tier: **-**

Start-up and shutdown transients, thermostat cycling, defrost and heating mode, frost growth, oil, compressor protection devices (only flagged), refrigerant pressure drops, multi-circuit distribution, variable-speed equipment.
