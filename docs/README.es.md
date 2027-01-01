# ReportRift

**Dale a cualquier agente de IA pruebas ejecutables para su trabajo.** Un total de ventas puede ser correcto aunque una fila desaparezca y otro monto aumente. ReportRift detecta ambos cambios antes de que la IA entregue el archivo.

- CSV, TSV y JSON: sin dependencias de ejecución.
- Excel XLSX: adaptador opcional de valores; rechaza fórmulas.
- Números declarados en un reporte de texto: recalcula conteos y sumas.
- Contrato revisado: múltiples comprobaciones, hashes de fuentes y criterios.

Desde el repositorio descargado: 

```sh
python -m reportrift demo
python -m reportrift compare examples/source.csv examples/draft.json --key id --numeric amount
```

El primer comando muestra cinco pruebas sintéticas; el segundo devuelve FAIL (1) incluso cuando ambos totales son 200. Con `examples/fixed.json` devuelve PASS.

Instalación local: `python -m pip install .`. Excel opcional: `python -m pip install ".[xlsx]"`. Copia [la skill](../skills/reportrift/SKILL.md) a la ubicación documentada por tu cliente. No se instala automáticamente ni se toca la configuración del agente.

PASS se limita a los criterios declarados. INVALID (2) significa que no se pudo comprobar algo. No implica exactitud semántica, datos de origen correctos ni auditoría financiera. Los datos permanecen locales; revisa los reportes antes de compartir.

[README inglés](../README.md) · [Contrato](contract.md)

Versión 0.2: [playground local](playground.html) para CSV sin instalar Python (abre el HTML descargado), conciliación por región/grupo y recibo reejecutable con hash de contrato aprobado. Las comprobaciones agrupadas detectan montos desplazados aunque el total general coincida.
