# XZ manipulator archive manifest

Use the [16 production designs](../Production/README.md) for fabrication. These files preserve the NX baseline, design alternatives and earlier analyses. A valid solid is not necessarily interchangeable: the comparisons below use **installed** coordinates in mm and common volumes in mm³. The five standalone comparison solids cleared the selected head at Y offsets −75, 0 and +125; their conflicts were with frame hardware or adjustment datums.

## Baseline

[FullAsm.stpx](Baseline/FullAsm.stpx) retains the original occurrences and transforms. External file locations follow the split between [original fabricated parts](Baseline/), [COTS](../COTS/) and [reference-only sources](../COTS/Reference/). Use the [audit matrices](../Production/Frame/baseline_audit.json) for local-to-world placement. `baseline_full_asm.step`, `baseline_back.png` and `baseline_iso.png` document that same prior configuration. Replacements are in [Frame/parts](../Production/Frame/parts/) and [1:1 parts](../Production/X_Carriage_Optimal/variants/ratio_1_to_1/parts/).

| Original `.stp` | Replacement | Selection evidence |
| --- | --- | --- |
| `ZGantry` | `ZGantry` | HGH face X 48, holes Y ±13 at Z 27.46/53.46; flipped T8 flange Z 32.460157. Volume 27,206.87 → 22,371.217. |
| `Z-StepperMount` | `Z-StepperMount` | Z −90.56 flange, 3 mm motor grip, two M4 clamps. Volume 20,229.54 → 44,014.177. |
| `ZaxisTopMount` | `ZaxisTopMount` | Seat Z 156, flange X 60.95, M5 ears Y ±18. Volume 14,462.11 → 29,997.425. |
| `X-StepperMount` | `X-StepperMount` | Flange X 68.99, axis Y −53.20 / Z 26.62; 6.30 fork around 6.00 saddle. Volume 18,040.24 → 14,400.343. |
| `Encoder-Housing-x`, `Encoder-Housing-z` | Same names in Frame | X seat 18.481 and Z seat −152.200; reported eccentricities 0.001 and 0 respectively. |
| `X-Carriage` | `Bridge` + `Yoke` | Former volume 40,155.01; new structural load path 18,614.388 + 11,041.843. MGN12H uses 20 mm pitch rather than the original C-block’s 15 mm. |
| `tabs` × 2 | `Rack` opposing `Yoke` | Two 227.59 tabs become one 1,811.627 rack with four clamp screws; count Yoke once. |

`Z-Rod-Bearing.stp` is an unchanged purchased KFL08, not a ninth custom design. The second 300 mm MGN rail file has zero solids and the MGN12C is for old assemblies only. The production idler pair, limit and spindle drive have no direct original custom equivalents.

## Superseded design groups

| Archive location | Reason retired and replacement |
| --- | --- |
| [Redesign_Legacy](Redesign_Legacy/) — `xcarriage_v2*`, `theta_head_v2*`, `theta_*`, `parts/` and `parts_print/` | Old carriage, paired tabs, 30:30 theta stack and bench coupon. The [integrated 36:36 head](../Production/X_Carriage_Optimal/variants/ratio_1_to_1/) replaces ten installed prints with seven, reducing solid PLA from 80.961 to 57.853 g (28.54%) and printed centroid offset from 22.122 to 13.215 mm. This comparison is against v2, not NX. |
| [Prototypes](Redesign_Legacy/prototypes/), `build_prototypes.py`, `run_fea_study.py`, `run_final_fea.py`, `final_fea_report.json`, inspection sections and historic renders | Gantry A/B, base A/B and early load studies predate the locked Frame and 1:1 carriage. Use the frame parts above and [shared head study](../Production/X_Carriage_Optimal/fem_study.json) for its specified loads only; the older four-part study is not a 1:1 analysis. |
| [Alternative kit](Redesign_Legacy/XCarriage_Alt/) | Nine prints at 82.566 g vs seven at 57.853 g; replaced by the complete 1:1 package. Includes its own print files, reports, solver and mating previews. |
| [Legacy guide](Redesign_Legacy/ASSEMBLY_GUIDE.md), [master and stages 4/6](Redesign_Legacy/BOM/), plates, `make_assembly_guide.py`, `build_redesign.py`, `verify_redesign.py`, `verification_report.json` | Mixed 18-print system, not the current assembly. Use [stages 1/2/3/5](../Production/Frame/BOM/) and the [1:1 BOM](../Production/X_Carriage_Optimal/BOM.md) plus the rail and detector hardware listed in Production. Keep these scripts: production still imports geometry, stock and preview helpers. |
| [Standalone X carriage](Standalone_Redesigns/X_Carriage/) | Separate rotary union, 20:20 module 1.5 at 30 mm centres; 12 designs, 14 installed prints. Replaced by the seven 36:36 module-1 prints at 36 mm centres. |
| [Standalone idler](Standalone_Redesigns/X_Idler/) | Axis Y 306, range 300–312 vs locked 284, range 279–289. Body overlaps clamp screws by 177.055866 and 136.414597; slider overlaps M4 tensioner by 58.606808. Use `X-Idler-Housing` and `X-Idler-Slider`. |
| [Standalone top](Standalone_Redesigns/Z_TopMount/) | Bearing seat Z 181.40 vs 156.00, X 61.00 vs 60.95; 3,630.019120 overlap with KFL08. Use `ZaxisTopMount`. |
| [Standalone Z motor](Standalone_Redesigns/Z_StepperMount/) | Near-matching flange but 8 mm deck and five M5 clamps. Bottom Z −201 vs −130; 553.602006 overlap with limit at index −62. Use `Z-StepperMount`. The original stock shaft-end overlap reported here (9.850 mm) still warrants a physical check. |
| [Standalone limit](Standalone_Redesigns/Z_Limit/) | Index +16 vs −35: lower-travel probe gap 8.640313 vs 2.000000. Moving the old 7.4 mm ear down 51 mm creates 88.668311 overlap with the inner washer. Use `Z-Limit` (7 mm ear, range −62…119). |
| [Optimal alternatives](X_Carriage_Optimal_Unused/) | Parent 46T:26T reduction, its two gears, assembly, drawing, views and report, plus the [32T:40T overdrive](X_Carriage_Optimal_Unused/ratio_overdrive/). Both change the motor-to-spindle ratio. Use **both** 36T gears together. Five shared structural masters stay in Production. |
| [Six replay GLBs](glb/) | Historical `static_column`, `z_leadscrew`, `z_boom`, `x_saddle`, `r_motor_gear` and `r_nozzle_gear` preserve the original 20T replay, not fabrication geometry. The RTT tools still consume these files. Use the [installed STEP](../Wiring_Parts/xz_manipulator_full_optimal.step) for current integration. |

## Integration evidence

The selected 53-solid head has seven intentional insert overlaps (13.565754 mm³ each) and no unintended internal interference. Installing both short fixtures would duplicate **13,380.149687 mm³** of boom and **11,602.501670 mm³** of rail. With the fixtures removed, the 51 occurrences clear the nine locked frame parts at Y offsets −75, 0 and +125 (459 pairs per pose) and the 146 stock/hardware occurrences at nominal (7,446 pairs). Bridge-to-MGN12H contact is 1,009.386548 mm²; Rack-to-boom gap is 2.039794 mm. These sampled checks do not qualify belt motion or all vendor-to-vendor fits.
