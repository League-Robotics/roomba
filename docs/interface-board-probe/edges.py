import csv, sys
r = list(csv.reader(open(sys.argv[1])))[1:]
ev = {i: [] for i in range(8)}; prev = None
for row in r:
    t = float(row[0]); v = [int(x) for x in row[1:]]
    if prev:
        for i in range(8):
            if v[i] != prev[i]: ev[i].append(t)
    prev = v
for i in range(8):
    e = ev[i]; bursts = []
    for t in e:
        if bursts and t - bursts[-1][1] < 0.2: bursts[-1][1] = t; bursts[-1][2] += 1
        else: bursts.append([t, t, 1])
    print(f"ch{i} pin{i+1}: {len(e)} edges, final {prev[i]}, bursts (start s, pulses):", [(round(b[0], 2), b[2] / 2) for b in bursts][:12])
