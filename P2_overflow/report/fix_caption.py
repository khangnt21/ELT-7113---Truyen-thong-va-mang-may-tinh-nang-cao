"""Chen lai dau '}' bi mat o cac \\caption (do script chay truoc cat ngoac).
Cach: quet \\caption{ ... ; neu khong co '}' doi ung truoc \label,
chen '}' ngay truoc \\label."""
import re
import glob

total = 0
for f in sorted(glob.glob('part*.tex')):
    s = open(f, encoding='utf-8').read()
    out = []
    pos = 0
    fixed = 0
    for m in re.finditer(r'\\caption\{', s):
        i = m.end()
        d = 1
        j = i
        while j < len(s) and d > 0:
            if s[j] == '{':
                d += 1
            elif s[j] == '}':
                d -= 1
            j += 1
        if d == 0:
            continue  # balanced
        # unbalanced: find \label between m.start() and j
        lm = re.compile(r'\\label\{').search(s, m.start(), j)
        if not lm:
            continue
        out.append(s[pos:lm.start()])
        out.append('}\n')
        pos = lm.start()
        fixed += 1
    out.append(s[pos:])
    if fixed:
        open(f, 'w', encoding='utf-8').write(''.join(out))
        print(f, 'fixed', fixed)
    total += fixed
print('total', total)
