"""Make the test log (Excel) of material 2022_05_04_D (RA980, 1.4 mm), one row per specimen cut.

Specimens: cutting registry of template SLOWINTFAST_210 (module A_LARGE, 900 x 1140 mm), LASER strips excluded.
Run once from the repo root:  py -3.1 2022_05_04_D/make_test_log.py
It refuses to overwrite an existing log (your entries would be lost).
"""
import csv
import os
import sys

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
REGISTRY = os.path.join(REPO, 'cutting-sheets', 'runs', 'MOD_A_LARGE_900x1140mm_WATERJET', 'registry.csv')
OUT = os.path.join(HERE, '2022_05_04_D_test_log.xlsx')
MATERIAL, GRADE, THICK = '2022_05_04_D', 'RA980', '1.4 mm'

RATES = ['slow', 'medium', 'high']
TYPE_ORDER = ['UT40', 'NT20', 'NT06', 'CHD48', 'SHLD', 'SHMD', 'SHHD', 'MNAK_RECT_FULL', 'MNAK_RECT_HOLE']
TESTED = ['Yes', 'No']
RESULTS = ['Valid', 'Failed', 'Error - do not use']
PROBLEMS = ['Wrong strain rate', 'Fracture outside gauge', 'Slip in the grips', 'DIC / camera problem',
            'Acquisition / trigger problem', 'Specimen damaged before test', 'Wrong specimen mounted', 'Other']

F = 'Arial'
BOLD = Font(name=F, bold=True, size=10)
NORMAL = Font(name=F, size=10)
GREY = Font(name=F, size=10, color='7F7F7F')
AUTO = Font(name=F, size=10, italic=True, color='595959')       # computed cells
MUTED = Font(name=F, size=9, italic=True, color='7F7F7F')
TITLE = Font(name=F, bold=True, size=16)
SUB = Font(name=F, size=10, italic=True, color='7F7F7F')
HEAD = Font(name=F, bold=True, size=9, color='FFFFFF')
SECTION = Font(name=F, bold=True, size=9, color='404040')
THIN = Side(style='thin', color='D9D9D9')
MID = Side(style='thin', color='808080')
DARK = Side(style='medium', color='404040')
HEAD_FILL = PatternFill('solid', fgColor='404040')       # header: columns filled automatically
INPUT_HEAD = PatternFill('solid', fgColor='7F7F7F')      # header: columns to fill in
FIXED_FILL = PatternFill('solid', fgColor='F2F2F2')      # body: columns filled automatically
CENTER = Alignment(horizontal='center', vertical='center', wrap_text=True)
LEFT = Alignment(horizontal='left', vertical='center', wrap_text=True, indent=1)


