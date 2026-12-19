# BALSAMAX — Plant Management (Odoo 20)

Módulos propios de **BALSAMAX S.A.S.** (industria de balsa, La Concordia – Ecuador) para Odoo 20 alojado en **Odoo.sh**.

Odoo.sh instala los módulos que están en la raíz de este repositorio.

## Módulos

| Módulo | Estado | Qué hace |
|---|---|---|
| `balsamax_base` | v1 | Menú BALSAMAX, cámaras de secado, categorías de madera, marca de proveedores de balsa, grupos de usuario |
| `balsamax_recepcion` | v2 | Recepción por viaje con bultos etiquetados (código de 6 dígitos), calificación primera/segunda/rechazo, anticipo por viaje, factura de proveedor en Contabilidad, control PDF |
| `balsamax_secado` | v1 | Tablero de cámaras, cargas cámara-lote con bultos por código, volumen por espesor (real y pagado), fina/gruesa, días en cámara, actas de entrega al taller |
| `balsamax_taller` | pendiente | Producción por categoría y rendimiento por lote |
| `balsamax_exportacion` | pendiente | Bloques, tally, packing list y proforma por contenedor |
| `balsamax_destajo` | pendiente | Pago por volumen (péndulos, cepillos, sierras) |

## Flujo de la madera

Recepción (lote MV) → Secado (cámara) → Taller → Bloques → Contenedor

- **Recepción** (`REC-2027-00001`): un viaje de un proveedor.
- **Bulto / etiqueta** (`150001`): 2 dígitos de espesor (10 = 1", 15 = 1½", 20 = 2", 25 = 2½", 30 = 3", 35 = 3½", 40 = 4") + 4 de secuencia por espesor. Se reinicia cada año. Es la llave que sigue la madera en cámara y taller.
- **Lote** = carga de cámara (ej. cámara 13, lote 4 → `13-4`). Lo maneja el módulo de secado.

## De dónde sale el volumen

El volumen **no** se toma de la guía. En planta se descarga el camión, se clasifica, se arman los bultos **separados por espesor y calidad** y a cada bulto se le pone una **etiqueta** con plantillas, espesor y largo. El volumen del viaje es la **suma de sus etiquetas**. La guía SPF (m³) se registra solo para comparar.

## Cálculo de volumen

| Calidad | BFT real | BFT pagado |
|---|---|---|
| Primera | plantillas × espesor × largo × 45 / 12 | igual al real |
| Segunda | plantillas × espesor × largo × 45 / 12 | plantillas × espesor × largo × 43 / 12 × (1 − 25 %) |
| Rechazo (PNC) | plantillas × espesor × largo × 45 / 12 | 0 |

El ancho no se anota en la etiqueta: depende de la calidad (parámetros). El **largo** se elige de una lista (hoy 4 y 3 pies; se agregan más en Configuración ▸ Largos de bulto). Cada etiqueta pertenece a **un solo proveedor** (el del viaje). Cámara y lote no se registran en la recepción: los asigna el equipo de secado al cargar la cámara.

**Se guardan los dos volúmenes** (real y pagado) en cada bulto y en cada recepción:

- **Rendimiento y desperdicio oficiales** → se calculan sobre el **BFT pagado**.
- **Rendimiento real de la madera** → se calcula sobre el **BFT real**. Comparar ambos muestra si la forma de descontar la segunda es adecuada.
- `% descuento efectivo` por recepción = (real − pagado) ÷ real.

45, 43 y 25 % se editan en BALSAMAX ▸ Configuración ▸ Parámetros de calificación. El precio por BFT se negocia por proveedor (ficha del contacto) y se propone en cada recepción.

## Flujo de la recepción

Calificación → Pendiente factura → Pendiente pago → Pagado

1. **Calificación**: datos del viaje (guía SPF, m³ de la guía, procedencia, placa, tipo de carro, medidas, hora y fechas) y un renglón por bulto.
2. **Cerrar calificación**: asigna los códigos de 6 dígitos.
3. **Factura**: se crea la factura de proveedor en Contabilidad (retenciones SRI por la localización Ecuador) o se vincula una ya registrada.
4. **Pagado**: solo el Jefe de planta.

## Forma de trabajo

- `main` = **producción**. No se programa directo aquí.
- Cada cambio va en una rama (`feature/...`). Odoo.sh crea un ambiente de desarrollo por rama.
- Se prueba en **staging** con copia de datos reales antes de unir a `main`.
- Versión de módulo: `20.0.MAYOR.MENOR.PARCHE`.

## Unidad de medida

Los volúmenes se guardan en **BFT (pie tablar)** como campos numéricos con dos decimales.

## Secado (`balsamax_secado`)

Cargando → Secando → Seca (descargada) → Entregada al taller

1. **Nueva carga**: se elige la cámara; el lote se propone solo (siguiente número de esa cámara). Nombre: `13-4`.
2. **Agregar bultos**: se escanean o escriben los códigos de 6 dígitos. El sistema rechaza códigos que no existen, de recepciones sin cerrar o que ya están en otra carga.
3. **Iniciar secado** → la salida estimada es entrada + días previstos (12 por defecto).
4. **Descargar cámara**: registra la fecha de salida.
5. **Acta de entrega al taller**: agrupa una o varias cargas secas; al confirmarla, las cargas y sus bultos pasan a "En taller".

Cada bulto muestra su ubicación: patio, en cámara, seco por entregar o en taller. Una cámara no puede tener dos cargas sin descargar.
