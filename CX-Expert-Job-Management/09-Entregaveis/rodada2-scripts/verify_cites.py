import re, subprocess, sys
from pathlib import Path

doc = Path(sys.argv[1]).read_text(encoding="utf-8")
repo = sys.argv[2]
OLD, NEW = sys.argv[3], sys.argv[4]


def git(*args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, encoding="utf-8")


def show(commit, path):
    out = git("show", f"{commit}:{path}")
    return None if out.returncode else out.stdout.splitlines()


files = git("ls-tree", "-r", "--name-only", OLD).stdout.splitlines()
BASE = {}
for f in files:
    if f.startswith(("app/", "k8s/prd/", "migrations/")) or f == "Dockerfile" or f == ".gitlab-ci.yml":
        BASE.setdefault(f.rsplit("/", 1)[-1], f)
FULL = set(files)

pat = re.compile(r"((?:[\w.\-]+/)*[\w.\-]+\.(?:py|yaml|yml|md)|Dockerfile)`?:(\d+)(?:-(\d+))?")
cache, seen, rows = {}, set(), []
for m in pat.finditer(doc):
    p, a, b = m.group(1), int(m.group(2)), int(m.group(3) or m.group(2))
    if p not in FULL:
        p = BASE.get(p.rsplit("/", 1)[-1])
        if p is None:
            continue
    if (p, a, b) in seen:
        continue
    seen.add((p, a, b))
    for c in (OLD, NEW):
        cache.setdefault((c, p), show(c, p))
    old, new = cache[(OLD, p)], cache[(NEW, p)]
    if old is None:
        rows.append(("MISSING", p, a, b, "", ""))
        continue
    seg_old = old[a - 1:b]
    seg_new = new[a - 1:b] if new else None
    state = "OK" if seg_old == seg_new else "SHIFT"
    if b > len(old):
        state += " OUT-OF-RANGE"
    rows.append((state, p, a, b, seg_old[0].strip()[:90] if seg_old else "", seg_old[-1].strip()[:70] if len(seg_old) > 1 else ""))
print(len(rows), "citacoes unicas")
for r in sorted(rows, key=lambda r: (r[1], r[2])):
    print(" | ".join(str(x) for x in r))
