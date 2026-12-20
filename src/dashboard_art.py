"""Original ASCII signal artwork for the Streamlit masthead."""
from base64 import b64encode
from functools import lru_cache
from math import cos, floor, pi, sin


@lru_cache(maxsize=1)
def signal_art():
    width, height, dx, dy = 560, 210, 7, 10
    cells = {}

    def project(u, v):
        x = (1.25 + .42 * cos(v)) * cos(u)
        y = (1.25 + .42 * cos(v)) * sin(u)
        z = .42 * sin(v)
        y1 = y * cos(.92) - z * sin(.92)
        z1 = y * sin(.92) + z * cos(.92)
        x2 = x * cos(-.27) - y1 * sin(-.27)
        y2 = x * sin(-.27) + y1 * cos(-.27)
        perspective = 4 / (4 - z1)
        return width / 2 + x2 * 78 * perspective, height / 2 + y2 * 78 * perspective, z1

    def dot(u, v):
        x, y, z = project(u, v)
        col, row = floor(x / dx), floor(y / dy)
        if 0 <= x < width and 0 <= y < height:
            cells[row, col] = max(z, cells.get((row, col), -10))

    for i in range(48):
        for j in range(350):
            dot(i * 2 * pi / 48, j * 2 * pi / 350)
    for i in range(18):
        for j in range(350):
            dot(j * 2 * pi / 350, i * 2 * pi / 18)
    colors = ("#526e44", "#708c53", "#96bd67", "#b8e780", "#d3f79b")
    glyphs = (".", ":", "+", "*", "#")
    text = []
    for (row, col), z in sorted(cells.items()):
        index = max(0, min(4, int((z + 1.5) * 1.6)))
        text.append(f'<text x="{col * dx}" y="{row * dy + 9}" fill="{colors[index]}">{glyphs[index]}</text>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">'
           '<g font-family="Consolas,monospace" font-size="10" font-weight="bold">'
           + "".join(text) + '</g></svg>')
    return b64encode(svg.encode()).decode("ascii")
