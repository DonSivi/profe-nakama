# profe-nakama

Plugin para Claude Code que genera material didáctico editable (Word y PowerPoint) para la Educación Técnica Profesional del MEP de Costa Rica, a partir del programa de estudio.

## Instalación

Dentro de Claude Code:

```
/plugin marketplace add DonSivi/skill-profe-nakama
/plugin install profe-nakama@profe-nakama
```

Para recibir las versiones nuevas sin hacer nada: en `/plugin`, entrá en **Marketplaces**, elegí **profe-nakama** y activá **Enable auto-update**. Sin eso, las actualizaciones se piden con `/plugin marketplace update profe-nakama`.

Para empezar un proyecto:

```
/profe-nakama:luffy
```

### Requisitos

- [Claude Code](https://code.claude.com).
- Python 3.9 o más reciente. La primera vez, luffy instala los componentes que necesita (`python-docx`, `python-pptx`, `lxml`, `Pillow` y `numpy`) en la carpeta del plugin, sin tocar el resto del sistema, y antes pide permiso.
- Microsoft Word y PowerPoint para abrir los documentos generados.

## La tripulación

| Skill | Se encarga de |
|---|---|
| `luffy` | Inicia cada proyecto con un asistente, decide qué sigue y llama a las demás skills |
| `robin` | Antología y resumen de la Antología |
| `usopp` | Cuestionarios |
| `brook` | Prácticas |
| `sanji` | Proyecto |
| `zoro` | Examen |
| `nami` | Presentación de PowerPoint |
| `franky` | Planeamiento (plan de práctica pedagógica) |
| `chopper` | Revisa un proyecto contra todas las reglas y propone los ajustes |

## Reportar un problema

Abrí un reporte en [Issues](https://github.com/DonSivi/skill-profe-nakama/issues). El repositorio no acepta contribuciones de código.

## Licencia

Uso permitido, sin modificación ni redistribución. Los documentos que generás son tuyos. Ver [LICENSE](LICENSE).
