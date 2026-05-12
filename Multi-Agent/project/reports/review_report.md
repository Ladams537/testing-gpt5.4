# Hardware Review Report: EnviroSense Control Board Rev B

## Executive Summary
- Status: **FAIL**
- Critical issues: **8**
- Warnings: **25**
- New cross-review findings: **2**
- Messages exchanged: **76**

## Bom Cost Findings
- [warning] **U3 has elevated obsolescence risk** (`9bdf7c5f-b69f-4a4e-b30e-e2d432ccdcb6`)
  REG-3V3-HOT is active and has been in the market for 13 years.
  Recommendation: Replace REG-3V3-HOT with a current-life-cycle alternative before release.
- [warning] **U3 is a BOM cost outlier** (`4ed65cc9-112a-4653-93ee-f75cc3e2a293`)
  REG-3V3-HOT costs $3.40, materially above the $2.17 category median.
  Recommendation: Evaluate lower-cost alternatives for REG-3V3-HOT without violating electrical margins.
- [warning] **U8 has elevated obsolescence risk** (`d4dde9c0-072a-4e35-9615-924ff32c5e36`)
  CAN-LEGACY-5V is nrnd and has been in the market for 20 years.
  Recommendation: Replace CAN-LEGACY-5V with a current-life-cycle alternative before release.
- [warning] **U8 is a BOM cost outlier** (`256ed9c2-aa07-4fae-aa65-52bf6dd9eda6`)
  CAN-LEGACY-5V costs $2.80, materially above the $1.50 category median.
  Recommendation: Evaluate lower-cost alternatives for CAN-LEGACY-5V without violating electrical margins.
- [warning] **U8 is single-sourced** (`992e9329-8a8d-4065-8c92-46bcd524c297`)
  CAN-LEGACY-5V is only available from a single source, increasing supply continuity risk.
  Recommendation: Qualify at least one alternate source or replacement for CAN-LEGACY-5V.

## Manufacturability Findings
- [critical] **SPI_SCK trace width is below fab minimum** (`b505bb8d-ac8e-4f27-95d8-b63c94e6a83b`)
  SPI_SCK is 0.085 mm wide, below the 0.100 mm requirement for standard_4mil.
  Recommendation: Widen SPI_SCK or move it to a fab process that supports finer geometry.
- [critical] **Via on USB_DP violates drill or annular rules** (`e67a5173-3b46-413f-abfe-f16b0da5e95d`)
  USB_DP uses a 0.180 mm drill and 0.070 mm annular ring, below the fab limits.
  Recommendation: Increase via drill or pad diameter on USB_DP to meet fab capabilities.
- [warning] **Board outline is awkward for standard panelization** (`b55cdab0-3155-4578-b802-28bb1bfd60cc`)
  The board plus 4.0 mm rails requires 104.0 x 66.0 mm, exceeding the standard 100 x 100 mm panel.
  Recommendation: Adjust board outline or rail strategy so the design fits a standard assembly panel.
- [warning] **CAN_BUS lacks any rework footprint for the missing termination** (`9206273e-6e7a-4d23-8d7d-3ae88e0f9f6b`)
  CAN_BUS has no reserved footprint near the connector, so adding the missing termination would require a board respin rather than a simple ECO.
  Recommendation: Reserve a DNI termination footprint for CAN_BUS in the next layout iteration.
- [warning] **J4 is not compatible with standard pick-and-place flow** (`58a68d1d-60fd-4e19-9a20-a880dd865c96`)
  J4 requires manual placement or a special feeder, which breaks the standard assembly flow.
  Recommendation: Use a compatible alternate package or plan a dedicated manual assembly step for J4.
- [warning] **R24 is prone to tombstoning** (`5e2d0967-3a44-4583-86b0-903101871837`)
  R24 has 41% pad copper imbalance in a 0402 package.
  Recommendation: Balance copper and thermal relief around R24 to reduce tombstoning risk.
- [warning] **R25 is prone to tombstoning** (`4b1a3888-d04e-4e46-9f53-2c29d4d0407f`)
  R25 has 38% pad copper imbalance in a 0402 package.
  Recommendation: Balance copper and thermal relief around R25 to reduce tombstoning risk.
- [warning] **SPI_SCK spacing is below fab minimum** (`277286c8-8bfc-4046-be41-dbb88cfff9d2`)
  SPI_SCK only maintains 0.080 mm spacing, below the 0.100 mm fabrication minimum.
  Recommendation: Increase spacing around SPI_SCK to meet fab clearance limits.
- [warning] **U1 has elevated solder-bridging risk** (`e0b45594-823b-491f-8427-3ffd112c7dc9`)
  U1 uses 0.40 mm pitch in a congested region, raising bridging risk.
  Recommendation: Open spacing around U1 or tighten stencil/paste strategy before manufacture.
- [warning] **U1 placement density is too high for robust assembly** (`00ef7d99-c335-4853-bf76-e8ab5adffe4c`)
  The area around U1 reaches 11.5 components/cm^2, above the 9.0 guideline.
  Recommendation: Spread passives away from U1 to create assembly escape room and probe access.
