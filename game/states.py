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
from game.input import Input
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

        audio.start_hum()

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
            elif self.state == STATE_LEVELSELECT:
                ui.draw_level_select(ui_canvas, self.font, LEVELS, self.unlocked, self.selected, self.t)
            else:
                ui.draw_credits(ui_canvas, self.font, self.t, self.credits_scroll)
        else:
            # playing / paused / win all render the live world
            self._render_world(world)
            pygame.transform.scale(world, (S.UI_W, S.UI_H), ui_canvas)
            ui.draw_hud(ui_canvas, self.font, self, self.level, self.t)
            if self.state == STATE_PAUSED:
                shade = pygame.Surface((S.UI_W, S.UI_H), pygame.SRCALPHA)
                shade.fill((5, 7, 16, 120))
                ui_canvas.blit(shade, (0, 0))
                ui.draw_pause(ui_canvas, self.font, self.pause_selected, self.t)
            elif self.state == STATE_WIN:
                shade = pygame.Surface((S.UI_W, S.UI_H), pygame.SRCALPHA)
                shade.fill((6, 9, 20, 175))
                ui_canvas.blit(shade, (0, 0))
                ui.draw_win(ui_canvas, self.font, self.level.name, self.total_time,
                            self.total_rewinds, self.is_final, self.t)
            if self.debug:
                ui.draw_debug(ui_canvas, self.font, self, self.level, self.fps)

        self._present(ui_canvas)

    def _render_menu_bg(self, canvas):
        self.renderer.draw_background(canvas, self.t, S.BG_MID)
        shade = pygame.Surface((S.CANVAS_W, S.CANVAS_H), pygame.SRCALPHA)
        shade.fill((6, 9, 20, 150))
        canvas.blit(shade, (0, 0))
        self.renderer.apply_post(canvas, self.t, 0.0, 0.0)

    def _draw_title_mascots(self, canvas):
        spr1 = self.assets.chars.get(("p1", "idle", 0, 1))
        spr2 = self.assets.chars.get(("p2", "idle", 0, -1))
        g1 = self.assets.chars.get(("g1", "idle", 0, 1))
        g2 = self.assets.chars.get(("g2", "idle", 0, -1))
        cx = S.UI_W // 2
        if spr1:
            canvas.blit(pygame.transform.scale(spr1, (32, 48)), (cx - 160, 405))
        if spr2:
            canvas.blit(pygame.transform.scale(spr2, (32, 48)), (cx + 128, 405))
        if g1:
            canvas.blit(pygame.transform.scale(g1, (32, 48)), (cx - 240, 425))
        if g2:
            canvas.blit(pygame.transform.scale(g2, (32, 48)), (cx + 208, 425))

    def _render_world(self, canvas):
        level = self.level
        t = self.t
        accent = level.defn.get("accent", S.BG_MID)
        self.renderer.draw_background(canvas, t, accent)
        self.renderer.draw_tiles(canvas, level, t)
        self.renderer.draw_wires(canvas, level)
        self.renderer.draw_objects(canvas, level, t)
        self.renderer.draw_ghosts(canvas, level, t)
        self.renderer.draw_players(canvas, level, t)
        self.renderer.draw_particles(canvas, self.fx)
        self.renderer.apply_lighting(canvas, level, t)
        rewind_t = level.rewind_progress if level.state == "rewind" else 0.0
        scanline_boost = 1.0 if level.state == "rewind" else 0.0
        self.renderer.apply_post(canvas, t, rewind_t, scanline_boost)

    def _present(self, canvas):
        # global white flash (rewind reset / level complete)
        if self.fx.camera.flash_alpha > 0.01:
            fl = pygame.Surface((S.UI_W, S.UI_H), pygame.SRCALPHA)
            fl.fill((255, 255, 255, int(self.fx.camera.flash_alpha * 255)))
            canvas.blit(fl, (0, 0))

        w, h = self.window.get_size()
        scale = min(w / S.UI_W, h / S.UI_H)
        sw = max(1, int(S.UI_W * scale))
        sh = max(1, int(S.UI_H * scale))
        scaled = pygame.transform.scale(canvas, (sw, sh))
        self.window.fill((0, 0, 0))
        self.window.blit(scaled, ((w - sw) // 2, (h - sh) // 2))
        pygame.display.flip()
