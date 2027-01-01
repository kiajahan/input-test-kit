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

if __name__ == '__main__':
    target = pathlib.Path(__file__).resolve().parent / 'cases.json'
    target.write_text(json.dumps(cases, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
    print(len(cases), 'cases')
