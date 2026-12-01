"""Faixa ESTATICA para cobertura de F (nao e cobertura real; nada e executado).
Piso   = LOC das funcoes de nivel externo cujo nome aparece nos testes.
Teto   = piso + funcoes alcancaveis por chamadas (por nome) a partir delas, transitivamente.
Funcoes aninhadas contam dentro do pai (sem dupla contagem)."""
import ast, re, sys
from pathlib import Path

root = Path(sys.argv[1])
F = sys.argv[2:]
blob = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in (root / "tests").rglob("test_*.py"))

funcs = {}  # (file, qualname) -> (loc, called names)
by_name = {}
for rel in F:
    tree = ast.parse((root / rel).read_text(encoding="utf-8"))
    def visit(node, prefix, top):
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, ast.ClassDef):
                visit(ch, prefix + ch.name + ".", top)
            elif isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)):
                calls = set()
                for n in ast.walk(ch):
                    if isinstance(n, ast.Call):
                        f = n.func
                        calls.add(f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None)
                calls.discard(None)
                key = (rel, prefix + ch.name)
                funcs[key] = (ch.end_lineno - ch.lineno + 1, calls, ch.name)
                by_name.setdefault(ch.name, []).append(key)
    visit(tree, "", True)

direct = {k for k, (_, _, name) in funcs.items() if re.search(r"\b" + re.escape(name) + r"\b", blob)}
reach = set(direct)
stack = list(direct)
while stack:
    k = stack.pop()
    for c in funcs[k][1]:
        for k2 in by_name.get(c, []):
            if k2 not in reach:
                reach.add(k2); stack.append(k2)

def loc(s): return sum(funcs[k][0] for k in s)
for rel in F:
    keys = {k for k in funcs if k[0] == rel}
    t = loc(keys); d = loc(direct & keys); r = loc(reach & keys)
    print(f"{rel}: funcoes {len(keys)}, LOC {t}; piso {100*d/t:.0f}% | teto {100*r/t:.0f}%")
    print("   fora do teto:", ", ".join(f"{k[1]}({funcs[k][0]})" for k in sorted(keys - reach)) or "-")
T = loc(set(funcs)); print(f"TOTAL LOC {T}; piso {100*loc(direct)/T:.0f}% | teto {100*loc(reach)/T:.0f}%")
