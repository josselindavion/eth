Cutting templates, Mohr lab, ETH Zurich (waterjet)

templates.pdf     every template: name, content (rate, type, angles, number), specimens drawn in colour,
                  rolling direction (RD = vertical on the plans)
cutting_list.pdf  the list for the workshop: materials in the cutting order, thickness, cutting plan
                  (DXF) and plan size of every sheet to cut
instructions.pdf  for each material: which sheet gets which template, and which DXF file to cut
dxf/              one DXF per template, sheet frame at the origin (bottom-left corner = clamp corner),
                  and a PDF with the same name (drawing of the sheet: RD, qualities, dimensions)
                  name: ETH_<RD>x<TD>mm_<NAME>_<sheets of the module>_SHEET_<sheet>_<version>
                  NAME: SLOW78 = slow, INT66 = intermediate (medium) rate, FAST66 = high rate,
                  INTFAST36 = intermediate + fast of campaign C
Every template: new geometries with their Mikrostegs and lead-ins (sample Muster_Anschnitt), 5 mm
between the pieces and in front of every lead-in, the clamping zones of Qualicut kept free, 1 waterjet
calibration part (WJ_CAL). Dummies on INT66 and INTFAST36: UT40 0 deg, code orientation 0 index 0, foot
notch beside the Mikrosteg: left = DUMMY_10 (slow), right = DUMMY_11 (int), both = DUMMY_12 (fast).

Sizes RD x TD in mm (RD = rolling direction, first value). Lay every template with its RD along the RD of
the sheet, in the bottom-left corner of the sheet.

ETH_600x500mm_SLOW78_2_SHEET_1_v20261216.dxf
    template SLOW78-1, 49 pieces, cut on: 2020_06_03_A-3, 2026_11_16_A-1
ETH_600x500mm_SLOW78_2_SHEET_2_v20261216.dxf
    template SLOW78-2, 38 pieces, cut on: 2020_06_03_A-5, 2026_11_16_A-2
ETH_600x500mm_INT66_1_SHEET_1_v20261216.dxf
    template INT66, 70 pieces, cut on: 2020_06_03_A-6, 2023_02_28_D-2, 2023_02_28_A-2, 2023_02_28_C-2
ETH_600x500mm_FAST66_1_SHEET_1_v20261216.dxf
    template FAST66, 73 pieces, cut on: 2020_06_03_A-1, 2023_02_28_D-1, 2023_02_28_A-1, 2023_02_28_C-1
ETH_600x500mm_INTFAST36_1_SHEET_1_v20261216.dxf
    template INTFAST36, 40 pieces, cut on: 2025_11_25_B-1
