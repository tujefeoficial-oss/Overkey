# Overkey

Reasigna las teclas de cualquier teclado (mecánico o de membrana) en Windows.

## Qué hace la versión 0.1

- Teclado en pantalla: clic en una tecla y eliges su nueva función.
- Desactivar teclas (por ejemplo, la de Windows al jugar).
- Varios perfiles, guardados en `%APPDATA%\Overkey`.
- Atajo de emergencia: **Ctrl + Alt + F12** desactiva el programa.

## Cómo usarlo

1. Abre la pestaña **Actions** de este repositorio.
2. Entra en la ejecución más reciente con marca verde.
3. Descarga **Overkey-windows**, descomprime y abre `Overkey.exe`.
4. Elige tus teclas y pulsa **Desactivado** para activarlo.

Los cambios solo funcionan mientras Overkey está abierto.

Para ejecutarlo desde el código (Python 3.10 o superior): `python main.py`.

## Límites

- En programas abiertos como administrador, ejecuta Overkey también como administrador.
- `Ctrl + Alt + Supr` y la tecla `Fn` no se pueden reasignar.
- El teclado numérico, Pausa y las teclas multimedia todavía no aparecen.
- Algunos anticheats pueden no permitir reasignadores: revisa las reglas del juego.

## Pendiente

- [ ] Macros y capas
- [ ] Cambio de perfil según el juego
- [ ] Medidor de polling rate
- [ ] Cambio de polling rate