- [warning] **USB_DN spacing is below fab minimum** (`1f261bf8-4fad-4788-b72a-ecf8e34826b5`)
  USB_DN only maintains 0.080 mm spacing, below the 0.100 mm fabrication minimum.
  Recommendation: Increase spacing around USB_DN to meet fab clearance limits.
- [warning] **USB_DP spacing is below fab minimum** (`b5ba8d2c-a992-490b-8ac1-c590eba4d55e`)
  USB_DP only maintains 0.080 mm spacing, below the 0.100 mm fabrication minimum.
  Recommendation: Increase spacing around USB_DP to meet fab clearance limits.

## Power Findings
- [critical] **1V8 rail exceeds U5 current limit** (`b8096b80-043e-4a0b-b1cc-6bf037e8bbc1`)
  U5 must source 0.165 A on 1V8, exceeding its 0.150 A limit.
  Recommendation: Increase 1V8 supply capacity or redistribute loads away from U5.
- [critical] **3V3 rail exceeds U3 current limit** (`f88947b7-a88b-4bfe-81d6-567b8a1b9626`)
  U3 must source 0.828 A on 3V3, exceeding its 0.600 A limit.
  Recommendation: Increase 3V3 supply capacity or redistribute loads away from U3.
- [critical] **U3 has insufficient thermal margin** (`691e9b6f-a038-4c95-92a2-da0478badc5d`)
  U3 reaches 128.2 C at 55.0 C ambient, leaving -3.2 C margin.
  Recommendation: Reduce dissipation on U3 or replace it with a regulator that has more thermal headroom.
- [critical] **U8 lacks adequate 5V decoupling** (`c0c2d637-00f6-428e-8f84-b407109e314c`)
  U8 needs 1 local capacitor(s) on 5V within 4.0 mm, but only 0 are recorded at undefined mm.
  Recommendation: Place the missing 5V decoupling capacitors closer to U8.
- [warning] **5V rail has limited current headroom** (`c931a9ce-b39f-40f6-a905-197bd54f7179`)
  5V is loaded to 0.978 A, leaving less than 10% margin on U4.
  Recommendation: Increase margin on 5V before production release.

## Signal Integrity Findings
- [critical] **CAN_BUS is missing required termination** (`b401d0d0-a919-407c-b49f-a5c11c7c9fbf`)
  CAN_BUS requires termination for its bus topology, but no termination resistor is present.
  Recommendation: Add the required termination network for CAN_BUS at the bus endpoint.
- [critical] **USB_HS differential pair exceeds skew tolerance** (`5aff4cea-b75f-4ffd-b1c0-921b9eb657a4`)
  USB_HS members differ by 5.20 mm, exceeding the 0.75 mm limit.
  Recommendation: Length-match the USB_HS pair before sign-off.
- [warning] **CAN_H has an excessive routing stub** (`b3664180-1933-492d-acd7-3348057e6429`)
  CAN_H includes a 18.0 mm stub, exceeding the 10.0 mm guideline.
  Recommendation: Shorten the branch stub on CAN_H or route it in-line.
- [warning] **CAN_L has an excessive routing stub** (`78384dc5-f848-4792-abcf-01853d7a128a`)
  CAN_L includes a 17.0 mm stub, exceeding the 10.0 mm guideline.
  Recommendation: Shorten the branch stub on CAN_L or route it in-line.
- [warning] **RS485_A has an excessive routing stub** (`ca25d9c8-d701-4a4d-8b6f-32961a96bc24`)
  RS485_A includes a 16.0 mm stub, exceeding the 10.0 mm guideline.
  Recommendation: Shorten the branch stub on RS485_A or route it in-line.
- [warning] **SPI_SCK has elevated crosstalk risk** (`412d03c6-e621-41f0-8b19-26edc7402947`)
  SPI_SCK runs 29.0 mm next to USB_DP with only 0.08 mm spacing.
  Recommendation: Increase spacing or change layer assignment to reduce coupling on SPI_SCK.
- [warning] **U8 supply decoupling gap threatens interface edge quality** (`7b5cdd35-f295-44ba-80d9-0a05714d1867`)
  U8 lacks local supply decoupling, increasing common-mode noise and edge distortion risk on CAN_H, CAN_L.
  Recommendation: Add the missing local decoupling at U8 before re-evaluating bus integrity.
- [warning] **USB_DN has elevated crosstalk risk** (`bacbc5b6-f0a8-4a96-9c46-460e091abc6a`)
  USB_DN runs 24.0 mm next to USB_DP with only 0.08 mm spacing.
  Recommendation: Increase spacing or change layer assignment to reduce coupling on USB_DN.
- [warning] **USB_DN impedance deviates from target** (`80c4a67c-a2dc-4473-a0f0-3260a2fdc533`)
  USB_DN is routed at 79.0 ohm versus a 90.0 ohm target (12.2% error).
  Recommendation: Retune stackup or trace geometry so USB_DN meets its impedance target.
