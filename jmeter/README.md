# Prueba de pujas con Apache JMeter

Ejecutar desde la raíz del repositorio con Docker Compose, PowerShell, Python 3 y Apache JMeter 5.6.3 con Java. El plan usa la pila local de ECILOST y crea usuarios sintéticos y dos salas por corrida.

~~~powershell
docker compose up -d --build --wait auth catalog wallet auction engagement
docker compose build runner
./jmeter/run.ps1 -Modo nominal
./jmeter/run.ps1 -Modo capacidad
~~~

Si JMeter no está en el PATH, indicar su ejecutable con `-JMeter`. Se puede indicar otro ejecutable de Python con `-Python`. Ejecutar los perfiles de forma secuencial porque comparten el estado local de preparación en `.data/`.

- Nominal: 24 hilos durante 600 s programados.
- Capacidad: niveles de 24, 64, 80, 96 y 128 hilos, con 120 s programados por nivel.

En cada iteración el plan consulta la ronda activa e intenta pujar. Cuenta como confirmación una respuesta HTTP 201 con un recibo único que coincide con la fila aceptada en PostgreSQL. Los conflictos HTTP 409 se contabilizan aparte. Los archivos generados quedan en `results/jmeter-*/`, incluido `resumen.json`. Los tokens sintéticos locales quedan en `.data/`. Git ignora ambos directorios.

[Resultados de las ejecuciones del 21 de noviembre de 2026](RESULTADOS.md).
