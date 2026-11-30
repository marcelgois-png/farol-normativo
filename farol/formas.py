"""Formas dos nós por situação (Teia e página Sobre): a situação não depende só da cor,
para quem não distingue cores. A Teia usa a mesma regra em JavaScript (_teia_body.html)."""
from __future__ import annotations

import math

FORMA_SITUACAO = {
    "vigente": "circulo", "alterada": "losango", "revogada": "quadrado", "nao_localizada": "circulo",
    "tramitacao": "triangulo", "conflito": "estrela", "verificar": "hexagono", "desconhecida": "circulo",
}
NOME_FORMA = {"circulo": "círculo", "losango": "losango", "quadrado": "quadrado", "triangulo": "triângulo",
              "estrela": "estrela", "hexagono": "hexágono"}


def _f(x: float) -> str:
    return f"{x:.2f}".rstrip("0").rstrip(".")


def caminho(forma: str, r: float, cx: float = 0, cy: float = 0) -> str:
    """Caminho SVG da forma com "raio" r, centrado em (cx, cy)."""
    def pts(lista):
        return "M" + "L".join(f"{_f(cx + x)},{_f(cy + y)}" for x, y in lista) + "Z"
    if forma == "losango":
        s = r * 1.18
        return pts([(0, -s), (s, 0), (0, s), (-s, 0)])
    if forma == "quadrado":
        s = r * 0.9
        return pts([(-s, -s), (s, -s), (s, s), (-s, s)])
    if forma == "triangulo":
        s = r * 1.3
        return pts([(0, -s), (s * .866, s * .5), (-s * .866, s * .5)])
    if forma == "estrela":
        return pts([((r * 1.4 if i % 2 == 0 else r * .62) * math.sin(i * math.pi / 5),
                     -(r * 1.4 if i % 2 == 0 else r * .62) * math.cos(i * math.pi / 5)) for i in range(10)])
    if forma == "hexagono":
        s = r * 1.12
        return pts([(s * math.cos(i * math.pi / 3), s * math.sin(i * math.pi / 3)) for i in range(6)])
    return f"M{_f(cx + r)},{_f(cy)}A{_f(r)},{_f(r)} 0 1,1 {_f(cx - r)},{_f(cy)}A{_f(r)},{_f(r)} 0 1,1 {_f(cx + r)},{_f(cy)}Z"
