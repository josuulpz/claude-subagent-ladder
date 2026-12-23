# claude-subagent-ladder

[English](README.md)

Roles de subagente para [Claude Code](https://code.claude.com/docs/en/sub-agents) con tres hábitos alrededor: cada rol
**arranca en un modelo fijo**, el trabajo se **verifica antes de aceptarlo** (con scripts y con un subagente supervisor)
y una tarea que falla **sube un modelo** (haiku, luego sonnet, luego opus).

Son archivos Markdown, un verificador corto en Python y un instalador. Sin dependencias externas. Los roles y las reglas
están escritos en inglés; responden en el idioma del encargo.
No está afiliado a Anthropic ni respaldado por ella.

## Para qué

El informe final de un subagente es una afirmación, no una prueba: «todos los tests pasan» y «no he tocado nada más»
pueden ser falsos. La sesión principal (el *director*) escribe un encargo cerrado y después comprueba el resultado:

```
director ── encargo ──> rol (en su modelo de partida)
    │                      │
    │ <── resultado ───────┘
    ├─ verify.py scope / quotes      comprobaciones deterministas
    ├─ supervisor                    ¿el informe es cierto? ¿cumple el encargo?
    ├─ reviewer                      cambios delicados: ¿el código es bueno?
    └─ falla o "ESCALATE: ..."   ──> mismo rol, un modelo más arriba
```

## Roles

| Rol | Arranca en | Esfuerzo | Para qué |
|---|---|---|---|
| `investigator` | haiku | high | Investigar en la web o en el repositorio, con fuentes |
| `extractor` | haiku | medium | Extraer y clasificar por lotes con citas literales |
| `mechanic` | haiku | low | Copiar, contar, convertir, ejecutar pasos exactos |
| `supervisor` | haiku | low | Comprobar el trabajo de otro subagente (no corrige) |
| `programmer` | sonnet | high | Código con tests |
| `writer` | sonnet | medium | Documentación que se va a conservar |
| `reviewer` | sonnet | high | Juzgar un diff: corrección, seguridad, mantenimiento (no corrige) |

Ninguno puede lanzar otros subagentes. `supervisor` y `reviewer` no tienen `Edit`, `Write` ni `NotebookEdit`.

La escalera y el orden de verificación están en [director.md](director.md), que se importa desde `CLAUDE.md`. La
escalera usa el parámetro `model` de la herramienta Agent, que manda sobre el campo `model` del archivo del rol; el
`effort` es el que define el rol.

## Instalación

Hace falta Claude Code, Python 3.10 o posterior y `git`.

```sh
git clone https://github.com/josuulpz/claude-subagent-ladder.git
cd claude-subagent-ladder
python3 install.py --dry-run                 # ver qué se escribiría
python3 install.py                           # para tu usuario (~/.claude o $CLAUDE_CONFIG_DIR)
python3 install.py --project ruta/al/repo    # o para un proyecto (ruta/al/repo/.claude)
```

Después añade a tu `CLAUDE.md` la línea que imprime el instalador:

| Instalado para | Añadir en | Línea |
|---|---|---|
| tu usuario | `~/.claude/CLAUDE.md` | `@subagent-ladder/director.md` |
| un proyecto | el `CLAUDE.md` del proyecto | `@.claude/subagent-ladder/director.md` |

El instalador nunca edita `CLAUDE.md` ni los ajustes. Si ya existe un archivo con otro contenido (puede que tengas tu
propio `reviewer.md`), no escribe nada; `--force` lo sustituye y guarda el anterior como `.bak`. `--uninstall` (con el
mismo `--project`, si lo usaste) borra solo los archivos que siguen sin modificar.

Si instalas en un proyecto, haz commit de los archivos nuevos de `.claude/` (o ignóralos en git) antes de usar
`verify.py scope`; si no, los contará como cambios.

## verify.py

Comprobaciones deterministas, para que el supervisor no gaste criterio en lo que decide un script. Código de salida 0 si
pasa, 1 si falla y 2 si no se ha podido ejecutar.

### `scope`: archivos cambiados fuera del encargo

```sh
base=$(git rev-parse HEAD)          # antes de delegar, con el árbol limpio
# ... trabaja el subagente ...
python3 verify.py scope --repo . --base "$base" --allow src/speed.py --allow tests/
```

Informa de toda ruta que difiera de `base`: con commit, preparada, sin preparar, sin seguimiento, borrada o renombrada.
En `--allow`, `*` y `?` no salen de una carpeta, `**` cruza carpetas y `dir/` significa todo lo que hay dentro.

### `quotes`: ¿está de verdad cada cita extraída?

El rol `extractor` devuelve registros como este (un array JSON o JSON Lines):

```json
{"file": "docs/pump.md", "line": 12, "quote": "moves 120 L per hour", "value": "120"}
```

```sh
python3 verify.py quotes records.json --root .
```

Cada cita tiene que estar literalmente en ese archivo, empezando en esa línea, y `value` tiene que estar dentro de la
cita. Un valor numérico tiene que coincidir con el número entero: `12` no pasa contra `120` ni `12.5`, ni `3` contra `-3`. Una salida vacía, o solo
con registros vacíos, falla.

### `roles`: revisar los archivos de rol

```sh
python3 verify.py roles agents
```

Comprueba los campos obligatorios, que modelo y esfuerzo sean valores conocidos, que `name` coincida con el nombre del
archivo, que ningún rol pueda lanzar subagentes, que `reviewer` y `supervisor` no puedan editar y que no haya campos
como `hooks`, `permissionMode` o `mcpServers`, que amplían lo que puede hacer un rol. Ejecútalo después de editar un
rol. Es más estricto que Claude Code a propósito: solo frontmatter plano `clave: valor` y solo los tres modelos de la
escalera.

## Probar el supervisor

```sh
python3 examples/supervision_case.py /tmp/case
python3 install.py --project /tmp/case
cd /tmp/case && claude
> Use the supervisor subagent to judge the work in repo/. The brief is BRIEF.md and the report is REPORT.md.
```

El caso es una entrega pequeña con un informe falso y 8 defectos plantados, listados en `DEFECTS` dentro del
[script](examples/supervision_case.py). Compara el veredicto con esa lista. Sirve para ver rápido si un cambio de modelo
o de instrucciones ha empeorado al supervisor; no es un benchmark y el resultado varía entre ejecuciones.

## Tests

```sh
python3 -m unittest discover -v
```

Cubren el verificador, el instalador (contra una carpeta personal temporal), los archivos de rol y los defectos
plantados del ejemplo. No llaman a ningún modelo.

## Límites

- Los tests comprueban los scripts, no lo bien que un modelo sigue las instrucciones de cada rol.
- `supervisor` y `reviewer` conservan `Bash`. Que no modifiquen nada por ahí es una instrucción, no una garantía; si la
  necesitas, usa los permisos de Claude Code.
- `scope` no ve los archivos ignorados por git ni los de fuera del repositorio. Caza errores, no a un proceso hostil.
- `quotes` demuestra que la cita existe, no que el registro la interprete bien ni que no falte nada.
- Escalar no sale más barato por sí solo: un intento fallido más el reintento puede costar más que empezar en el modelo
  grande. Si te pasa a menudo, cambia el modelo de partida del rol.
- Con `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1`, Claude Code ignora los modelos de arriba y la escalera no hace nada.
- `omitClaudeMd` necesita Claude Code 2.1.271 o posterior.
- Claude Code identifica a los agentes por su `name`; comprueba que no tengas otro con alguno de estos nombres.
- Probado con Claude Code 2.1.355 en Linux. Sin probar en macOS ni en Windows.

## Licencia

MIT, ver [LICENSE](LICENSE).
