# Novedades de Forge

Lista para revisar lo que entra en producción. La home publica lo mismo, más corto, en la sección Novedades.

Los títulos que ve Google están en el HTML de cada página (home, encargos, líneas, mapa y base de datos), con hreflang de los 8 idiomas. La home ya no repite el buscador de encargos: el catálogo es la misma página.

## 2 dic 2026 — Tops y Espía de Corea y Taiwán

`tops-corea.html`, `tops-taiwan.html`, `espia.html?region=kr` y `espia.html?region=tw`. Español e inglés en el sitemap, con hreflang es, en y x-default.

- El ranking es una muestra (top general y por clase), no el ranking completo de NC. Al abrir un personaje te quedas en Forge y la ficha sale de la armería pública de NC, igual que en Global.
- Espía busca en esa armería. En Corea y Taiwán el nombre puede ser de un carácter (꽃). En Global sigue pidiendo dos: NC acepta una letra, pero devuelve el tope de 10000 y no identifica a nadie.
- Seis retratos de la muestra no coinciden con un personaje vivo y enlazan a la búsqueda por nombre. El luchador (brawler) enseña el equipo; no hay catálogo de habilidades de esa clase.

## 1 dic 2026 — Catálogo de encargos del Abismo

`campo.html` deja de ser solo un buscador. Sale el catálogo del cliente, por facción (Elyos / Asmodian) y pestaña (emergencia, semanal, jefes, fabricación).

- La lista es la de aion2data, cliente global 2026.11.11, leída el 17 nov 2026: https://aion2data.com/item-collections
- No es lo que el NPC ofrece ahora. El cliente no publica el turno de hoy. Se marcan los que salen y quedan guardados en el navegador.
- Si el objeto cae en el mapa, la fila abre la zona con más sitios. El mapa sigue siendo el de gaming.tools.
- Si se fabrica, se ve la receta de una pieza (la de menor maestría) y cada material que está en el mapa. Las recetas son las de https://aion2data.com/crafting
- La lista no multiplica materiales por los fallos del craft: es la receta de una pieza, y al lado dice cuántas pide el encargo.
- Lo que no está en el mapa ni en una receta publicada se dice, no se inventa un sitio.
- Buscar sigue abriendo bichos, drops y nodos, y además filtra el catálogo en todas las pestañas de la facción.

## 1 dic 2026 — Líneas del equipo

Página `nota.html`. Buscas un personaje y, hueco a hueco, ves qué líneas de vínculo lleva más del 80 % de los mejores de su clase y cuáles te faltan.

- La cuota sale de la tabla pública de kisk del 19 oct 2026 (PvE de Corea, armería de NC): https://kisk.app/scoring
- El equipo del personaje sale de la misma armería, por Espía.
- No hay letra (A, S, BiS). Esa nota compara tu tirada con el máximo del hueco, y ese máximo no está publicado. Inventarlo sería una nota falsa.
- La barra es la cuota de los mejores, no lo buena que es tu tirada.
- Ocho clases. Pendientes, anillos y brazaletes comparten la lista de su hueco.

## 1 dic 2026 — Home y encargos

Ya en producción (`61b947c`).

- La home queda en bloques: Espía, Novedades, Para jugar ahora, Calculadoras, Consultar, y debajo clases, tops, builds, noticias y preguntas.
- `campo.html` busca un objeto o un bicho y abre el mapa de la zona. La carne vinculada de Balaur abre el piso exterior con 144 sitios.
- El sitemap incluye `campo.html` y los mapas del piso B, el exterior, Poeta e Ishalgen.
