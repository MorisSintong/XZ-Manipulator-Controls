# XZ manipulator production parts

**Print one of each of the 16 designs below.** The installed reference is the [full manipulator STEP](../Wiring_Parts/xz_manipulator_full_optimal.step). Its head is **36T Wheel : 36T Pinion**, module 1, 36 mm centres. The [archive manifest](../Archive/ARCHIVE_MANIFEST.md) identifies incompatible alternatives.

| Quantity | Fabricated parts | Files |
| ---: | --- | --- |
| 3 | `ZGantry`, `Z-StepperMount`, `ZaxisTopMount` | [Frame parts](Frame/parts/) |
| 3 | `X-StepperMount`, `X-Idler-Housing`, `X-Idler-Slider` | [Frame parts](Frame/parts/) |
| 3 | `Encoder-Housing-x`, `Encoder-Housing-z`, `Z-Limit` | [Frame parts](Frame/parts/) |
| 7 | `Bridge`, `Keeper`, `Wheel`, `Pinion`, `Collet`, `Rack`, `Yoke` | [1:1 head parts](X_Carriage_Optimal/variants/ratio_1_to_1/parts/) |

Frame STLs and [frame print STEPs](Frame/parts_print/) are bed-oriented; `Frame/parts/*.step` are in installed coordinates. The seven head STEP/STL pairs are bed-oriented. Use the [head assembly](X_Carriage_Optimal/variants/ratio_1_to_1/optimal_xcarriage_asm.step) for installed coordinates. The five [shared masters](X_Carriage_Optimal/parts/) are duplicates, **not** additional prints. Generators are Python/build123d sources, not the historical FreeCAD alternatives.

## Installation and procurement

- Use the [frame BOMs](Frame/BOM/) and [plates](Frame/guide/) for stages 1, 2, 3 and 5, then the [head BOM](X_Carriage_Optimal/BOM.md) and [assembly instructions](X_Carriage_Optimal/README.md). The old master BOM includes the wrong head. Include a full 300 mm MGN12 rail, MGN12H block (20 × 20 mm pattern) and the Z-limit stack: LJ12A3, two M5×35 screws, washers and slot nuts, two AF19 M12 jam nuts and rings. The nominal probe index is Z −35 mm with 2 mm target gap; verify the actual trip point.
- [COTS](../COTS/) holds 14 installed vendor sources, including the unchanged KFL08. [Reference](../COTS/Reference/) holds only the old MGN12C and the empty companion rail file. [SKR_Enclosure](../SKR_Enclosure/) and [Wiring_Parts](../Wiring_Parts/) remain separate at CAD root and do not count toward the 16.
- The [frame donor](Frame/redesign_full_asm.step) still contains a retired head; the [idler preview](Frame/xidler_v2_mated.step) includes fixtures. The wiring builder selects frame and hardware occurrences, adds `Z-Limit` separately and installs **51 of 53** head occurrences. The two short `2020` and `MGN12` fixtures duplicate the installed boom and rail. Keep the MGN12H.
- Before operating, check belt routing under tension through travel (backing centre 9.22 mm above nominal tangent), X magnet clearance (0 mm nominal), Z encoder screw projection (0.8 mm head vs 0.6 mm space), shaft lengths and coupling engagement. The [head report](X_Carriage_Optimal/variants/ratio_1_to_1/verification_report.json) is not a full-machine safety or manufacturing approval.

## Rebuild the wiring reference

From the repository root with the build123d interpreter and vendor STEP sources present:

```text
python -B -m Hardware.CAD.Wiring_Parts.build_full_manipulator_optimal
python -B -m Hardware.CAD.Wiring_Parts.pack_models
```

These refresh the installed STEP and the two embedded model bundles for the [offline workbench](../../../docs/wiring-visualization/README.md). Keep the archive available: frame generators and comparison checks import shared helpers and read historical inputs there.
