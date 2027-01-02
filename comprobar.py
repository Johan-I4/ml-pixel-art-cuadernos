"""Comprueba que cada cuaderno se pueda resolver con las soluciones que él mismo trae.

Uso: python3 comprobar.py [cuaderno.ipynb ...]   (matplotlib se sustituye)

Necesita numpy y los paquetes que instale cada cuaderno: las líneas que empiezan
con % o ! se saltan. En los talleres de C++ hay dos excepciones, que trabajan en una
carpeta temporal: las celdas `%%writefile` se escriben y las órdenes `!g++` se ejecutan.

Cada `nombre = ...` o `return ...` del cuaderno se cambia, en orden, por la línea
que empieza igual en sus «Solución explicada». En C++ terminan con `...;`. Imprime el código final y su huella,
que es la que lleva `practica.yaml`.
"""

import contextlib
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import types
from pathlib import Path
from unittest.mock import MagicMock

# Órdenes de Colab, como `%pip install` o `!nvidia-smi`: no son Python.
ORDEN = re.compile(r"^ *[%!].*$", re.M)
COMPILAR = re.compile(r"^( *)!(g\+\+ .*)$", re.M)
HUECO = re.compile(r"^( *)(\w+ = |return )\.\.\.$", re.M)
HUECO_CPP = re.compile(r"^( *)(\S.*? \+?= |return )\.\.\.;$", re.M)
ESCRIBIR = re.compile(r"^%%writefile (\S+)\n")


def compilar(orden: str) -> None:
    """Ejecuta una orden de g++ tal como la escribe el cuaderno."""
    hecho = subprocess.run(["bash", "-c", orden], capture_output=True, text=True)
    if hecho.returncode:
        raise RuntimeError(f"No compiló: {orden}\n{hecho.stderr}")


@contextlib.contextmanager
def carpeta_temporal():
    """Trabaja en una carpeta que se borra al salir, para no dejar archivos en el repositorio."""
    antes = Path.cwd()
    with tempfile.TemporaryDirectory() as carpeta:
        os.chdir(carpeta)
        sys.path.insert(0, carpeta)
        try:
            yield
        finally:
            sys.path.remove(carpeta)
            os.chdir(antes)


def resolver(cuaderno: Path) -> str:
    """Ejecuta el cuaderno con sus soluciones y devuelve el código que muestra."""
    celdas = json.loads(cuaderno.read_text())["cells"]
    textos = [("".join(c["source"]), c["cell_type"]) for c in celdas]
    soluciones = [
        linea
        for texto, tipo in textos
        if tipo == "markdown"
        for bloque in re.findall(r"```(?:python|cpp)\n(.*?)```", texto, re.S)
        for linea in bloque.splitlines()
    ]

    def llenar(hueco: re.Match) -> str:
        linea = next(s for s in soluciones if s.startswith(hueco[2]))
        soluciones.remove(linea)
        return hueco[1] + linea

    sys.modules["matplotlib"] = types.ModuleType("matplotlib")
    sys.modules["matplotlib.pyplot"] = MagicMock()
    espacio, salida = {"_compilar": compilar}, io.StringIO()
    with carpeta_temporal(), contextlib.redirect_stdout(salida):
        for texto, tipo in textos:
            if tipo != "code":
                continue
            if archivo := ESCRIBIR.match(texto):
                Path(archivo[1]).write_text(HUECO_CPP.sub(llenar, texto[archivo.end() :]))
                continue
            codigo = COMPILAR.sub(lambda m: f"{m[1]}_compilar({m[2]!r})", texto)
            codigo = HUECO.sub(llenar, ORDEN.sub("", codigo))
            exec(compile(codigo, str(cuaderno), "exec"), espacio)
    return re.search(r"Código para la página: (\S+)", salida.getvalue())[1]


if __name__ == "__main__":
    for ruta in map(Path, sys.argv[1:] or sorted(Path("cuadernos").rglob("*.ipynb"))):
        codigo = resolver(ruta)
        print(ruta, codigo, hashlib.sha256(codigo.encode()).hexdigest())