- [warning] **USB_DP has elevated crosstalk risk** (`cb702293-369b-46e8-8bd0-a4caa6f091fb`)
  USB_DP runs 24.0 mm next to USB_DN, SPI_SCK with only 0.08 mm spacing.
  Recommendation: Increase spacing or change layer assignment to reduce coupling on USB_DP.
- [warning] **USB_DP impedance deviates from target** (`22504a11-a418-469d-a6f3-f842ef2b2b0f`)
  USB_DP is routed at 78.0 ohm versus a 90.0 ohm target (13.3% error).
  Recommendation: Retune stackup or trace geometry so USB_DP meets its impedance target.

## Cross-Domain Correlations
- **U8 supply decoupling gap threatens interface edge quality** links findings c0c2d637-00f6-428e-8f84-b407109e314c.
  U8 lacks local supply decoupling, increasing common-mode noise and edge distortion risk on CAN_H, CAN_L.
- **CAN_BUS lacks any rework footprint for the missing termination** links findings b401d0d0-a919-407c-b49f-a5c11c7c9fbf.
  CAN_BUS has no reserved footprint near the connector, so adding the missing termination would require a board respin rather than a simple ECO.

## Conflict Resolution
- **U3 is a BOM cost outlier**
  Decision: Accept power objection and downgrade or reject the original recommendation.
  Rationale: Reject LDO33-500: 3V3 already draws 0.828 A, above the alternative's 0.500 A limit.

## Recommended Actions
1. [critical] Increase 1V8 supply capacity or redistribute loads away from U5. (power)
2. [critical] Increase 3V3 supply capacity or redistribute loads away from U3. (power)
3. [critical] Reduce dissipation on U3 or replace it with a regulator that has more thermal headroom. (power)
4. [critical] Place the missing 5V decoupling capacitors closer to U8. (power)
5. [critical] Add the required termination network for CAN_BUS at the bus endpoint. (signal_integrity)
6. [critical] Length-match the USB_HS pair before sign-off. (signal_integrity)
7. [critical] Widen SPI_SCK or move it to a fab process that supports finer geometry. (manufacturability)
8. [critical] Increase via drill or pad diameter on USB_DP to meet fab capabilities. (manufacturability)
9. [warning] Increase margin on 5V before production release. (power)
10. [warning] Shorten the branch stub on CAN_H or route it in-line. (signal_integrity)
11. [warning] Shorten the branch stub on CAN_L or route it in-line. (signal_integrity)
12. [warning] Shorten the branch stub on RS485_A or route it in-line. (signal_integrity)
13. [warning] Increase spacing or change layer assignment to reduce coupling on SPI_SCK. (signal_integrity)
14. [warning] Add the missing local decoupling at U8 before re-evaluating bus integrity. (signal_integrity)
15. [warning] Increase spacing or change layer assignment to reduce coupling on USB_DN. (signal_integrity)
16. [warning] Retune stackup or trace geometry so USB_DN meets its impedance target. (signal_integrity)
17. [warning] Increase spacing or change layer assignment to reduce coupling on USB_DP. (signal_integrity)
18. [warning] Retune stackup or trace geometry so USB_DP meets its impedance target. (signal_integrity)
19. [warning] Adjust board outline or rail strategy so the design fits a standard assembly panel. (manufacturability)
20. [warning] Reserve a DNI termination footprint for CAN_BUS in the next layout iteration. (manufacturability)
21. [warning] Use a compatible alternate package or plan a dedicated manual assembly step for J4. (manufacturability)
22. [warning] Balance copper and thermal relief around R24 to reduce tombstoning risk. (manufacturability)
23. [warning] Balance copper and thermal relief around R25 to reduce tombstoning risk. (manufacturability)
24. [warning] Increase spacing around SPI_SCK to meet fab clearance limits. (manufacturability)
25. [warning] Open spacing around U1 or tighten stencil/paste strategy before manufacture. (manufacturability)
26. [warning] Spread passives away from U1 to create assembly escape room and probe access. (manufacturability)
27. [warning] Increase spacing around USB_DN to meet fab clearance limits. (manufacturability)
28. [warning] Increase spacing around USB_DP to meet fab clearance limits. (manufacturability)
29. [warning] Replace REG-3V3-HOT with a current-life-cycle alternative before release. (bom_cost)
30. [warning] Evaluate lower-cost alternatives for REG-3V3-HOT without violating electrical margins. (bom_cost)
31. [warning] Replace CAN-LEGACY-5V with a current-life-cycle alternative before release. (bom_cost)
32. [warning] Evaluate lower-cost alternatives for CAN-LEGACY-5V without violating electrical margins. (bom_cost)
33. [warning] Qualify at least one alternate source or replacement for CAN-LEGACY-5V. (bom_cost)
34. [critical] Accept power objection and downgrade or reject the original recommendation. (conflict_resolution)
