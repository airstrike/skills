"""Check that every page's title and rule sit at the same place. Render first: pdftoppm -r 100 -png deck.pdf p
    uv run --with pillow --with numpy python -I check_alignment.py <dir with p-*.png>
Prints, per page, the first ink row (the title's top), its first column and the rule row; they should match."""
import sys, glob, re
import numpy as np
from PIL import Image
files = sorted(glob.glob(f"{sys.argv[1]}/p-*.png"), key=lambda s: int(re.findall(r"(\d+)\.png$", s)[0]))
for f in files:
    a = np.asarray(Image.open(f).convert("L")) < 128
    rows = np.where(a.any(1))[0]; cols = np.where(a[:200].any(0))[0]
    rule = [r for r in range(a.shape[0]) if a[r].sum() > a.shape[1] * 0.7][:1]
    print(f.rsplit("/", 1)[-1], "title top", rows[0], "left", cols[0], "rule", rule)
