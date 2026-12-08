"""Generador de códigos QR sin dependencias (modo byte, corrección M, versiones 1-6).
Uso: svg(texto) -> cadena SVG."""

_EC = {1: (10, [(1, 16)]), 2: (16, [(1, 28)]), 3: (26, [(1, 44)]),
       4: (18, [(2, 32)]), 5: (24, [(2, 43)]), 6: (16, [(4, 27)])}   # nivel M: (ec por bloque, [(bloques, datos)])
_CAP = {v: sum(n * d for n, d in b) for v, (_, b) in _EC.items()}

_EXP, _LOG = [0] * 512, [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i], _LOG[_x] = _x, _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _mul(a, b):
    return 0 if a == 0 or b == 0 else _EXP[_LOG[a] + _LOG[b]]


def _rs(data, n):
    gen = [1]
    for i in range(n):
        nxt = [0] * (len(gen) + 1)
        for j, g in enumerate(gen):
            nxt[j] ^= g
            nxt[j + 1] ^= _mul(g, _EXP[i])
        gen = nxt
    rem = [0] * n
    for b in data:
        f = b ^ rem[0]
        rem = rem[1:] + [0]
        for i in range(n):
            rem[i] ^= _mul(gen[i + 1], f)
    return rem


def _codewords(data, ver):
    ec, blocks = _EC[ver]
    total = _CAP[ver]
    bits = "0100" + format(len(data), "08b") + "".join(format(b, "08b") for b in data)
    bits += "0" * min(4, total * 8 - len(bits))
    bits += "0" * (-len(bits) % 8)
    cw = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    pad = [0xEC, 0x11]
    while len(cw) < total:
        cw.append(pad[(len(cw) - len(bits) // 8) % 2])
    chunks, pos = [], 0
    for n, d in blocks:
        for _ in range(n):
            chunks.append(cw[pos:pos + d]); pos += d
    ecs = [_rs(c, ec) for c in chunks]
    out = []
    for i in range(max(len(c) for c in chunks)):
        out += [c[i] for c in chunks if i < len(c)]
    for i in range(ec):
        out += [e[i] for e in ecs]
    return out


def _matrix(data, ver):
    size = 17 + 4 * ver
    mod = [[False] * size for _ in range(size)]
    fn = [[False] * size for _ in range(size)]

    def put(x, y, v):
        mod[y][x] = v; fn[y][x] = True

    for i in range(size):                                   # temporización
        put(6, i, i % 2 == 0); put(i, 6, i % 2 == 0)
    for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):   # buscadores
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                x, y = cx + dx, cy + dy
                if 0 <= x < size and 0 <= y < size:
                    d = max(abs(dx), abs(dy))
                    put(x, y, d not in (2, 4))
    if ver >= 2:                                            # alineación
        c = size - 7
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                put(c + dx, c + dy, max(abs(dx), abs(dy)) != 1)
    for i in range(9):                                      # reservar formato
        fn[8][i] = fn[i][8] = True
    for i in range(8):
        fn[8][size - 1 - i] = fn[size - 1 - i][8] = True
    put(8, size - 8, True)
    cw = _codewords(data, ver)
    bits = [(b >> (7 - k)) & 1 for b in cw for k in range(8)]
    i = 0
    for right in range(size - 1, 0, -2):
        if right <= 6:
            right -= 1
        for vert in range(size):
            for j in range(2):
                x = right - j
                y = size - 1 - vert if ((right + 1) & 2) == 0 else vert
                if not fn[y][x] and i < len(bits):
                    mod[y][x] = bool(bits[i]); i += 1
    return mod, fn, size


_MASKS = [lambda x, y: (x + y) % 2 == 0, lambda x, y: y % 2 == 0, lambda x, y: x % 3 == 0,
          lambda x, y: (x + y) % 3 == 0, lambda x, y: (x // 3 + y // 2) % 2 == 0,
          lambda x, y: x * y % 2 + x * y % 3 == 0, lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
          lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0]


def _format(mask):
    data = mask                                              # nivel M = 00
    rem = data
    for _ in range(10):
        rem = (rem << 1) ^ ((rem >> 9) * 0x537)
    return ((data << 10) | rem) ^ 0x5412


def _apply(mod, fn, size, mask):
    m = [row[:] for row in mod]
    for y in range(size):
        for x in range(size):
            if not fn[y][x] and _MASKS[mask](x, y):
                m[y][x] = not m[y][x]
    f = _format(mask)
    bit = lambda i: bool((f >> i) & 1)
    for i in range(6):
        m[i][8] = bit(i)
    m[7][8], m[8][8], m[8][7] = bit(6), bit(7), bit(8)
    for i in range(9, 15):
        m[8][14 - i] = bit(i)
    for i in range(8):
        m[8][size - 1 - i] = bit(i)
    for i in range(8, 15):
        m[size - 15 + i][8] = bit(i)
    m[size - 8][8] = True
    return m


def _penalty(m, size):
    p = 0
    for rows in (m, [list(c) for c in zip(*m)]):
        for row in rows:
            run = 1
            for i in range(1, size):
                if row[i] == row[i - 1]:
                    run += 1
                else:
                    p += run - 2 if run >= 5 else 0; run = 1
            p += run - 2 if run >= 5 else 0
            s = "".join("1" if v else "0" for v in row)
            for pat in ("00001011101", "10111010000"):
                p += 40 * sum(1 for i in range(size - 10) if s[i:i + 11] == pat)
    for y in range(size - 1):
        for x in range(size - 1):
            if m[y][x] == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1]:
                p += 3
    dark = sum(v for r in m for v in r)
    p += 10 * (abs(dark * 20 - size * size * 10) // (size * size))
    return p


def matriz(texto):
    data = texto.encode("utf-8")
    ver = next((v for v in range(1, 7) if len(data) <= _CAP[v] - 2), None)
    if ver is None:
        raise ValueError("Texto demasiado largo para el QR")
    mod, fn, size = _matrix(data, ver)
    return min((_apply(mod, fn, size, k) for k in range(8)), key=lambda m: _penalty(m, size))


def svg(texto, color="#111111", borde=4):
    m = matriz(texto)
    n = len(m) + 2 * borde
    path = []
    for y, row in enumerate(m):
        x = 0
        while x < len(row):
            if row[x]:
                x0 = x
                while x < len(row) and row[x]:
                    x += 1
                path.append(f"M{x0 + borde} {y + borde}h{x - x0}v1h-{x - x0}z")
            else:
                x += 1
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" shape-rendering="crispEdges">'
            f'<rect width="{n}" height="{n}" fill="#fff"/><path d="{"".join(path)}" fill="{color}"/></svg>')