def rate_of(index):
    return RATES[(index - 1) // 3]


def load():
    rows = []
    for r in csv.DictReader(open(REGISTRY)):
        if r['alias'] == 'LASER':
            continue
        i = int(r['index'])
        rows.append(dict(type=r['alias'], angle=int(r['angle_deg']), rate=rate_of(i), repeat=(i - 1) % 3 + 1, index=i))
    rows.sort(key=lambda d: (RATES.index(d['rate']), TYPE_ORDER.index(d['type']), d['angle'], d['repeat']))
    return rows


def header(ws, row, cols, fills):
    for j, (name, width) in enumerate(cols, 1):
        c = ws.cell(row=row, column=j, value=name.upper())
        c.font, c.alignment, c.fill = HEAD, CENTER, fills[j - 1]
        c.border = Border(left=Side(style='thin', color='FFFFFF'), bottom=DARK)
        ws.column_dimensions[c.column_letter].width = width


def specimens_sheet(wb, rows):
    ws = wb.active
    ws.title = 'Specimens'
    cols = [('No.', 6), ('Type', 17), ('Angle (°)', 9), ('Index', 8), ('Strain rate', 11), ('Repeat', 8),
            ('Tested', 9), ('Test date', 12), ('Test reference (lab PC)', 26), ('Result', 18),
            ('Problem', 26), ('Measured rate (1/s)', 12), ('Use in analysis', 11), ('Comments', 45)]
    fills = [HEAD_FILL] * 6 + [INPUT_HEAD] * 6 + [HEAD_FILL, INPUT_HEAD]
    header(ws, 1, cols, fills)
    ws.row_dimensions[1].height = 36
    n = len(rows)
    for k, d in enumerate(rows, 2):
        prev = rows[k - 3] if k > 2 else None
        new_rate = prev is None or prev['rate'] != d['rate']
        new_block = prev is None or (prev['type'], prev['angle']) != (d['type'], d['angle'])
        top = DARK if (new_rate and prev) else (MID if new_block else THIN)
        vals = [k - 1, d['type'], d['angle'], d['index'], d['rate'], d['repeat'], 'No', None, None, None, None,
                None, '=IF(AND(G%d="Yes",J%d="Valid"),"Yes","No")' % (k, k), None]
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=k, column=j, value=v)
            c.border = Border(left=THIN, right=THIN, top=top, bottom=THIN)
            c.alignment = LEFT if j in (2, 9, 11, 14) else CENTER
            c.font = NORMAL
            if j <= 6 or j == 13:
                c.fill = FIXED_FILL
        ws.cell(row=k, column=1).font = GREY
        ws.cell(row=k, column=2).font = BOLD if (new_rate or prev['type'] != d['type']) else NORMAL
        ws.cell(row=k, column=5).value = d['rate'].upper()
        ws.cell(row=k, column=13).font = AUTO
        ws.cell(row=k, column=14).font = Font(name=F, size=10, italic=True)
        ws.cell(row=k, column=8).number_format = 'yyyy-mm-dd'
        ws.cell(row=k, column=12).number_format = '0'
        ws.row_dimensions[k].height = 18
    last = n + 1
    for col, items in (('G', TESTED), ('J', RESULTS), ('K', PROBLEMS)):
        dv = DataValidation(type='list', formula1='"%s"' % ','.join(items), allow_blank=True)
        dv.error, dv.errorTitle = 'Choose a value from the list (see sheet Legend).', 'Invalid entry'
        ws.add_data_validation(dv)
        dv.add('%s2:%s%d' % (col, col, last))
    dv = DataValidation(type='date', operator='greaterThan', formula1='DATE(2020,1,1)', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add('H2:H%d' % last)
    ws.freeze_panes = 'C2'
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation = 'landscape'
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = '1:1'
    return last


def summary_sheet(wb, last, rows):
    ws = wb.create_sheet('Summary', 0)
    ws.sheet_view.showGridLines = False
    ws['A1'] = 'TEST LOG – %s' % MATERIAL
    ws['A1'].font = TITLE
    ws['A2'] = 'Counts update automatically from the sheet Specimens.'
    ws['A2'].font = SUB
    info = [('GRADE', GRADE), ('THICKNESS', THICK), ('CUTTING TEMPLATE', 'SLOWINTFAST_210 (900 × 1140 mm)'),
            ('SPECIMENS', '=COUNTA(Specimens!A2:A%d)' % last)]
    for i, (k, v) in enumerate(info, 4):
        ws.cell(row=i, column=1, value=k).font = SECTION
        c = ws.cell(row=i, column=2, value=v)
        c.font, c.alignment = NORMAL, Alignment(horizontal='left')
    r0 = 9
    cols = [('Type', 20), ('Strain rate', 13), ('Specimens', 12), ('Tested', 11), ('Valid', 11),
            ('Failed', 11), ('Error', 11), ('To test', 11)]
    header(ws, r0, cols, [HEAD_FILL] * len(cols))
    ws.row_dimensions[r0].height = 26
    S = "Specimens!$%s$2:$%s$" + str(last)
    rng = {k: S % (k, k) for k in 'BEGJ'}
    present = set((d['type'], d['rate']) for d in rows)
    r = r0
    for t in TYPE_ORDER:
        first = True
        for rate in RATES:
            if (t, rate) not in present:
                continue
            r += 1
            base = '%s,$A%d,%s,$B%d' % (rng['B'], r, rng['E'], r)
            vals = [t, rate.upper(), '=COUNTIFS(%s)' % base, '=COUNTIFS(%s,%s,"Yes")' % (base, rng['G']),
                    '=COUNTIFS(%s,%s,"Valid")' % (base, rng['J']), '=COUNTIFS(%s,%s,"Failed")' % (base, rng['J']),
                    '=COUNTIFS(%s,%s,"Error - do not use")' % (base, rng['J']), '=C%d-D%d' % (r, r)]
            for j, v in enumerate(vals, 1):
                c = ws.cell(row=r, column=j, value=v)
                c.font = NORMAL
                c.border = Border(top=MID if first else THIN, bottom=THIN)
                c.alignment = LEFT if j == 1 else CENTER
            ws.cell(row=r, column=1).font = BOLD if first else GREY
            ws.cell(row=r, column=8).font = BOLD
            ws.row_dimensions[r].height = 18
            first = False
    r += 1
    for j in range(1, 9):
        c = ws.cell(row=r, column=j)
        c.border = Border(top=DARK, bottom=DARK)
        c.fill = FIXED_FILL
        if j >= 3:
            L = c.column_letter
            c.value = '=SUM(%s%d:%s%d)' % (L, r0 + 1, L, r - 1)
            c.font, c.alignment = BOLD, CENTER
    ws.cell(row=r, column=1, value='TOTAL').font = BOLD
    ws.cell(row=r, column=1).alignment = LEFT
    ws.row_dimensions[r].height = 20
    ws.cell(row=r + 2, column=1, value='Error = test not to be used (e.g. wrong strain rate). '
            'To test = specimens not tested yet.').font = MUTED
    ws.freeze_panes = 'A%d' % (r0 + 1)
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def legend_sheet(wb):
    ws = wb.create_sheet('Legend')
    ws.column_dimensions['A'].width = 26
    ws.column_dimensions['B'].width = 90
    ws.sheet_view.showGridLines = False
    ws['A1'] = 'HOW TO FILL IN THE SHEET SPECIMENS'
    ws['A1'].font = TITLE
    lines = [
        ('Columns A–F, M', 'Filled automatically (grey cells, dark header). Do not edit.'),
        ('Index', 'Index of the specimen: 1–3 slow, 4–6 medium, 7–9 high (shear: 1–2, 4–5, 7–8). '
                  'Repeat = 1st, 2nd, 3rd specimen of the same type, angle, rate.'),
        ('Columns G–L, N', 'To fill in (white cells, mid-grey header). Use the drop-down lists.'),
        ('Tested', 'Yes / No (default No).'),
        ('Test date', 'Date of the test, yyyy-mm-dd.'),
        ('Test reference (lab PC)', 'Name of the test folder or file on the lab computer.'),
        ('Result', 'Valid: good test, to be used.  Failed: the test went wrong (e.g. fracture outside the gauge, '
                   'slip).  Error - do not use: the test is not what was planned (e.g. wrong strain rate, wrong '
                   'specimen): ignore it.'),
        ('Problem', 'Reason, if Result is Failed or Error. Details in Comments.'),
        ('Measured rate (1/s)', 'Optional: strain rate actually reached.'),
        ('Use in analysis', 'Automatic: Yes only if Tested = Yes and Result = Valid.'),
    ]
    for i, (k, v) in enumerate(lines, 3):
        ws.cell(row=i, column=1, value=k.upper()).font = SECTION
        c = ws.cell(row=i, column=2, value=v)
        c.font, c.alignment = NORMAL, Alignment(wrap_text=True, vertical='top')
        ws.cell(row=i, column=1).alignment = Alignment(vertical='top')
    r = len(lines) + 4
    ws.cell(row=r, column=1, value='EXAMPLE ROW').font = SECTION
    ex = ['UT40', 0, 1, 'slow', 1, 'Yes', '2026-12-04', '20261204_UT40_01', 'Error - do not use',
          'Wrong strain rate', 450, 'No', 'Launched at medium speed by mistake.']
    heads = ['Type', 'Angle (°)', 'Index', 'Strain rate', 'Repeat', 'Tested', 'Test date',
             'Test reference (lab PC)', 'Result', 'Problem', 'Measured rate (1/s)', 'Use in analysis', 'Comments']
    for i, (h, v) in enumerate(zip(heads, ex)):
        ws.cell(row=r + 1 + i, column=1, value=h).font = MUTED
        ws.cell(row=r + 1 + i, column=2, value=v).font = MUTED
        ws.cell(row=r + 1 + i, column=2).alignment = Alignment(horizontal='left')


def main():
    if os.path.exists(OUT) and '--force' not in sys.argv:
        sys.exit('%s exists: not overwritten (use --force to start again from an empty log).' % OUT)
    rows = load()
    wb = Workbook()
    last = specimens_sheet(wb, rows)
    summary_sheet(wb, last, rows)
    legend_sheet(wb)
    wb.active = 0
    wb.save(OUT)
    print('wrote %s (%d specimens)' % (OUT, len(rows)))


if __name__ == '__main__':
    main()
