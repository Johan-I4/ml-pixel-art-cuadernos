"""Comprueba que cada cuaderno se pueda resolver con las soluciones que él mismo trae.

Uso: python3 comprobar.py [cuaderno.ipynb ...]   (matplotlib se sustituye)

Necesita numpy y los paquetes que instale cada cuaderno: las líneas que empiezan
con % o ! se saltan.

Cada `nombre = ...` o `return ...` del cuaderno se cambia, en orden, por la línea
que empieza igual en sus «Solución explicada». Imprime el código final y su huella,
que es la que lleva `practica.yaml`.
"""

import contextlib
import hashlib
import io
import json
import re
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock

# Órdenes de Colab, como `%pip install` o `!nvidia-smi`: no son Python.
ORDEN = re.compile(r"^ *[%!].*$", re.M)
HUECO = re.compile(r"^( *)(\w+ = |return )\.\.\.$", re.M)


def resolver(cuaderno: Path) -> str:
    """Ejecuta el cuaderno con sus soluciones y devuelve el código que muestra."""
    celdas = json.loads(cuaderno.read_text())["cells"]
    textos = [("".join(c["source"]), c["cell_type"]) for c in celdas]
    soluciones = [
        linea
        for texto, tipo in textos
        if tipo == "markdown"
        for bloque in re.findall(r"```python\n(.*?)```", texto, re.S)
        for linea in bloque.splitlines()
    ]

    def llenar(hueco: re.Match) -> str:
        linea = next(s for s in soluciones if s.startswith(hueco[2]))
        soluciones.remove(linea)
        return hueco[1] + linea

    sys.modules["matplotlib"] = types.ModuleType("matplotlib")
    sys.modules["matplotlib.pyplot"] = MagicMock()
    espacio, salida = {}, io.StringIO()
    with contextlib.redirect_stdout(salida):
        for texto, tipo in textos:
            if tipo == "code":
                codigo = HUECO.sub(llenar, ORDEN.sub("", texto))
                exec(compile(codigo, str(cuaderno), "exec"), espacio)
    return re.search(r"Código para la página: (\S+)", salida.getvalue())[1]


if __name__ == "__main__":
    for ruta in map(Path, sys.argv[1:] or sorted(Path("cuadernos").rglob("*.ipynb"))):
        codigo = resolver(ruta)
        print(ruta, codigo, hashlib.sha256(codigo.encode()).hexdigest())
