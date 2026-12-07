# 2022_05_04_D (RA980, 1.4 mm)

- `2022_05_04_D_test_log.xlsx`: test log, one row per specimen cut (210, template SLOWINTFAST_210). Fill in Tested, date, test reference on the lab PC, Result (Valid / Failed / Error - do not use), Problem, Comments. Strain rate = rate of the test actually run. Sheet Legend explains each column.
- `make_test_log.py`: makes the empty log from the cutting registry (`cutting-sheets/runs/MOD_A_LARGE_900x1140mm_WATERJET/registry.csv`). Refuses to overwrite an existing log (`--force` to start again).
