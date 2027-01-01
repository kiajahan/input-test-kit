"""Writes cases.json. Every expected value is set by hand; only the digits are swapped by code."""
import json
import pathlib

SCRIPTS = {'persian':'۰۱۲۳۴۵۶۷۸۹','arabic':'٠١٢٣٤٥٦٧٨٩','devanagari':'०१२३४५६७८९','bengali':'০১২৩৪৫৬৭৮৯',
           'thai':'๐๑๒๓๔๕๖๗๘๙','khmer':'០១២៣៤៥៦៧៨៩','myanmar':'၀၁၂၃၄၅၆၇၈၉','fullwidth':'０１２３４５６７８９'}
cases = []


def to(text, script):
    return text.translate({ord(str(i)): digit for i, digit in enumerate(SCRIPTS[script])})


def add(id, type, input, control, expected, why, **kw):
    cases.append(dict(id=id, type=type, input=input, control=control, expected=expected, why=why, **kw))


for s in SCRIPTS:
    add(f'int-{s}', 'integer', to('1234', s), '1234', '1234', 'whole number')
    add(f'dec-{s}', 'decimal', to('12.5', s), '12.5', '12.5', 'decimal with a dot')
    add(f'date-{s}', 'date', to('2026-12-29', s), '2026-12-29', '2026-12-29', 'ISO date')
for s in ('persian', 'arabic', 'devanagari', 'bengali', 'fullwidth'):
    add(f'group-{s}', 'decimal', to('125,000', s), '125,000', '125000', 'thousands comma')
    add(f'neg-{s}', 'integer', to('-15', s), '-15', '-15', 'negative number')
    add(f'mixed-{s}', 'decimal', to('12', s) + '.5', '12.5', '12.5', 'local digits, then a normal .5')
    add(f'date-text-{s}', 'date', to('29', s) + ' December ' + to('2026', s), '29 December 2026', '2026-12-29', 'date with a month name')

# separators used in real writing
add('sep-arabic-decimal-fa', 'decimal', '۱۲٫۵', '12.5', '12.5', 'Arabic decimal separator U+066B')
add('sep-arabic-decimal-ar', 'decimal', '١٢٥٫٥٠', '125.50', '125.50', 'Arabic decimal separator U+066B')
add('sep-arabic-decimal-ascii', 'decimal', '12٫5', '12.5', '12.5', 'normal digits, Arabic decimal separator')
add('sep-arabic-group-fa', 'decimal', '۱۲۵٬۰۰۰', '125,000', '125000', 'Arabic thousands separator U+066C')
add('sep-arabic-group-ascii', 'decimal', '125٬000', '125,000', '125000', 'normal digits, Arabic thousands separator')
add('sep-arabic-both', 'decimal', '١٬٢٥٠٫٧٥', '1,250.75', '1250.75', 'both Arabic separators')
add('sep-indian', 'decimal', '1,25,000', '125,000', '125000', 'Indian grouping')
add('sep-indian-hi', 'decimal', '१,२५,०००', '125,000', '125000', 'Indian grouping, Hindi digits')
add('sep-swiss', 'decimal', '1’250.50', '1,250.50', '1250.50', 'Swiss apostrophe')
add('sep-thin-space', 'decimal', '1\u202f250', '1,250', '1250', 'narrow no-break space, French and SI style')
add('sep-nbsp', 'decimal', '1\u00a0250', '1,250', '1250', 'no-break space')
add('sep-fullwidth-dot', 'decimal', '１２．５', '12.5', '12.5', 'full-width dot from Japanese keyboards')
add('sep-fullwidth-comma', 'decimal', '１２５，０００', '125,000', '125000', 'full-width comma')
add('minus-real', 'integer', '\u221215', '-15', '-15', 'real minus sign U+2212')
add('minus-fullwidth', 'integer', '－１５', '-15', '-15', 'full-width minus')
# a comma as the decimal sign, as in much of Europe; a thousands comma would have three digits after it
add('comma-decimal', 'decimal', '12,5', '12.5', '12.5', 'decimal comma')
add('comma-decimal-dot-group', 'decimal', '1.250,50', '1,250.50', '1250.50', 'dot for thousands, decimal comma')
add('comma-decimal-space-group', 'decimal', '1 250,50', '1,250.50', '1250.50', 'space for thousands, decimal comma')

