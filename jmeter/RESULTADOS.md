# Rendimiento de las pujas de ECILOST

Pruebas del 21 de noviembre de 2026 con Apache JMeter 5.6.3 sobre el entorno local de Docker Compose. Se usaron dos salas por ejecución. Se contabilizaron las pujas con respuesta HTTP 201 y recibo único conciliado contra PostgreSQL.

## Carga nominal

La corrida `3ba0af2b` usó 24 hilos y duró 598,195 s medidos sobre 600 s programados. Hubo 8.994 intentos, 7.450 pujas confirmadas, 1.544 conflictos esperados y cero muestras con fallos inesperados. El rendimiento medio fue de **12,45 TPS y 747,25 TPM**. El percentil 95 de las iteraciones confirmadas, que incluían la consulta de la ronda y el envío de la puja, fue de 135 ms.

## Capacidad sostenible observada

Cada nivel tuvo 120 s programados. Se evaluaron tres bloques de 30 s tras alcanzar el total de hilos y esperar 5 s. Para aceptar un nivel, cada bloque debía conservar todos los hilos, registrar un p95 del POST inferior a 1.000 ms y mantener menos del 1 % de muestras con fallos inesperados. El último bloque debía confirmar al menos el 85 % de las pujas del primero. Se conciliaron los recibos de las dos salas y se ejecutó el verificador de invariantes del repositorio para la sala principal.

| Hilos | Pujas confirmadas en 90 s | TPS | Mayor p95 del POST | Cumplió |
| ---: | ---: | ---: | ---: | :---: |
| 24 | 1.154 | 12,82 | 117 ms | Sí |
| 64 | 1.925 | 21,39 | 314 ms | Sí |
| 80 | 1.327 | 14,74 | 586 ms | Sí |
| 96 | 659 | 7,32 | 1.102 ms | No |
| 128 | 336 | 3,73 | 2.390 ms | No |

Entre los niveles probados, 64 hilos alcanzaron el mayor rendimiento que cumplió los criterios, con **21,39 TPS y 1.283,33 TPM**. En la corrida completa de ese nivel se conciliaron 2.465 pujas confirmadas.

Los identificadores de corrida, en el orden de la tabla, fueron `98dc1973`, `42b91556`, `69cb54ff`, `e4d08bfd` y `e42cc319`. Revisiones del entorno de la medición: auth `b60a44b`, catalog `de28430`, auction `014c389`, wallet `af4711d`, engagement `80a1787` y load-tests `321cdb0`.
