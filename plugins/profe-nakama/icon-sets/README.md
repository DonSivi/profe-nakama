# Íconos de terceros

Cada archivo `.pack` es una copia **sin modificar** de los íconos SVG de un juego público de otro autor, tomada de su paquete de npm fijado a una versión. Nami dibuja los íconos de las presentaciones con ellos: no se descarga nada. Cada juego conserva su propia licencia, que es la que rige sobre él, no la licencia de profe-nakama.

| Archivo | Paquete de npm | Versión fijada | Licencia | Hash de integridad del paquete | Íconos |
| --- | --- | --- | --- | --- | --- |
| `lucide.pack` | [lucide-static](https://www.npmjs.com/package/lucide-static) | `1.66.0` | ISC (`lucide.LICENSE.txt`) | `sha512-j8Bjf/f21PtlD8p0wx1lRxyOrs98WZ1QEImkWmfskuJ8mOCwTN7Dwc6EHUzJDSzh79aB+Bo7SWcoTCM2zEjnJg==` | 2292 |
| `phosphor.pack` | [@phosphor-icons/core](https://www.npmjs.com/package/@phosphor-icons/core) | `2.1.1` | MIT (`phosphor.LICENSE.txt`) | `sha512-v4ARvrip4qBCImOE5rmPUylOEK4iiED9ZyKjcvzuezqMaiRASCHKcRIuvvxL/twvLpkfnEODCOJp5dM4eZilxQ==` | 9072 |
| `tabler.pack` | [@tabler/icons](https://www.npmjs.com/package/@tabler/icons) | `3.50.0` | MIT (`tabler.LICENSE.txt`) | `sha512-HflLxyrH1cqC7s7jzQGSjpsTAVIoaf7+/yHjbdM59rJQBMjliibp+LYhDPFxOMcwa1M8DNpOk6ENzQiWn9a1Dg==` | 6257 |
| `material.pack` | [@material-symbols/svg-400](https://www.npmjs.com/package/@material-symbols/svg-400) | `0.48.2` | Apache-2.0 (`material.LICENSE.txt`) | `sha512-JJXRvRoHhMbrSFQIkiUwjFkCnurH0Yg+cGMCn9xS0PRtLXovIAQCz7NltNn/teQ9VRYmbzZB75Uw6Hx0umu5Bg==` | 23622 |
| `iconoir.pack` | [iconoir](https://www.npmjs.com/package/iconoir) | `7.12.1` | MIT (`iconoir.LICENSE.txt`) | `sha512-7ei4jd1bss0Ukyz/bbM9Zc96aLfZuwTEkSW8u5fx5h3X9912MsnmWwPw9LyTUtcf0ShfTzQeQ9oG7IslW3hrLg==` | 1671 |

Cada paquete es un solo flujo comprimido con `lzma` (los SVG de los estilos que usa el plugin, ordenados por ruta) con un índice de nombres; `sources.json` guarda además el `sha256` de cada `.pack`. Se arman y se verifican con `tools/icon_packs.py` (en `going-merry`, no se publica): `build` baja el paquete fijado, comprueba su hash de integridad y escribe todo esto; `check` verifica sin conexión que nada cambió. Para cambiar una versión: editar `SETS` en `scripts/pptx_icons.py` y correr `build --pin --set <juego>`.
