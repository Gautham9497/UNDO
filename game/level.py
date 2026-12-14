"""Level: tiles, objects, simulation loop and the rewind/ghost lifecycle.

The simulation here is deterministic and never touches the display.  All
rendering happens in render.py; audio and particles are triggered as pure
side effects so they can never affect puzzle state.
"""

import math

import pygame

from game import settings as S
from game.entities import (
    Checkpoint,
    Crate,
    Door,
    ExitPortal,
    Laser,
    Lever,
    MovingPlatform,
    Player,
    PressurePlate,
    rects_overlap,
)
from game.recorder import Ghost, Recorder, Snapshot


class Level:
    def __init__(self, index, defn, audio, fx):
        self.index = index
        self.defn = defn
        self.audio = audio
        self.fx = fx
        self.name = defn.get("name", "Untitled")
        self.hint = defn.get("hint", "")
        self.players = []
        self.objects = []
        self.by_id = {}
        self.plates = []
        self.levers = []
        self.doors = []
        self.platforms = []
        self.lasers = []
        self.crates = []
        self.checkpoints = []
        self.exit = None
        self.ghosts = []
        self.ghosts_by_player = [[], []]
        self.recorders = [Recorder(), Recorder()]
        self.snapshot = None
        self.tick = 0
        self.energy = S.ENERGY_MAX
        self.state = "normal"          # "normal" | "rewind"
        self.completed = False
        self.rewind_ticks = 0
        self.rewind_progress = 0.0
        self.force_rewind = False
        self.rewinds_used = 0
        self.hazard_rects = []
        self.new_ghosts = []           # for the ghost-birth burst effect
        self.scrub = [(0.0, 0.0, 1, "idle"), (0.0, 0.0, 1, "idle")]
        self.link_color_idx = 0
        self._build()

    # ------------------------------------------------------------------ build
    def _build(self):
        d = self.defn
        self.tiles = []
        self.solid_grid = []
        self.hazard = []
        self.decor = []
        self.spawns = [None, None]

        for ty, row in enumerate(d["map"]):
            trow, srow, hrow, drow = [], [], [], []
            for tx, ch in enumerate(row):
                trow.append(ch)
                if ch == "#":
                    srow.append(True); hrow.append(False); drow.append("#")
                elif ch == "|":
                    srow.append(True); hrow.append(False); drow.append("|")
                elif ch == "^":
                    srow.append(True); hrow.append(True); drow.append("^")
                elif ch == "~":
                    srow.append(False); hrow.append(True); drow.append("~")
                elif ch in ("v", "g"):
                    srow.append(False); hrow.append(False); drow.append(ch)
                else:
                    srow.append(False); hrow.append(False); drow.append(".")
                    if ch == "1":
                        self.spawns[0] = (tx, ty)
                    elif ch == "2":
                        self.spawns[1] = (tx, ty)
            self.tiles.append(trow)
            self.solid_grid.append(srow)
            self.hazard.append(hrow)
            self.decor.append(drow)

        if self.spawns[0] is None:
            self.spawns[0] = (2, 14)
        if self.spawns[1] is None:
            self.spawns[1] = (5, 14)

        for i in (0, 1):
            tx, ty = self.spawns[i]
            x = tx * S.TILE + 2
            y = (ty + 1) * S.TILE - S.PLAYER_H
            self.players.append(Player(i, x, y))

        for spec in d.get("objects", []):
            self._add_object(spec)

        # build hazard rects from the hazard grid
        for ty in range(S.LEVEL_H_TILES):
            for tx in range(S.LEVEL_W_TILES):
                if self.hazard[ty][tx]:
                    self.hazard_rects.append(pygame.Rect(tx * S.TILE, ty * S.TILE, S.TILE, S.TILE))

        self._assign_link_colors()
        self.objects.sort(key=lambda o: o.update_order)
        self.start()

    def _rect_for(self, spec):
        kind = spec["type"]
        tx, ty = spec["tx"], spec["ty"]
        x = tx * S.TILE
        foot = (ty + 1) * S.TILE
        if kind == "plate":
            return (x, foot - 6, 16, 6)
        if kind == "lever":
            return (x + 2, foot - 16, 12, 16)
        if kind == "door":
            h = spec.get("th", 2) * S.TILE
            return (x, foot - h, 16, h)
        if kind == "platform":
            return (x, ty * S.TILE, 32, 10)
        if kind == "crate":
            return (x, ty * S.TILE, 16, 16)
        if kind == "laser_v":
            h = spec.get("th", 6) * S.TILE
            return (x + 7, foot - h, 2, h)
        if kind == "laser_h":
            w = spec.get("th", 6) * S.TILE
            return (x, ty * S.TILE + 7, w, 2)
        if kind == "checkpoint":
            return (x, foot - 16, 16, 16)
        if kind == "exit":
            return (x - 2, foot - 40, 20, 40)
        return (x, ty * S.TILE, 16, 16)

    def _add_object(self, spec):
        kind = spec["type"]
        oid = spec["id"]
        x, y, w, h = self._rect_for(spec)
        obj = None
        if kind == "plate":
            obj = PressurePlate(oid, x, y, w, h)
            self.plates.append(obj)
        elif kind == "lever":
            obj = Lever(oid, x, y, w, h)
            self.levers.append(obj)
        elif kind == "door":
            obj = Door(oid, x, y, w, h,
                       mode=spec.get("mode", "held"),
                       links=spec.get("links", []),
                       duration=spec.get("duration", 180))
            self.doors.append(obj)
        elif kind == "platform":
            obj = MovingPlatform(oid, x, y, w, h,
                                 x1=spec.get("x1", x),
                                 x2=spec.get("x2", x + 64),
                                 speed=spec.get("speed", 1.2),
                                 gate=spec.get("gate", None))
            self.platforms.append(obj)
        elif kind == "crate":
            obj = Crate(oid, x, y, w, h)
            self.crates.append(obj)
        elif kind in ("laser_v", "laser_h"):
            obj = Laser(oid, x, y, w, h, gate=spec.get("gate", None))
            self.lasers.append(obj)
        elif kind == "checkpoint":
            obj = Checkpoint(oid, x, y, w, h)
            self.checkpoints.append(obj)
        elif kind == "exit":
            obj = ExitPortal(oid, x, y, w, h)
            self.exit = obj
        if obj is not None:
            self.objects.append(obj)
            self.by_id[oid] = obj

    def _assign_link_colors(self):
        """Give each door+its links a shared colour for readable wires."""
        idx = 0
        for door in self.doors:
            color = S.LINK_COLORS[idx % len(S.LINK_COLORS)]
            door.color = color
            for lid in door.links:
                obj = self.by_id.get(lid)
                if obj is not None:
                    obj.color = color
            idx += 1
        for plat in self.platforms:
            if plat.gate and self.by_id.get(plat.gate):
                plat.color = self.by_id[plat.gate].color

    # ------------------------------------------------------------------ start
    def start(self):
        self.energy = S.ENERGY_MAX
        self.ghosts = []
        self.ghosts_by_player = [[], []]
        self.tick = 0
        self.state = "normal"
        self.rewind_ticks = 0
        self.completed = False
        self.rewinds_used = 0
        self.new_ghosts = []
        for r in self.recorders:
            r.reset()
        self.snapshot = Snapshot(self)
        for p in self.players:
            p.reset()
        for p in self.players:
            self.recorders[p.index].record(p.x, p.y, p.facing, p.anim)

    # ---------------------------------------------------------------- state io
    def capture_state(self):
        data = {}
        for obj in self.objects:
            data[obj.id] = obj.get_state()
        return data

    def restore_state(self, data):
        for obj in self.objects:
            st = data.get(obj.id)
            if st is not None:
                obj.set_state(st)

    # ------------------------------------------------------------- accessors
    def solid(self, tx, ty):
        if tx < 0 or ty < 0 or tx >= S.LEVEL_W_TILES or ty >= S.LEVEL_H_TILES:
            return True
        return self.solid_grid[ty][tx]

    def object_active(self, oid):
        obj = self.by_id.get(oid)
        if obj is None:
            return False
        if obj.kind == "plate":
            return obj.pressed
        if obj.kind == "lever":
            return obj.on
        return False

    def overlap_bodies(self, x, y, w, h):
        out = []
        for p in self.players:
            if rects_overlap(p.x, p.y, p.w, p.h, x, y, w, h):
                out.append(p)
        for g in self.ghosts:
            if rects_overlap(g.x, g.y, g.w, g.h, x, y, w, h):
                out.append(g)
        for c in self.crates:
            if rects_overlap(c.x, c.y, c.w, c.h, x, y, w, h):
                out.append(c)
        return out

    def standable_bodies(self):
        out = []
        out.extend(self.players)
        out.extend(self.ghosts)
        out.extend(self.crates)
        out.extend(self.platforms)
        return out

    def solid_object_rects(self):
        out = []
        for d in self.doors:
            if d.is_solid():
                out.append(d.rect)
        for l in self.lasers:
            if l.is_solid():
                out.append(l.rect)
        return out

    # ------------------------------------------------------------ main update
    def update(self, inp):
        if self.state == "rewind":
            self._update_rewind()
            return
        if self.completed:
            return

        self.tick += 1

        # 1. ghosts replay (positions + interact events)
        for g in self.ghosts:
            g.update(self)

        # 2. live players
        self._update_players(inp)

        # 3. interact resolution for live players
        for p in self.players:
            if p.wants_interact:
                self.player_interact(p)

        # 4. objects in a fixed order
        for obj in self.objects:
            obj.update(self)

        # 5. carry riders on moving platforms
        self._carry_riders()

        # 6. hazards
        self._check_hazards()

        # 7. record frames
        for p in self.players:
            self.recorders[p.index].record(p.x, p.y, p.facing, p.anim)

        # 8. ambient ticks that speed up as the loop timer runs low
        remaining = S.LOOP_TICKS - self.tick
        if 0 < remaining < 300:
            period = 30 if remaining > 120 else (12 if remaining > 60 else 6)
            if remaining % period == 0:
                self.audio.play("tick", 0.35)

        # 9. auto-rewind when the loop timer runs out (free)
        if self.tick >= S.LOOP_TICKS:
            self.request_rewind(force=True)

    def _update_players(self, inp):
        axes = (inp.p1_axis(), inp.p2_axis())
        jumps = (inp.p1_jump(), inp.p2_jump())
        jpressed = (inp.p1_jump_pressed(), inp.p2_jump_pressed())
        interacts = (inp.p1_interact(), inp.p2_interact())
        for i, p in enumerate(self.players):
            p.wants_interact = interacts[i]
            p.physics(self, axes[i], jpressed[i], jumps[i])

    # ---------------------------------------------------------------- rewind
    def request_rewind(self, force=False):
        if self.state != "normal":
            return
        if not force and self.energy <= 0:
            self.on_no_energy()
            return
        self.state = "rewind"
        self.rewind_ticks = S.REWIND_TICKS
        self.rewind_progress = 0.0
        self.force_rewind = force
        self.audio.play("rewind")

    def _update_rewind(self):
        self.rewind_ticks -= 1
        self.rewind_progress = 1.0 - max(0, self.rewind_ticks) / S.REWIND_TICKS
        # scrub recordings backwards for the visual
        for i in (0, 1):
            rec = self.recorders[i]
            if rec.frames:
                n = len(rec.frames)
                idx = n - 1 - int(self.rewind_progress * (n - 1))
                idx = max(0, min(n - 1, idx))
                self.scrub[i] = rec.frames[idx]
        # reverse moving platforms (pure visual, snapshot fixes state later)
        for plat in self.platforms:
            plat.reverse(plat.speed * 1.6)
        if self.rewind_ticks <= 0:
            self.finish_rewind()

    def finish_rewind(self):
        # spawn ghosts from this loop's recordings (respecting per-player cap)
        self.new_ghosts = []
        for i in (0, 1):
            rec = self.recorders[i]
            if rec.frames:
                g = Ghost(i, rec.frames, rec.events)
                self.ghosts_by_player[i].append(g)
                self.new_ghosts.append(g)
                if len(self.ghosts_by_player[i]) > S.GHOST_CAP_PER_PLAYER:
                    old = self.ghosts_by_player[i].pop(0)
                    self.on_ghost_fade(old)
        self.ghosts = [g for gl in self.ghosts_by_player for g in gl]

        # restore world to the loop-start snapshot and restart the timeline
        self.snapshot.restore(self)
        self.tick = 0
        for r in self.recorders:
            r.reset()
        for p in self.players:
            p.reset()
        for g in self.ghosts:
            g.restart()
        for p in self.players:
            self.recorders[p.index].record(p.x, p.y, p.facing, p.anim)

        if not self.force_rewind:
            self.energy -= 1
        self.rewinds_used += 1
        self.state = "normal"
        self.rewind_ticks = 0

        self.audio.play("thump")
        self.audio.play("ghost_birth")
        for g in self.new_ghosts:
            color = S.PLAYER_COLORS[g.player]
            self.fx.ghost_burst(g.x + g.w / 2, g.y + g.h / 2, color)
        self.fx.flash(0.85)

    # -------------------------------------------------------------- interact
    def player_interact(self, player):
        best = None
        best_d = S.INTERACT_RANGE
        pcx = player.x + player.w / 2
        pcy = player.y + player.h / 2
        for obj in self.levers:
            cx = obj.x + obj.w / 2
            cy = obj.y + obj.h / 2
            dd = math.hypot(cx - pcx, cy - pcy)
            if dd < best_d:
                best_d = dd
                best = obj
        if best is not None:
            player.interact_timer = 14
            best.activate(self, by_ghost=False)
            self.recorders[player.index].add_event(self.tick, best.id)

    def activate_by_ghost(self, oid):
        obj = self.by_id.get(oid)
        if obj is not None and getattr(obj, "activate", None) is not None:
            obj.activate(self, by_ghost=True)

    # -------------------------------------------------------------- collision
    def move_body(self, body):
        body.x += body.vx
        self._collide_tiles_axis(body, 0)
        self._collide_rects_axis(body, 0)
        if getattr(body, "is_player", False):
            self._push_crates(body)

        vy = body.vy
        body.y += body.vy
        grounded, _hit = self._collide_tiles_axis(body, 1)
        grounded2, _hit2 = self._collide_rects_axis(body, 1)
        grounded = grounded or grounded2
        body.on_ground = grounded
        if not grounded and vy > 0:
            body.on_ground = self._land_on_bodies(body, vy)
        return body.x, body.y

    def _collide_tiles_axis(self, body, axis):
        grounded = False
        hit_head = False
        x0 = math.floor(body.x / S.TILE)
        x1 = math.floor((body.x + body.w - 0.001) / S.TILE)
        y0 = math.floor(body.y / S.TILE)
        y1 = math.floor((body.y + body.h - 0.001) / S.TILE)
        for ty in range(y0, y1 + 1):
            for tx in range(x0, x1 + 1):
                if not self.solid(tx, ty):
                    continue
                if axis == 0:
                    if body.vx > 0:
                        body.x = tx * S.TILE - body.w - 0.001
                    elif body.vx < 0:
                        body.x = (tx + 1) * S.TILE + 0.001
                    body.vx = 0.0
                else:
                    if body.vy > 0:
                        body.y = ty * S.TILE - body.h - 0.001
                        grounded = True
                    elif body.vy < 0:
                        body.y = (ty + 1) * S.TILE + 0.001
                        hit_head = True
                    body.vy = 0.0
        return grounded, hit_head

    def _collide_rects_axis(self, body, axis):
        grounded = False
        hit_head = False
        for r in self.solid_object_rects():
            if not rects_overlap(body.x, body.y, body.w, body.h, r.x, r.y, r.w, r.h):
                continue
            if axis == 0:
                if body.vx > 0:
                    body.x = r.x - body.w - 0.001
                elif body.vx < 0:
                    body.x = r.x + r.w + 0.001
                body.vx = 0.0
            else:
                if body.vy > 0:
                    body.y = r.y - body.h - 0.001
                    grounded = True
                elif body.vy < 0:
                    body.y = r.y + r.h + 0.001
                    hit_head = True
                body.vy = 0.0
        return grounded, hit_head

    def _land_on_bodies(self, body, vy):
        prev_feet = body.y + body.h - vy
        for other in self.standable_bodies():
            if other is body:
                continue
            if body.x + body.w <= other.x or other.x + other.w <= body.x:
                continue
            if prev_feet <= other.y + 0.001 and body.y + body.h >= other.y:
                body.y = other.y - body.h - 0.001
                body.vy = 0.0
                return True
        return False

    def _push_crates(self, body):
        if abs(body.vx) < 0.001:
            return
        dirx = 1 if body.vx > 0 else -1
        for c in self.crates:
            if not rects_overlap(body.x, body.y, body.w, body.h, c.x, c.y, c.w, c.h):
                continue
            old_x = c.x
            c.x += dirx * 1.0
            if self._crate_blocked(c):
                c.x = old_x
                c.vx = 0.0
            else:
                c.vx = dirx * 1.0
            if dirx > 0:
                body.x = c.x - body.w - 0.001
            else:
                body.x = c.x + c.w + 0.001
            body.vx = 0.0

    def _crate_blocked(self, crate):
        x0 = math.floor(crate.x / S.TILE)
        x1 = math.floor((crate.x + crate.w - 0.001) / S.TILE)
        y0 = math.floor(crate.y / S.TILE)
        y1 = math.floor((crate.y + crate.h - 0.001) / S.TILE)
        for ty in range(y0, y1 + 1):
            for tx in range(x0, x1 + 1):
                if self.solid(tx, ty):
                    return True
        for r in self.solid_object_rects():
            if rects_overlap(crate.x, crate.y, crate.w, crate.h, r.x, r.y, r.w, r.h):
                return True
        for other in self.crates:
            if other is crate:
                continue
            if rects_overlap(crate.x, crate.y, crate.w, crate.h, other.x, other.y, other.w, other.h):
                return True
        return False

    def _carry_riders(self):
        for p in self.players:
            for plat in self.platforms:
                if p.x + p.w > plat.x and p.x < plat.x + plat.w:
                    feet = p.y + p.h
                    if plat.y - 2.0 <= feet <= plat.y + 2.0 and p.vy >= -1.0:
                        p.x += plat.dx
                        p.y = plat.y - p.h - 0.001
                        p.on_ground = True

    # ----------------------------------------------------------------- events
    def _check_hazards(self):
        for p in self.players:
            for r in self.hazard_rects:
                if rects_overlap(p.x, p.y, p.w, p.h, r.x, r.y, r.w, r.h):
                    self.on_hazard(p)
                    break

    def on_jump(self, player):
        self.audio.play("jump")
        self.fx.dust(player.x + player.w / 2, player.y + player.h, 4, S.PLAYER_COLORS[player.index])

    def on_land(self, player):
        self.audio.play("land")
        self.fx.dust(player.x + player.w / 2, player.y + player.h, 5, (140, 150, 170))
        player.land_timer = 6
        if player.vy >= 3.0:
            self.fx.shake(1.5)

    def on_lever_toggle(self, lever, by_ghost):
        if by_ghost:
            self.audio.play("lever_soft", 0.7)
        else:
            self.audio.play("lever")
        self.fx.motes(lever.x + lever.w / 2, lever.y + 4, 6, lever.color)

    def on_door_trigger(self, door):
        self.audio.play("door_open")
        self.fx.steam(door.x + door.w / 2, door.y + door.h, 5)

    def on_door_open(self, door):
        self.audio.play("door_open")

    def on_door_close(self, door):
        self.audio.play("door_close")

    def on_hazard(self, player):
        self.audio.play("zap")
        self.fx.shake(3.0)
        self.fx.sparks(player.x + player.w / 2, player.y + player.h / 2, 10, S.RED)
        player.respawn()

    def on_no_energy(self):
        self.audio.play("empty")
        self.fx.shake(2.5)

    def on_checkpoint(self, cp):
        if self.energy < S.ENERGY_MAX:
            self.energy = S.ENERGY_MAX
            self.audio.play("chime")
            self.fx.motes(cp.x + cp.w / 2, cp.y + cp.h / 2, 12, S.GREEN)
            self.fx.flash(0.35)

    def on_ghost_fade(self, ghost):
        self.audio.play("ghost_fade", 0.6)
        self.fx.ghost_burst(ghost.x + ghost.w / 2, ghost.y + ghost.h / 2,
                            S.PLAYER_COLORS[ghost.player])

    def on_exit(self, portal):
        if not self.completed:
            self.completed = True
            self.audio.play("portal")
            self.audio.play("complete")
            self.fx.flash(1.0)
            self.fx.motes(portal.x + portal.w / 2, portal.y + portal.h / 2, 24, S.GREEN)
