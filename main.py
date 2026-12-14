"""TIMEBOUND — entry point.

Runs both as a normal desktop game (``python main.py``) and in the browser via
Pygbag (``pygbag .``).  The async main loop yields with ``await asyncio.sleep(0)``
every frame so the Pygbag event loop keeps running.
"""

import asyncio
import sys

import pygame

from game import audio
from game import settings as S


async def main():
    pygame.mixer.pre_init(audio.SAMPLE_RATE, -16, 1, 512)
    pygame.init()
    pygame.display.set_caption("TIMEBOUND")
    if sys.platform == "emscripten":
        # browser: render natively at 1080p; the page scales the 16:9 canvas
        window = pygame.display.set_mode((S.WEB_WIN_W, S.WEB_WIN_H))
    else:
        window = pygame.display.set_mode((S.DEFAULT_WIN_W, S.DEFAULT_WIN_H), pygame.RESIZABLE)
    audio.init()

    from game.states import Game

    game = Game(window)
    clock = pygame.time.Clock()
    running = True

    while running:
        dt = clock.tick(S.FPS) / 1000.0
        dt = min(dt, 0.1)
        game.fps = (1.0 / dt) if dt > 0 else S.FPS

        events = pygame.event.get()
        if game.handle_events(events):
            running = False
            break

        game.update(dt)
        game.render()

        await asyncio.sleep(0)

    audio.stop_hum()
    pygame.quit()


asyncio.run(main())
