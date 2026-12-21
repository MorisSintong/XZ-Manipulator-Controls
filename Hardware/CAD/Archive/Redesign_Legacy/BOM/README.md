# XZ + Theta Manipulator v2 — Section-Specific Bills of Materials

**Archived 18-piece configuration only.** These BOMs describe the [legacy guide](../ASSEMBLY_GUIDE.md) and [mixed donor](../../../Production/Frame/redesign_full_asm.step), not the [production set](../../../Production/README.md). Each item is counted **once**, in the stage where it is first staged or installed.

## Stage Files

| Stage | Markdown BOM | CSV (Excel / Procurement) | Installed Prints | Screws/Bolts | Hex Nuts | T-Nuts | Brass Inserts | COTS |
|---|---|---|---:|---:|---:|---:|---:|---:|
| **1 · Z Tower Base** | [Stage1_Z_Base_BOM.md](../../../Production/Frame/BOM/Stage1_Z_Base_BOM.md) | [Stage1_Z_Base_BOM.csv](../../../Production/Frame/BOM/Stage1_Z_Base_BOM.csv) | 2 | 9 | 0 | 2 | 3 | 7 |
| **2 · Z Top Cap & Bearing** | [Stage2_Z_Top_BOM.md](../../../Production/Frame/BOM/Stage2_Z_Top_BOM.md) | [Stage2_Z_Top_BOM.csv](../../../Production/Frame/BOM/Stage2_Z_Top_BOM.csv) | 2 | 6 | 2 | 0 | 2 | 3 |
| **3 · Z Gantry & X Drive** | [Stage3_Z_Gantry_X_Drive_BOM.md](../../../Production/Frame/BOM/Stage3_Z_Gantry_X_Drive_BOM.md) | [Stage3_Z_Gantry_X_Drive_BOM.csv](../../../Production/Frame/BOM/Stage3_Z_Gantry_X_Drive_BOM.csv) | 2 | 19 | 4 | 2 | 3 | 7 |
| **4 · X Carriage & Belt Lock** | [Stage4_X_Carriage_Belt_BOM.md](Stage4_X_Carriage_Belt_BOM.md) | [Stage4_X_Carriage_Belt_BOM.csv](Stage4_X_Carriage_Belt_BOM.csv) | 3 | 8 | 0 | 0 | 4 | 3 |
| **5 · X Idler Tensioner** | [Stage5_X_Idler_Tensioner_BOM.md](../../../Production/Frame/BOM/Stage5_X_Idler_Tensioner_BOM.md) | [Stage5_X_Idler_Tensioner_BOM.csv](../../../Production/Frame/BOM/Stage5_X_Idler_Tensioner_BOM.csv) | 2 | 4 | 2 | 2 | 0 | 1 |
| **6 · Theta Rotary-Vacuum Head** | [Stage6_Theta_Head_BOM.md](Stage6_Theta_Head_BOM.md) | [Stage6_Theta_Head_BOM.csv](Stage6_Theta_Head_BOM.csv) | 7 | 12 | 2 | 0 | 6 | 6 |
| **Master Total** | [Master_BOM.csv](Master_BOM.csv) | — | **18** *(+1 bench coupon)* | **58** | **10** | **6** | **18** | **27** |

## Summary Notes
- **Total installed 3D-printed PLA+ mass (solid CAD @ 1.24 g/cm³):** **`283.63 g`** across `17` designs / `18` installed pieces (plus `4.00 g` `Theta-FitCoupon.stl` bench-only test piece).
- **M3×8 or M3×10 SHCS:** choose six screws total for the Stage 3 T8 flange (2) and Stage 4 keepers (4), not six of each. The motor and cartridge screws retain their specified lengths.
- **Print settings (all parts):** PLA+, `0.4 mm` nozzle, `0.2 mm` layer height, `4` walls, **0 supports** using the pre-oriented STLs in [legacy head](../parts/) and [frame](../../../Production/Frame/parts/) folders.
- **Hardware exclusions:** Rail mounting screws, pulley set-screws, coupler grub screws, magnet adhesive, and wiring harnesses belong to their respective purchased kits.
