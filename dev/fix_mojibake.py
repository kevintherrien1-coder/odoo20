"""Repair UTF-8 text that was decoded as cp1252 (e.g. 'PrÃ©voyante' -> 'Prévoyante').

Scans every text, varchar and jsonb column of a database and fixes only the garbled
sequences, so a value mixing good and bad accents comes out right. Dry run by default:

    C:/Dev/Odoo20/.venv/Scripts/python.exe dev/fix_mojibake.py odoo            # list
    C:/Dev/Odoo20/.venv/Scripts/python.exe dev/fix_mojibake.py odoo --apply    # fix

Stored PDFs (ir.attachment) are not touched: render them again after the fix.
"""
import configparser, re, sys, psycopg2
CONT = ''.join(bytes([b]).decode('cp1252') for b in range(0x80, 0xc0) if b not in (0x81, 0x8d, 0x8f, 0x90, 0x9d))
C = '[' + re.escape(CONT) + ']'
def lead(lo, hi): return '[' + re.escape(bytes(range(lo, hi + 1)).decode('cp1252')) + ']'
MOJI = re.compile(f'{lead(0xc2,0xdf)}{C}|{lead(0xe0,0xef)}{C}{{2}}|{lead(0xf0,0xf4)}{C}{{3}}')
def fix_seq(m):
    s = m.group(0)
    try: return s.encode('cp1252').decode('utf-8')
    except UnicodeError: return s
def fix(text):
    prev = None
    while prev != text:  # double-encoded text needs two passes
        prev, text = text, MOJI.sub(fix_seq, text)
    return text
if __name__ == '__main__':
    apply = '--apply' in sys.argv
    db = [a for a in sys.argv[1:] if not a.startswith('--')][0]
    c = configparser.ConfigParser(); c.read(r'C:\Dev\Odoo20\odoo.conf'); o = c['options']
    cn = psycopg2.connect(host=o['db_host'], port=o['db_port'], user=o['db_user'], password=o.get('db_password'), dbname=db)
    cr = cn.cursor()
    cr.execute("""select c.table_name, c.column_name, c.data_type from information_schema.columns c
      join information_schema.tables t using(table_schema, table_name)
      join information_schema.columns i on i.table_schema=c.table_schema and i.table_name=c.table_name and i.column_name='id'
      where c.table_schema='public' and t.table_type='BASE TABLE' and c.data_type in ('character varying','text','jsonb')""")
    total = 0
    for t, col, dt in cr.fetchall():
        expr = f'"{col}"::text' if dt == 'jsonb' else f'"{col}"'
        cr.execute(f'select id, {expr} from "{t}" where {expr} ~ %s', ('[ÂÃâ]',))
        for rid, val in cr.fetchall():
            new = fix(val)
            if new != val:
                total += 1
                print(t, col, rid, ascii(val[:70]), '->', ascii(new[:70]))
                if apply:
                    cast = '::jsonb' if dt == 'jsonb' else ''
                    cr.execute(f'update "{t}" set "{col}" = %s{cast} where id = %s', (new, rid))
    print('rows fixed' if apply else 'rows to fix', total)
    if apply: cn.commit()