# invisible characters that come along with copy and paste
for name, a, b in [('rlm-start', '\u200f', ''), ('lrm-end', '', '\u200e'), ('bom', '\ufeff', ''), ('nbsp-end', '', '\u00a0'), ('zwsp-end', '', '\u200b'), ('alm-start', '\u061c', ''), ('pop-end', '', '\u202c')]:
    add('hidden-' + name, 'integer', a + '1234' + b, '1234', '1234', 'invisible character around normal digits')

# phones and postcodes; numbers are format examples
for s, c, p, z in [('arabic','EG','01001234567','11511'), ('persian','IR','09121234567','1234567890'), ('devanagari','IN','9812345678','110001'), ('bengali','BD','01712345678','1205'), ('fullwidth','JP','03-1234-5678','100-0001')]:
    add(f'phone-{s}', 'phone', to(p, s), p, p.replace('-', ''), 'phone number', country=c)
    add(f'postcode-{s}', 'postcode', to(z, s), z, z.replace('-', ''), 'postcode', country=c)

# text that must come back unchanged
for id, t in [('fa-half-space','علی‌رضا'), ('vi','Nguyễn Thị Hạnh'), ('ja','山田 太郎'), ('hi-joiner','क्‍ष'), ('irish','Seán O’Brien'), ('tr','İpek Işık'), ('emoji-family','👩‍👩‍👧'), ('nfd','Zoe\u0308'), ('rare-kanji','𠮷野家'), ('ar-marks','مُحَمَّد')]:
    add('text-' + id, 'text', t, 'Sara Smith', t, 'name or text must not change')

# normal digits only. control_value is the right answer for control, where it is not the same as expected
add('plain-minus', 'integer', '-15', '1234', '-15', 'negative number', control_value='1234')
add('plain-decimal', 'decimal', '12.5', '1234', '12.5', 'decimal with a dot', control_value='1234')
add('plain-over-32-bit', 'integer', '3000000000', '1234', '3000000000', 'too big for a 32-bit integer', control_value='1234')
add('plain-group', 'decimal', '1,250.50', '1250.50', '1250.50', 'comma for thousands, decimal dot')

# not a number or date: the only right answer is to refuse it, so expected is None
for id, type, input, control, why in [
    ('letter-o', 'integer', '1O0', '100', 'the letter O instead of a zero'),
    ('two-numbers', 'integer', '12-15', '1215', 'two numbers'),
    ('two-dots', 'decimal', '12.5.3', '12.5', 'two decimal dots'),
    ('feb-30', 'date', '2026-02-30', '2026-02-28', 'a day that does not exist'),
    ('nov-31', 'date', '31 November 2026', '30 November 2026', 'a day that does not exist'),
    ('month-13', 'date', '2026-13-01', '2026-12-01', 'a month that does not exist'),
]:
    value = '2026-11-30' if id == 'nov-31' else control
    add('refuse-' + id, type, input, control, None, why, control_value=value)

# numbers that a normal decimal type cannot hold. They have their own kind: a price function may round them, an order number may not change
for id, input, control, why in [
    ('over-2-53', '9007199254740993', '1234', 'first whole number that a 64-bit float cannot hold'),
    ('over-2-53-minus', '-9007199254740993', '-15', 'the same, negative'),
    ('over-2-53-persian', to('9007199254740993', 'persian'), '1234', 'the same, Persian digits'),
    ('over-64-bit', '9223372036854775808', '1234', 'one more than the biggest signed 64-bit integer'),
    ('over-64-bit-unsigned', '18446744073709551617', '1234', 'becomes 1 when only 64 bits are kept'),
    ('big-decimal', '12345678901234567.89', '12.5', 'big amount with two decimals'),
    ('many-decimals', '0.1234567890123456789', '12.5', '19 decimals'),
]:
    add('exact-' + id, 'exact', input, control, '9007199254740993' if id.endswith('persian') else input, why, control_value=control)

if __name__ == '__main__':
    target = pathlib.Path(__file__).resolve().parent / 'cases.json'
    target.write_text(json.dumps(cases, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
    print(len(cases), 'cases')
