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
MUTED = Font(name=F, size=9, color='595959')
TITLE = Font(name=F, bold=True, size=14)
THIN = Side(style='thin', color='A6A6A6')
GRID = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
HEAD_FILL = PatternFill('solid', fgColor='D9D9D9')     # columns filled automatically
INPUT_FILL = PatternFill('solid', fgColor='F2F2F2')    # header of the columns to fill in
CENTER = Alignment(horizontal='center', vertical='center', wrap_text=True)
LEFT = Alignment(horizontal='left', vertical='center', wrap_text=True)


def rate_of(index):
    return RATES[(index - 1) // 3]


def load():
    rows = []
    for r in csv.DictReader(open(REGISTRY)):
        if r['alias'] == 'LASER':
            continue
        i = int(r['index'])
        rows.append(dict(type=r['alias'], angle=int(r['angle_deg']), code=r['notch_code'].zfill(2),
                         rate=rate_of(i), repeat=(i - 1) % 3 + 1, index=i))
    rows.sort(key=lambda d: (RATES.index(d['rate']), TYPE_ORDER.index(d['type']), d['angle'], d['repeat']))
    return rows


def header(ws, row, cols, fills):
    for j, (name, width) in enumerate(cols, 1):
        c = ws.cell(row=row, column=j, value=name)
        c.font, c.alignment, c.border, c.fill = BOLD, CENTER, GRID, fills[j - 1]
        ws.column_dimensions[c.column_letter].width = width


def specimens_sheet(wb, rows):
    ws = wb.active
    ws.title = 'Specimens'
    cols = [('No.', 6), ('Type', 17), ('Angle (°)', 9), ('Notch code', 9), ('Strain rate', 11), ('Repeat', 8),
            ('Tested', 9), ('Test date', 12), ('Test reference (lab PC)', 26), ('Result', 18),
            ('Problem', 26), ('Measured rate (1/s)', 12), ('Use in analysis', 11), ('Comments', 45)]
    fills = [HEAD_FILL] * 6 + [INPUT_FILL] * 6 + [HEAD_FILL, INPUT_FILL]
    header(ws, 1, cols, fills)
    ws.row_dimensions[1].height = 32
    n = len(rows)
    for k, d in enumerate(rows, 2):
        vals = [k - 1, d['type'], d['angle'], d['code'], d['rate'], d['repeat'], 'No', None, None, None, None,
                None, '=IF(AND(G%d="Yes",J%d="Valid"),"Yes","No")' % (k, k), None]
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=k, column=j, value=v)
            c.font, c.border = NORMAL, GRID
            c.alignment = LEFT if j in (2, 9, 11, 14) else CENTER
        ws.cell(row=k, column=8).number_format = 'yyyy-mm-dd'
        ws.cell(row=k, column=4).number_format = '@'
        ws.cell(row=k, column=12).number_format = '0'
    last = n + 1
    for col, items in (('G', TESTED), ('J', RESULTS), ('K', PROBLEMS)):
        dv = DataValidation(type='list', formula1='"%s"' % ','.join(items), allow_blank=True)
        dv.error, dv.errorTitle = 'Choose a value from the list (see sheet Legend).', 'Invalid entry'
        ws.add_data_validation(dv)
        dv.add('%s2:%s%d' % (col, col, last))
    dv = DataValidation(type='date', operator='greaterThan', formula1='DATE(2020,1,1)', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add('H2:H%d' % last)
    ws.freeze_panes = 'B2'
    ws.auto_filter.ref = 'A1:N%d' % last
    ws.page_setup.orientation = 'landscape'
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = '1:1'
    return last


def summary_sheet(wb, last, rows):
    ws = wb.create_sheet('Summary', 0)
    ws['A1'] = 'Test log – material %s' % MATERIAL
    ws['A1'].font = TITLE
    info = [('Grade', GRADE), ('Thickness', THICK), ('Cutting template', 'SLOWINTFAST_210 (900 × 1140 mm)'),
            ('Specimens', '=COUNTA(Specimens!A2:A%d)' % last)]
    for i, (k, v) in enumerate(info, 3):
        ws.cell(row=i, column=1, value=k).font = BOLD
        ws.cell(row=i, column=2, value=v).font = NORMAL
        ws.cell(row=i, column=2).alignment = Alignment(horizontal='left')
    r0 = 9
    cols = [('Type', 18), ('Strain rate', 12), ('Specimens', 11), ('Tested', 10), ('Valid', 10),
            ('Failed', 10), ('Error', 10), ('To test', 10)]
    header(ws, r0, cols, [HEAD_FILL] * len(cols))
    ws.row_dimensions[r0].height = 22
    S = "Specimens!$%s$2:$%s$" + str(last)
    rng = {k: S % (k, k) for k in 'BEGJ'}
    r = r0
    present = set((d['type'], d['rate']) for d in rows)
    for t in TYPE_ORDER:
        for rate in RATES:
            if (t, rate) not in present:
                continue
            r += 1
            base = '%s,$A%d,%s,$B%d' % (rng['B'], r, rng['E'], r)
            vals = [t, rate, '=COUNTIFS(%s)' % base, '=COUNTIFS(%s,%s,"Yes")' % (base, rng['G']),
                    '=COUNTIFS(%s,%s,"Valid")' % (base, rng['J']), '=COUNTIFS(%s,%s,"Failed")' % (base, rng['J']),
                    '=COUNTIFS(%s,%s,"Error - do not use")' % (base, rng['J']), '=C%d-D%d' % (r, r)]
            for j, v in enumerate(vals, 1):
                c = ws.cell(row=r, column=j, value=v)
                c.font, c.border = NORMAL, GRID
                c.alignment = LEFT if j == 1 else CENTER
    r += 1
    ws.cell(row=r, column=1, value='Total').font = BOLD
    for j in range(1, 9):
        c = ws.cell(row=r, column=j)
        c.border = Border(left=THIN, right=THIN, top=Side(style='medium'), bottom=THIN)
        if j >= 3:
            L = c.column_letter
            c.value = '=SUM(%s%d:%s%d)' % (L, r0 + 1, L, r - 1)
            c.font, c.alignment = BOLD, CENTER
    ws.cell(row=r + 2, column=1, value='Filled automatically from the sheet Specimens. Error = test not to be '
            'used (e.g. wrong strain rate).').font = MUTED
    ws.freeze_panes = 'A%d' % (r0 + 1)
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def legend_sheet(wb):
    ws = wb.create_sheet('Legend')
    ws.column_dimensions['A'].width = 26
    ws.column_dimensions['B'].width = 90
    ws['A1'] = 'How to fill in the sheet Specimens'
    ws['A1'].font = TITLE
    lines = [
        ('Columns A–F', 'Filled from the cutting registry: one row per specimen cut. Do not edit.'),
        ('Notch code', '2 digits: angle digit (angle / 15°) then index. Index 1–3 slow, 4–6 medium, 7–9 high '
                       '(shear: 1–2, 4–5, 7–8). Repeat = 1st, 2nd, 3rd specimen of the same type, angle, rate.'),
        ('Columns G–L, N', 'To fill in (light grey header). Use the drop-down lists.'),
        ('Tested', 'Yes / No (default No).'),
        ('Test date', 'Date of the test, yyyy-mm-dd.'),
        ('Test reference (lab PC)', 'Name of the test folder or file on the lab computer.'),
        ('Result', 'Valid: good test, to be used.  Failed: the test went wrong (e.g. fracture outside the gauge, '
                   'slip).  Error - do not use: the test is not what was planned (e.g. wrong strain rate, wrong '
                   'specimen): ignore it.'),
        ('Problem', 'Reason, if Result is Failed or Error. Details in Comments.'),
        ('Measured rate (1/s)', 'Optional: strain rate actually reached.'),
        ('Use in analysis', 'Automatic: Yes only if Tested = Yes and Result = Valid.'),
        ('Filter', 'Use the filter arrows of the header row to show e.g. only the specimens still to test.'),
    ]
    for i, (k, v) in enumerate(lines, 3):
        ws.cell(row=i, column=1, value=k).font = BOLD
        c = ws.cell(row=i, column=2, value=v)
        c.font, c.alignment = NORMAL, Alignment(wrap_text=True, vertical='top')
        ws.cell(row=i, column=1).alignment = Alignment(vertical='top')
    r = len(lines) + 4
    ws.cell(row=r, column=1, value='Example row').font = BOLD
    ex = ['UT40', 0, '01', 'slow', 1, 'Yes', '2026-12-04', '20261204_UT40_01', 'Error - do not use',
          'Wrong strain rate', 450, 'No', 'Launched at medium speed by mistake.']
    heads = ['Type', 'Angle (°)', 'Notch code', 'Strain rate', 'Repeat', 'Tested', 'Test date',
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
