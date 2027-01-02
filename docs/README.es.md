<img src="../assets/brand/wordmark-light.png" width="520" alt="Rowfox">

# Rowfox

[Explora los benchmarks y datos originales](https://danielfullsite.github.io/rowfox/performance.html). Las mediciones experimentales y de distintas versiones se muestran por separado.
[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-danielfullsite-rowfox-604c1178/badge.svg)](https://www.tensorblock.co/mcp/servers/github-danielfullsite-rowfox-604c1178)

[**Comprueba tus propios CSV sin instalar nada**](https://danielfullsite.github.io/rowfox/playground.html#workspace) · Los archivos se procesan en tu navegador.

[Prueba el reto de 10 segundos](https://danielfullsite.github.io/rowfox/swap/) · [Olimpiadas de hojas de cálculo con IA](https://danielfullsite.github.io/rowfox/olympics/)

**0.7.3** · Dos millones de filas desordenadas por CSV. Rowfox detectó el cambio en 1.552 s y el adaptador de DuckDB con cuatro hilos en 2.557 s. Medianas de tres corridas en caliente en un equipo. [Método](../lab/DUCKDB.md) · [Inspección de Excel](xlsx-integrity.md) · [Descargar](https://github.com/danielfullsite/rowfox/releases/tag/v0.7.3)

Si Rowfox te ayudó a detectar un error, dale una estrella en GitHub.


**Dale a cualquier agente de IA pruebas ejecutables para su trabajo.** Un total de ventas puede ser correcto aunque una fila desaparezca y otro monto aumente. Rowfox detecta ambos cambios antes de que la IA entregue el archivo.

- CSV, TSV y JSON: sin dependencias de ejecución.
- Excel XLSX: adaptador opcional de valores; rechaza fórmulas.
- Números declarados en un reporte de texto: recalcula conteos y sumas.
- Contrato revisado: múltiples comprobaciones, hashes de fuentes y criterios.

Con [uv](https://docs.astral.sh/uv/) y Git, puedes probarlo con un comando, sin descargar manualmente el código:

```sh
uvx --from git+https://github.com/danielfullsite/rowfox rowfox demo
```

Desde el repositorio descargado: 

```sh
python -m rowfox demo
python -m rowfox compare examples/source.csv examples/draft.json --key id --numeric amount
```

El primer comando muestra cinco pruebas sintéticas; el segundo devuelve FAIL (1) incluso cuando ambos totales son 200. Con `examples/fixed.json` devuelve PASS.

Para instalar únicamente la skill en el proyecto (requiere Node/npm):

```sh
npx --yes skills@1.12.2 add danielfullsite/rowfox --skill rowfox --agent codex claude-code --copy -y
```

Revisa las instrucciones antes de usarla; instala el CLI por separado.

Instalación local: `python -m pip install .`. Excel opcional: `python -m pip install ".[xlsx]"`. Copia [la skill](../skills/rowfox/SKILL.md) a la ubicación documentada por tu cliente. No se instala automáticamente ni se toca la configuración del agente.

PASS se limita a los criterios declarados. INVALID (2) significa que no se pudo comprobar algo. No implica exactitud semántica, datos de origen correctos ni auditoría financiera. Los datos permanecen locales; revisa los reportes antes de compartir.

[README inglés](../README.md) · [Contrato](contract.md)

Versión 0.2: [playground local](playground.html) para CSV sin instalar Python (abre el HTML descargado), conciliación por región/grupo y recibo reejecutable con hash de contrato aprobado. Las comprobaciones agrupadas detectan montos desplazados aunque el total general coincida.

**0.3:** cambios de celdas autorizados (todo lo demás debe permanecer igual),
reglas para JSON anidado y artefactos, JUnit para CI y una instalación explícita
de la skill por proyecto: `rowfox install-skill --client codex --project .`
(o `--client claude`). [Ejemplos y límites](deliverables.md).
[Benchmark público NOAA](../lab/REAL_WORLD.md): 18/18 decisiones correctas,
csv-diff 13/18 como gate y pandas personalizado 18/18; casos diseñados sobre
datos reales, no tasa de fallas de IA.

## Rowfox gate

Archivos grandes CSV o TSV con clave única. Ver [instalación y límites](gate.md) y [pruebas a escala](../lab/SCALE.md).

```sh
python -m rowfox gate examples/source.csv examples/equivalent.csv --key id --numeric amount --json
```
