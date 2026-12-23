# Diseño del dashboard

**Para quién:** responsables de operaciones y de clientes en un e-commerce, y empresas que evalúan el proyecto.
**Qué deben entender en diez segundos:** qué provoca las malas reseñas y qué arreglar primero.
**Idea:** un informe de decisión. Cada página abre con una banda de color y su conclusión o su pregunta.
**Intensidad:** ENERGY 2 / RHYTHM 3 / MOTION 1. La portada habla fuerte, sus secciones cambian de forma y nada se mueve solo.

| Elemento | Decisión | Motivo |
|---|---|---|
| Salmón `#F9A896` | Solo en la banda de cada página y en el menú | Recuerda a la prensa económica, impresa en papel salmón, y separa la conclusión de los datos |
| Verde botella `#12302B` | Texto, datos normales y botones | Contraste de 7,5 sobre el salmón y 14 sobre el blanco |
| Rojo `#B3121D` | Solo lo que va mal | Quien mira encuentra el problema sin leer la leyenda |
| Terracota `#CF6148` | Solo la segunda línea de una gráfica | Se distingue del verde y no se confunde con el rojo de alarma |
| Letra Schibsted Grotesk | Títulos, textos y cifras | Se diseñó para un grupo de prensa: titulares compactos y textos fáciles de leer |
| La curva de la portada | El borde de la banda son los datos de cada mes | Es el dibujo propio del proyecto y sirve de gráfica, no de adorno |
| Portada en tres decisiones | Primero, después y cada semana, con títulos por prioridad | Quien decide necesita un orden, no una cuadrícula de tarjetas |
| Líneas gruesas en vez de cajas | Una abre cada bloque de datos | Agrupan sin meter cajas dentro de cajas |
| Menú arriba, en una línea | Las ocho páginas a la vista | Deja todo el ancho a las gráficas. En el móvil pasa a un panel |

## Reglas

- El color nunca va solo: lo acompañan un texto, una cifra, un trazo o una forma.
- Cada gráfica tiene cerca una tabla con sus datos, para quien no usa el ratón.
- Los textos de clientes van marcados como portugués y siempre escapados.
- El foco del teclado se ve en todos los controles.
- Los dibujos SVG de la portada se insertan sin limpiar: solo pueden llevar cifras propias, nunca texto de clientes.
- Los bordes de campos y botones usan `#7A938D` (3,3 de contraste). El gris `#CBD6D3` es solo para líneas y separadores.
- La letra se mide en `rem` y parte del tamaño elegido en el navegador.
- En el alto contraste de Windows, las barras y los controles usan los colores del sistema, y las gráficas conservan su fondo blanco.
