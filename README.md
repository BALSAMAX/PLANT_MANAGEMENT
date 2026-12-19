# BALSAMAX — Plant Management (Odoo 20)

Módulos propios de **BALSAMAX S.A.S.** (industria de balsa, La Concordia – Ecuador) para Odoo 20 alojado en **Odoo.sh**.

Odoo.sh instala los módulos que están en la raíz de este repositorio.

## Módulos

| Módulo | Estado | Qué hace |
|---|---|---|
| `balsamax_base` | v1 | Menú BALSAMAX, cámaras de secado, categorías de madera, marca de proveedores de balsa, grupos de usuario |
| `balsamax_recepcion` | v1 | Recepción de madera verde: guía SPF, BFT primera/segunda, precios, anticipos a proveedores, comprobante PDF |
| `balsamax_secado` | pendiente | Cargas de cámara, merma, humedad, días de secado |
| `balsamax_taller` | pendiente | Producción por categoría y rendimiento por lote |
| `balsamax_exportacion` | pendiente | Bloques, tally, packing list y proforma por contenedor |
| `balsamax_destajo` | pendiente | Pago por volumen (péndulos, cepillos, sierras) |

## Flujo de la madera

Recepción (lote MV) → Secado (cámara) → Taller → Bloques → Contenedor

El **lote MV** (`MV-2027-00001`) creado en la recepción es la llave que seguirá la madera en todos los módulos.

## Forma de trabajo

- `main` = **producción**. No se programa directo aquí.
- Cada cambio va en una rama (`feature/...`). Odoo.sh crea un ambiente de desarrollo por rama.
- Se prueba en **staging** con copia de datos reales antes de unir a `main`.
- Versión de módulo: `20.0.MAYOR.MENOR.PARCHE`.

## Unidad de medida

Los volúmenes se guardan en **BFT (pie tablar)** como campos numéricos con dos decimales.
