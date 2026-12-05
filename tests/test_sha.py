"""The sha256 printed in README.md must equal the real sha256 of cm.py."""
import hashlib, os, re, sys
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
real = hashlib.sha256(open(os.path.join(root, 'cm.py'), 'rb').read()).hexdigest()
m = re.search(r'Current `cm\.py` sha256: `([0-9a-f]{64})`', open(os.path.join(root, 'README.md'), encoding='utf-8').read())
ok = bool(m) and m.group(1) == real
print(('PASS' if ok else 'FAIL') + ' README sha matches cm.py (' + real[:16] + ')')
sys.exit(0 if ok else 1)
