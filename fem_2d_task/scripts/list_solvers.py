import ObjectsFem
funcs = [n for n in dir(ObjectsFem) if 'Solver' in n or 'Calculix' in n or 'Ccx' in n]
for f in funcs:
    print(f)
