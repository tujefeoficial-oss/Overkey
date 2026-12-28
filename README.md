# Overkey

Reasigna las teclas de cualquier teclado (mecánico o de membrana) en Windows.

## Qué hace la versión 0.3

- Teclado en pantalla: arrastra una tecla sobre otra para que la segunda haga
  lo mismo (↑ sobre W: W funciona como ↑), o haz clic y elige la función.
- Desactivar teclas (por ejemplo, la de Windows al jugar).
- Varios perfiles, guardados en `%APPDATA%\Overkey`.
- Macros: una tecla escribe un texto o lanza un atajo (Ctrl+C, etc.).
- Perfil automático según el juego o programa que tengas delante.
- Probador de teclas: ilumina lo que pulsas y cuenta cuántas detecta a la vez.
- Polling rate: lee la tasa nativa de tu teclado USB, la marca sola como
  máximo seguro, avisa de los riesgos y
  explica cómo cambiarla con [hidusbf](https://github.com/LordOfMice/hidusbf).
  Overkey **no** cambia la tasa por sí mismo.
- Capa Fn, tocar/mantener y alternar teclas.
- SOCD en A/D y W/S: gana la última dirección pulsada. Algunos juegos y
  torneos lo prohíben.
- Modo desarrollador (con clave) para elegir 2000, 4000 u 8000 Hz, y botón
  **Forzar máximo**, que abre hidusbf e indica el tope de la conexión.
- Inicio con Windows (activado al abrirlo; se quita con la casilla). Arranca
  minimizado y recuerda si estaba activado.
- **Modo GD:** perfil automático para Geometry Dash que bloquea la tecla
  Windows y deja las teclas de salto sin cambios.
- Atajo de emergencia: **Ctrl + Alt + F12** desactiva el programa.

## Cómo usarlo

1. Abre la pestaña **Actions** de este repositorio.
2. Entra en la ejecución más reciente con marca verde.
3. Descarga **Overkey-windows**, descomprime y abre `Overkey.exe`.
4. Elige tus teclas y pulsa **Desactivado** para activarlo.

Los cambios solo funcionan mientras Overkey está abierto.

Para ejecutarlo desde el código (Python 3.10 o superior): `python main.py`.

## Límites

- Rapid trigger, punto de actuación, funciones analógicas y luces RGB dependen
  del hardware y no están incluidos.

- En programas abiertos como administrador, ejecuta Overkey también como administrador.
- `Ctrl + Alt + Supr` y la tecla `Fn` no se pueden reasignar.
- El teclado numérico, Pausa y las teclas multimedia todavía no aparecen.
- Algunos anticheats pueden no permitir reasignadores: revisa las reglas del juego.

## Pendiente

- [ ] Macros con pausas
- [ ] Medir el polling rate real
