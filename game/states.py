"""Game state machine and top-level orchestration.

Owns the window, the low-res canvas, the renderer, audio and the shared FX.
The fixed-timestep simulation lives in ``Level``; this class ties it to input,
rendering and screen transitions (title -> level select -> play -> win ->
credits).
"""

import pygame

from game import settings as S
from game import audio
from game import ui
from game.fx import FX
from game.input import Input, CHEAT
from game.level import Level
from game.levels_data import LEVELS
from game.render import Assets, Renderer
from game.ui import Font

STATE_TITLE = "title"
STATE_LEVELSELECT = "levelselect"
STATE_PLAYING = "playing"
STATE_PAUSED = "paused"
STATE_WIN = "win"
STATE_CREDITS = "credits"


class Game:
    def __init__(self, window):
        self.window = window
        self.win_w, self.win_h = window.get_size()
        self.windowed_size = (S.DEFAULT_WIN_W, S.DEFAULT_WIN_H)
        self.world = pygame.Surface((S.CANVAS_W, S.CANVAS_H))
        self.canvas = pygame.Surface((S.UI_W, S.UI_H))
        self.font = Font()
        self.assets = Assets()
        self.renderer = Renderer(self.assets, self.font)
        self.fx = FX()
        self.input = Input()

        self.state = STATE_TITLE
        self.level = None
        self.current_level_index = 0
        self.selected = 0
        self.unlocked = 0
        self.pause_selected = 0
        self.t = 0.0
        self.fps = 60.0
        self.total_time = 0.0
        self.total_rewinds = 0
        self.level_time = 0.0
        self.is_final = False
        self.credits_scroll = 0.0

        self.muted = False
        self.fullscreen = False
        self.debug = False
        self.hitboxes = False
        self.perf = False
        self.acc = 0.0

        # cheat-code prompt state
        self.cheat_open = False
        self.cheat_buffer = ""
        self.cheat_msg = ""
        self.cheat_msg_t = 0.0

        # cached overlay / scaling surfaces (avoid per-frame allocation)
        self._scaled = None
        self._scaled_size = None
        self._pause_shade = self._make_shade((5, 7, 16, 120), (S.UI_W, S.UI_H))
        self._win_shade = self._make_shade((6, 9, 20, 175), (S.UI_W, S.UI_H))
        self._menu_shade = self._make_shade((6, 9, 20, 150), (S.CANVAS_W, S.CANVAS_H))
        self._flash = pygame.Surface((S.UI_W, S.UI_H), pygame.SRCALPHA)
        self._flash.fill((255, 255, 255, 255))

        audio.start_hum()

    @staticmethod
    def _make_shade(rgba, size):
        s = pygame.Surface(size, pygame.SRCALPHA)
        s.fill(rgba)
        return s

    # --------------------------------------------------------------- events
    def handle_events(self, events):
        self.input.update(events)
        for e in events:
            if e.type == pygame.QUIT:
                return True
            if e.type == pygame.VIDEORESIZE and not self.fullscreen:
                self.windowed_size = (e.w, e.h)
                self.win_w, self.win_h = e.w, e.h
            if e.type in (pygame.WINDOWFOCUSLOST, pygame.WINDOWLEAVE):
                # avoid stuck keys when focus leaves the window
                self.input.down.clear()
        return False

    # -------------------------------------------------------------- updates
    def update(self, dt):
        self.t += dt
        self.fx.update(dt)
        inp = self.input

        if inp.mute():
            self.muted = audio.toggle_mute()
        if inp.fullscreen():
            self.toggle_fullscreen()

        if self.cheat_msg_t > 0:
            self.cheat_msg_t = max(0.0, self.cheat_msg_t - dt)

        # cheat-code prompt (available on the title and level-select screens):
        # press "." and type "unlock" then Enter to unlock every level.
        if self.state in (STATE_TITLE, STATE_LEVELSELECT):
            if self.cheat_open:
                self._update_cheat()
                return
            if inp.was_pressed(CHEAT):
                self.cheat_open = True
                self.cheat_buffer = ""
                audio.play("ui")
                return

        if self.state == STATE_TITLE:
            if inp.menu_confirm():
                audio.play("ui")
                self.state = STATE_LEVELSELECT
                self.selected = 0
        elif self.state == STATE_LEVELSELECT:
            if inp.menu_up():
                self.selected = max(0, self.selected - 1)
                audio.play("ui")
            elif inp.menu_down():
                self.selected = min(self.unlocked, self.selected + 1)
                audio.play("ui")
            elif inp.menu_confirm():
                if self.selected <= self.unlocked:
                    audio.play("ui")
                    self.start_level(self.selected)
        elif self.state == STATE_PLAYING:
            self._update_playing(dt)
        elif self.state == STATE_PAUSED:
            self._update_paused()
        elif self.state == STATE_WIN:
            if inp.menu_confirm():
                audio.play("ui")
                if self.is_final:
                    self.state = STATE_CREDITS
                    self.credits_scroll = 0.0
                else:
                    self.state = STATE_LEVELSELECT
                    self.selected = self.unlocked
        elif self.state == STATE_CREDITS:
            self.credits_scroll += dt * 30.0
            if inp.menu_confirm():
                audio.play("ui_back")
                self.state = STATE_TITLE

    def _update_playing(self, dt):
        self.level_time += dt
        inp = self.input
        if inp.pause():
            audio.play("ui_back")
            self.state = STATE_PAUSED
            self.pause_selected = 0
            return
        if inp.restart():
            self.start_level(self.current_level_index)
            return
        if inp.debug():
            self.debug = not self.debug
        if inp.hitbox():
            self.hitboxes = not self.hitboxes
        if inp.perf():
            self.perf = not self.perf
        if inp.rewind():
            self.level.request_rewind()

        # fixed-timestep accumulator (60 updates / sec)
        self.acc += dt
        steps = 0
        while self.acc >= S.FIXED_DT and steps < 4:
            self.level.update(inp)
            inp.clear_edges()
            self.acc -= S.FIXED_DT
            steps += 1
        if self.acc >= S.FIXED_DT:
            self.acc = 0.0

        if self.level.completed:
            self.total_time += self.level_time
            self.total_rewinds += self.level.rewinds_used
            self.is_final = self.current_level_index >= len(LEVELS) - 1
            if not self.is_final:
                self.unlocked = max(self.unlocked, self.current_level_index + 1)
            self.state = STATE_WIN

    def _update_paused(self):
        inp = self.input
        if inp.pause():
            audio.play("ui_back")
            self.state = STATE_PLAYING
            return
        if inp.menu_up():
            self.pause_selected = (self.pause_selected - 1) % 4
            audio.play("ui")
        elif inp.menu_down():
            self.pause_selected = (self.pause_selected + 1) % 4
            audio.play("ui")
        elif inp.menu_confirm():
            audio.play("ui")
            if self.pause_selected == 0:
                self.state = STATE_PLAYING
            elif self.pause_selected == 1:
                self.start_level(self.current_level_index)
            elif self.pause_selected == 2:
                self.state = STATE_LEVELSELECT
                self.selected = self.unlocked
            elif self.pause_selected == 3:
                self.state = STATE_TITLE

    # ------------------------------------------------------------ cheat codes
    def _update_cheat(self):
        inp = self.input
        if inp.was_pressed(pygame.K_ESCAPE):
            self.cheat_open = False
            self.cheat_buffer = ""
            audio.play("ui_back")
            return
        for ch in inp.typed:
            if ch.isprintable() and len(self.cheat_buffer) < 24:
                self.cheat_buffer += ch
        if inp.was_pressed(pygame.K_BACKSPACE):
            self.cheat_buffer = self.cheat_buffer[:-1]
        if inp.was_pressed(pygame.K_RETURN):
            self._submit_cheat()

    def _submit_cheat(self):
        code = self.cheat_buffer.strip().lower()
        self.cheat_open = False
        self.cheat_buffer = ""
        if code == "unlock":
            self.unlocked = len(LEVELS) - 1
            self.cheat_msg = "ALL LEVELS UNLOCKED"
            self.cheat_msg_t = 3.0
            audio.play("complete")
        else:
            self.cheat_msg = "INVALID CODE"
            self.cheat_msg_t = 1.6
            audio.play("ui_back")

    # ------------------------------------------------------------ transitions
    def start_level(self, index):
        self.current_level_index = index
        self.level = Level(index, LEVELS[index], audio, self.fx)
        self.level_time = 0.0
        self.is_final = False
        self.state = STATE_PLAYING

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        try:
            if self.fullscreen:
                self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            else:
                self.window = pygame.display.set_mode(self.windowed_size, pygame.RESIZABLE)
            self.win_w, self.win_h = self.window.get_size()
        except Exception:
            self.fullscreen = not self.fullscreen

    # -------------------------------------------------------------- rendering
    def render(self):
        world = self.world
        ui_canvas = self.canvas
        if self.state in (STATE_TITLE, STATE_LEVELSELECT, STATE_CREDITS):
            self._render_menu_bg(world)
            pygame.transform.scale(world, (S.UI_W, S.UI_H), ui_canvas)
            if self.state == STATE_TITLE:
                self._draw_title_mascots(ui_canvas)
                ui.draw_title(ui_canvas, self.font, self.t)
                ui.draw_cheat(ui_canvas, self.font, self.cheat_open, self.cheat_buffer,
                              self.cheat_msg, self.cheat_msg_t, self.t)
            elif self.state == STATE_LEVELSELECT:
                ui.draw_level_select(ui_canvas, self.font, LEVELS, self.unlocked, self.selected, self.t)
                ui.draw_cheat(ui_canvas, self.font, self.cheat_open, self.cheat_buffer,
                              self.cheat_msg, self.cheat_msg_t, self.t)
            else:
                ui.draw_credits(ui_canvas, self.font, self.t, self.credits_scroll)
        else:
            # playing / paused / win all render the live world
            self._render_world(world)
            pygame.transform.scale(world, (S.UI_W, S.UI_H), ui_canvas)
            ui.draw_hud(ui_canvas, self.font, self, self.level, self.t)
            if self.state == STATE_PAUSED:
                ui_canvas.blit(self._pause_shade, (0, 0))
                ui.draw_pause(ui_canvas, self.font, self.pause_selected, self.t)
            elif self.state == STATE_WIN:
                ui_canvas.blit(self._win_shade, (0, 0))
                ui.draw_win(ui_canvas, self.font, self.level.name, self.total_time,
                            self.total_rewinds, self.is_final, self.t)
            if self.debug:
                ui.draw_debug(ui_canvas, self.font, self, self.level, self.fps)

        self._present(ui_canvas)

    def _render_menu_bg(self, canvas):
        self.renderer.draw_background(canvas, self.t, S.BG_MID)
        canvas.blit(self._menu_shade, (0, 0))
        self.renderer.apply_post(canvas, self.t, 0.0, 0.0)

    def _draw_title_mascots(self, canvas):
        spr1 = self.assets.chars.get(("p1", "idle", 0, 1))
        spr2 = self.assets.chars.get(("p2", "idle", 0, -1))
        g1 = self.assets.chars.get(("g1", "idle", 0, 1))
        g2 = self.assets.chars.get(("g2", "idle", 0, -1))
        # mascots are placed in 960x540 design space, drawn at native UI scale
        k = S.UI_K
        cx = S.UI_DESIGN_W // 2
        size = (int(32 * k), int(48 * k))
        if spr1:
            canvas.blit(pygame.transform.scale(spr1, size), (int((cx - 160) * k), int(405 * k)))
        if spr2:
            canvas.blit(pygame.transform.scale(spr2, size), (int((cx + 128) * k), int(405 * k)))
        if g1:
            canvas.blit(pygame.transform.scale(g1, size), (int((cx - 240) * k), int(425 * k)))
        if g2:
            canvas.blit(pygame.transform.scale(g2, size), (int((cx + 208) * k), int(425 * k)))

    def _render_world(self, canvas):
        level = self.level
        t = self.t
        accent = level.defn.get("accent", S.BG_MID)
        self.renderer.draw_background(canvas, t, accent)
        self.renderer.draw_tiles(canvas, level, t)
        self.renderer.draw_objects(canvas, level, t)
        self.renderer.apply_lighting(canvas, level, t)
        # readable layer: link wires, characters and particles stay crisp on
        # top of the dimmed scene so they always pop against the dark lab
        self.renderer.draw_wires(canvas, level)
        self.renderer.draw_ghosts(canvas, level, t)
        self.renderer.draw_players(canvas, level, t)
        self.renderer.draw_particles(canvas, self.fx)
        rewind_t = level.rewind_progress if level.state == "rewind" else 0.0
        scanline_boost = 1.0 if level.state == "rewind" else 0.0
        self.renderer.apply_post(canvas, t, rewind_t, scanline_boost)

    def _present(self, canvas):
        # global white flash (rewind reset / level complete)
        if self.fx.camera.flash_alpha > 0.01:
            self._flash.set_alpha(int(self.fx.camera.flash_alpha * 255))
            canvas.blit(self._flash, (0, 0))

        w, h = self.window.get_size()
        if (w, h) == (S.UI_W, S.UI_H):
            # native resolution (browser canvas, fullscreen 1080p): 1:1 blit
            self.window.blit(canvas, (0, 0))
            pygame.display.flip()
            return

        scale = min(w / S.UI_W, h / S.UI_H)
        sw = max(1, int(round(S.UI_W * scale)))
        sh = max(1, int(round(S.UI_H * scale)))
        if self._scaled is None or self._scaled_size != (sw, sh):
            self._scaled = pygame.Surface((sw, sh)).convert()
            self._scaled_size = (sw, sh)
        if sw <= S.UI_W and sh <= S.UI_H:
            # downscale: smooth gives crisp, readable text at 720p etc.
            pygame.transform.smoothscale(canvas, (sw, sh), self._scaled)
        else:
            # upscale (bigger fullscreen): keep pixel art sharp
            pygame.transform.scale(canvas, (sw, sh), self._scaled)
        self.window.fill((0, 0, 0))
        self.window.blit(self._scaled, ((w - sw) // 2, (h - sh) // 2))
        pygame.display.flip()
