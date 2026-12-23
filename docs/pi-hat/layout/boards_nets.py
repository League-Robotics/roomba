"""ref.pad -> net, from the schematic's hand-written table."""
import schematic as S
NET = {}
for net, pins in S.EXPECT.items():
    for p in pins.split():
        ref, num = p.split('.', 1); num = num.split('_')[0]; a, _, b = num.partition('-')
        for n in (range(int(a), int(b) + 1) if b else [num]): NET[f'{ref}.{n}'] = net
