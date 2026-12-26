# DataRanger: Inicio rápido (Español)

<p>
  <a href="https://github.com/akshaysharma1088/dataranger#readme">English</a> · <strong>Español</strong>
</p>

DataRanger patrulla tus tablas de datos, corrige automáticamente solo lo que puede demostrar contrastándolo con los totales de control del origen y escala el resto a una persona con toda la evidencia.

La mayoría de las herramientas de calidad de datos se detienen en la alerta. Dejar que un agente repare datos a ciegas es arriesgado: una corrección equivocada puede pasar todos tus monitores habituales. Por eso cada patrulla sigue los mismos seis pasos sin usar modelos de lenguaje (LLM):

1. **Detectar.** Reglas y estadísticas detectan nulos, duplicados, cambios de esquema, particiones tardías, referencias rotas, errores de escala/unidades y desviaciones silenciosas.
2. **Diagnosticar.** Las alertas activadas en un día apuntan a sus causas posibles.
3. **Proponer correcciones.** Genera todas las reparaciones candidatas que podrían explicar esas alertas a partir de un catálogo fijo de plantillas (deduplicar, recargar, poner en cuarentena, corregir valores).
4. **Verificar.** [pipeverify](https://github.com/akshaysharma1088/pipeverify) comprueba cada corrección contra los totales de control del origen sobre una copia, nunca sobre tus tablas reales.
5. **Decidir.** Si una corrección queda demostrada (su diferencia con el origen no rebasa el umbral calibrado) y es de bajo riesgo, se escribe en una versión nueva (jamás sobrescribe el origen). En cualquier otro caso, se escala a una persona.
6. **Informar.** Cada detección, prueba y decisión queda registrada en un panel interactivo (`dashboard.html`) y en un registro de auditoría (`audit.jsonl`).

---

## Pruébalo en un minuto

```bash
pip install dataranger
dataranger demo
```

La demostración patrulla una tabla de pagos de ejemplo con problemas introducidos a propósito y genera un informe que puedes abrir en el navegador (`dataranger-demo/dashboard.html`). Se ejecuta localmente en pocos segundos, sin cuenta ni clave de API. Añade `--open` para abrir el panel automáticamente al terminar:

```bash
dataranger demo --open
```

![Instalación de DataRanger, ejecución de la demo y apertura de un incidente corregido en el informe](https://raw.githubusercontent.com/akshaysharma1088/dataranger/main/docs/assets/demo.gif)

Para cada incidente, el informe muestra todas las correcciones que DataRanger probó en una copia y a qué distancia dejó cada una los datos de los totales de control del origen. Por ejemplo, si dividir entre 100 los importes de un canal cuadra exactamente con el origen, esa corrección se aprueba; aplicar esa misma división a todos los canales dejaría una diferencia del 99 % y se descarta.

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/akshaysharma1088/dataranger/blob/main/examples/try_dataranger.ipynb)

También puedes ejecutar el [cuaderno interactivo de demostración](https://github.com/akshaysharma1088/dataranger/blob/main/examples/try_dataranger.ipynb) directamente en el navegador para ver el resumen, las filas de auditoría y el panel sin instalar nada en tu máquina.

### Notas para Windows

En Windows, si después de instalar aparece que `dataranger` «no se reconoce», ejecútalo como `python -m dataranger`. Si encuentras algún error al conectar tus propias tablas, consulta la [guía de solución de problemas](../troubleshooting.md).

**Windows (PowerShell):** Si usas un entorno virtual, actívalo con `.\.venv\Scripts\Activate.ps1` (ejecuta antes `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` si la sesión bloquea la ejecución de scripts). En los comandos multilínea de abajo, sustituye la barra invertida `\` de final de línea por un acento grave (`` ` ``), pon entre comillas las rutas con espacios (por ejemplo, `"C:\mis datos\payments.csv"`) y define variables de entorno con `$env:VAR = "valor"` (por ejemplo, `$env:DATARANGER_WEBHOOK = "https://..."`).

---

## Tu primera patrulla

### Sobre tablas de DuckDB

Si tienes una tabla de hechos particionada por fecha, una tabla de referencia y la tabla de totales de control del origen en DuckDB:

```bash
dataranger patrol --db warehouse.duckdb --table payments --ref-table customers \
    --manifest-table ops.payments_totals --key payment_id --reference customer_id \
    --date booking_date --segment channel --amount amount
```

### Directamente sobre archivos exportados

No necesitas base de datos para empezar: apunta directamente a tus archivos exportados. El lector detecta el formato por la extensión (`.csv`, `.tsv`, `.parquet`/`.pq`, `.jsonl` o `.ndjson`, además de exportaciones comprimidas con gzip como `.csv.gz` o Zstandard como `.csv.zst`; para libros `.xlsx`, instala `pip install "dataranger[excel]"` y usa `--sheet NOMBRE` si los datos no están en la primera hoja):

```bash
dataranger patrol --facts-file payments.csv --ref-file customers.csv \
    --manifest-file control_totals.csv --key payment_id --reference customer_id \
    --date booking_date --segment channel --amount amount
```

Usa una sola fuente a la vez. Con archivos, `--table` es opcional y solo cambia el título del informe (por defecto usa el nombre del archivo de hechos). Añade `--days 45` a cualquier fuente para patrullar únicamente los días más recientes, y `--open` para abrir `dashboard.html` en tu navegador en cuanto esté listo.

Por defecto, DataRanger espera que la columna de fecha se llame `txn_date` y la de segmento `channel`. Si en tus datos tienen otros nombres, indícalos con `--date` y `--segment`. Si algún término te resulta nuevo, el [glosario](../glossary.md) lo explica con ejemplos de la demo.

### Totales de control y archivos de salida

La tabla de totales de control contiene una fila por fecha y segmento, más una fila con segmento `*` para el total del día completo, con las columnas `n` (número de filas) y `amount` (suma de importes). DataRanger **nunca modifica tus tablas de entrada**:

- Las particiones reparadas se escriben en `fixed_version.csv`.
- Cada decisión y su evidencia van a `audit.jsonl`.
- Un resumen de una fila por incidente para hojas de cálculo se guarda en `incidents.csv`.
- El informe matutino se genera en `dashboard.html`.

Si todavía no tienes una tabla de totales de control, constrúyela a partir de la tabla cruda (*raw* o *landing*) desde la que cargas los hechos, usando las mismas opciones de columnas:

```bash
dataranger totals --db warehouse.duckdb --table raw.payments --out-table ops.payments_totals \
    --date booking_date --segment channel --amount amount
dataranger totals --facts-file raw_payments.parquet --out control_totals.csv \
    --date booking_date --segment channel --amount amount
```

`totals` cuenta las filas de cada día (una marca de tiempo cuenta en su día calendario) y suma el importe por segmento y para el día completo (`*`). Se detiene si alguna fila no tiene fecha o ya usa el valor de segmento `*`; las filas con segmento vacío cuentan solo en la fila `*` del día. `--out-table` es la única opción con la que DataRanger escribe en tu base de datos: escribe únicamente la tabla que indiques, solo reemplaza una tabla existente si ya tiene las columnas de totales de control, y nunca sobrescribe la tabla `--table` de la que lee. Si vuelves a ejecutar `totals`, se reemplaza el resultado anterior. Genera siempre los totales antes de la carga que quieras verificar.

Añade `--key payment_id` (tu columna de clave primaria) al ejecutar `totals` para publicar también un `hash_total` diario. Contar filas y sumar importes no basta cuando dos errores se compensan dentro del mismo día; `hash_total` cambia en cuanto difiere la clave o el importe de cualquier fila, y `patrol` lo aprovecha automáticamente cuando está presente.

---

## Automatización, alertas y calibración

Para tareas programadas en CI o cron:

- Añade `--json` a `patrol` para imprimir un objeto JSON con `incidents`, `auto_fixed`, `no_action`, `escalate` y la ruta `report`.
- Añade `--fail-on-escalate` para devolver el código de salida `2` cuando al menos un incidente requiera revisión humana (o `0` en caso contrario). Consulta la [referencia de códigos de salida y archivos de informe](../reference.md) para más detalles.
- Añade `--notify-webhook URL` (o define `DATARANGER_WEBHOOK`) para enviar resúmenes de escalado a Slack, Microsoft Teams, Discord, Google Chat, Mattermost, Rocket.Chat o PagerDuty; añade `--notify-always` si también quieres notificación aunque ningún incidente requiera revisión humana. Puedes copiar el [ejemplo de GitHub Actions](https://github.com/akshaysharma1088/dataranger/blob/main/examples/scheduled/) para ejecutar una patrulla diaria.

El umbral por defecto está calibrado sobre el benchmark DQ-Repair para un objetivo del 1 %. Cuando tu equipo haya revisado decisiones reales de DataRanger, puedes calibrarlo con tus propios datos (`reviewed.csv` con columnas `partition` y `verdict`, `right` o `wrong`):

```bash
dataranger calibrate --audit report/audit.jsonl --labels reviewed.csv --alpha 0.01
```

Hacen falta unos 300 incidentes revisados para certificar un objetivo del 1 % y unos 60 para el 5 %.

## Autocompletado en la terminal

`dataranger patrol` cuenta con más de treinta opciones, así que vale la pena activar el autocompletado en tu shell:

```bash
# bash: añade esta línea a ~/.bashrc
eval "$(dataranger completion bash)"

# zsh: añade esta línea a ~/.zshrc
eval "$(dataranger completion zsh)"
```

## Más documentación

La documentación completa en inglés cubre Snowflake, Postgres, MySQL/MariaDB, Oracle, SQLite, modelos de dbt, runbooks (`--runbooks`) y reglas de escalado propias (`--playbook`), ventanas de datos tardíos (`--lateness-days`), GitHub Actions y el servidor MCP para agentes:

- [Documentación principal (inglés)](https://akshaysharma1088.github.io/dataranger/)
- [Guía de inicio en inglés](../getting-started.md)
- [Solución de problemas](../troubleshooting.md) y [Glosario](../glossary.md)
