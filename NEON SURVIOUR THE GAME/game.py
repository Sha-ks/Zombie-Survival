
"""Main game controller for NEON SURVIVOR."""

import json
import random
from pathlib import Path

import pygame

from settings import *
from entities import (
    Player, Bullet, Particle, XPOrb, safe_normalize
)


UPGRADES = [
    ("Rapid Fire", "Shoot 18% faster", "rapid"),
    ("Heavy Rounds", "Deal 8 more damage", "damage"),
    ("Overclock", "Move 12% faster", "speed"),
    ("Reinforced Core", "Gain 10 max HP and restore 30 HP", "health"),
    ("Magnet Field", "Increase XP pickup range", "magnet"),
    ("Phase Dash", "Dash recharges faster", "dash"),
]


class Enemy:
    """Enemy that follows the player."""

    def __init__(self, player, elapsed):
        side = random.randrange(4)

        if side == 0:
            pos = (random.randint(0, WIDTH), -25)
        elif side == 1:
            pos = (WIDTH + 25, random.randint(60, HEIGHT))
        elif side == 2:
            pos = (random.randint(0, WIDTH), HEIGHT + 25)
        else:
            pos = (-25, random.randint(60, HEIGHT))

        self.pos = pygame.Vector2(pos)
        self.radius = 13
        self.hp = 35 + elapsed * 0.8
        self.speed = random.uniform(65, 95) + min(50, elapsed * 0.35)
        self.damage = 12
        self.color = PINK
        self.xp_value = 1

        roll = random.random()

        # Fast runners appear after 12 seconds.
        if elapsed > 12 and roll < 0.20:
            self.radius = 10
            self.hp *= 0.65
            self.speed *= 1.55
            self.color = ORANGE

        # Heavy tanks appear after 22 seconds.
        elif elapsed > 22 and roll > 0.82:
            self.radius = 21
            self.hp *= 2.8
            self.speed *= 0.58
            self.damage = 20
            self.color = PURPLE
            self.xp_value = 3

    def update(self, dt, player):
        direction = player.pos - self.pos

        if direction.length_squared() > 0:
            self.pos += safe_normalize(direction) * self.speed * dt

    def draw(self, surface):
        point = (int(self.pos.x), int(self.pos.y))
        glow = tuple(channel // 4 for channel in self.color)

        pygame.draw.circle(
            surface, glow, point, self.radius + 7
        )
        pygame.draw.circle(
            surface, self.color, point, self.radius
        )
        pygame.draw.circle(
            surface, (255, 235, 245),
            point, max(2, self.radius // 4)
        )


class Game:
    def __init__(self):
        pygame.init()

        pygame.display.set_caption(TITLE)
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()

        self.font = pygame.font.SysFont("consolas", 18)
        self.small_font = pygame.font.SysFont("consolas", 14)
        self.big_font = pygame.font.SysFont(
            "consolas", 52, bold=True
        )
        self.title_font = pygame.font.SysFont(
            "consolas", 68, bold=True
        )

        self.high_score = self.load_high_score()
        self.reset()
        self.state = "menu"

    def load_high_score(self):
        path = Path(__file__).parent / "data" / "highscore.json"

        try:
            return int(
                json.loads(path.read_text()).get("high_score", 0)
            )
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            return 0

    def save_high_score(self):
        path = Path(__file__).parent / "data" / "highscore.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"high_score": self.high_score}, indent=2)
        )

    def reset(self):
        self.player = Player()
        self.bullets = []
        self.enemies = []
        self.orbs = []
        self.particles = []

        self.elapsed = 0
        self.score = 0
        self.kills = 0
        self.spawn_timer = 0

        self.upgrade_choices = random.sample(UPGRADES, 3)
        self.state = "playing"

    def start(self):
        self.reset()

    def burst(self, pos, color, count=8):
        for _ in range(count):
            self.particles.append(
                Particle(
                    pos, color,
                    life=random.uniform(0.2, 0.55),
                    radius=random.randint(2, 4)
                )
            )

    def apply_upgrade(self, upgrade):
        kind = upgrade[2]
        player = self.player

        if kind == "rapid":
            player.fire_rate = max(
                0.075, player.fire_rate * 0.82
            )
        elif kind == "damage":
            player.damage += 8
        elif kind == "speed":
            player.speed *= 1.12
        elif kind == "health":
            player.max_hp += 10
            player.hp = min(player.max_hp, player.hp + 30)
        elif kind == "magnet":
            player.pickup_range += 45
        elif kind == "dash":
            player.dash_cooldown_max = max(
                0.45, player.dash_cooldown_max * 0.78
            )

        self.state = "playing"

    def update(self, dt):
        if self.state != "playing":
            return

        self.elapsed += dt
        self.player.update(
            dt, pygame.key.get_pressed(),
            pygame.mouse.get_pos(), self.bullets
        )

        # Gradually increase the spawn rate.
        interval = max(
            0.28, ENEMY_SPAWN_START - self.elapsed * 0.009
        )
        self.spawn_timer += dt

        if self.spawn_timer >= interval:
            self.spawn_timer = 0
            self.enemies.append(
                Enemy(self.player, self.elapsed)
            )

            if self.elapsed > 45 and random.random() < 0.25:
                self.enemies.append(
                    Enemy(self.player, self.elapsed)
                )

        for enemy in self.enemies:
            enemy.update(dt, self.player)

        for bullet in self.bullets:
            bullet.update(dt)

        for orb in self.orbs:
            orb.update(dt)

        for particle in self.particles:
            particle.update(dt)

        # Bullet collisions.
        for bullet in self.bullets[:]:
            hit_enemy = None

            for enemy in self.enemies:
                if bullet.pos.distance_to(enemy.pos) < (
                    bullet.radius + enemy.radius
                ):
                    enemy.hp -= bullet.damage
                    hit_enemy = enemy
                    self.burst(bullet.pos, CYAN, 3)
                    break

            if hit_enemy is not None:
                self.bullets.remove(bullet)

                if hit_enemy.hp <= 0:
                    self.enemies.remove(hit_enemy)
                    self.orbs.append(
                        XPOrb(hit_enemy.pos, hit_enemy.xp_value)
                    )
                    self.score += 10 * hit_enemy.xp_value
                    self.kills += 1
                    self.burst(
                        hit_enemy.pos, hit_enemy.color, 12
                    )

        # Enemy contact damage.
        for enemy in self.enemies[:]:
            distance = enemy.pos.distance_to(self.player.pos)

            if distance < enemy.radius + self.player.radius:
                if self.player.invulnerable <= 0:
                    self.player.hp -= enemy.damage
                    self.player.invulnerable = 0.65
                    self.burst(self.player.pos, RED, 10)

                # Separate the enemy from the player.
                push = safe_normalize(
                    enemy.pos - self.player.pos
                )
                enemy.pos += push * 18

                if self.player.hp <= 0:
                    self.state = "gameover"

                    if self.score > self.high_score:
                        self.high_score = self.score
                        self.save_high_score()

                    break

        if self.state != "playing":
            self.particles = [
                p for p in self.particles if p.life > 0
            ]
            return

        # Collect XP orbs. Nearby orbs move toward the player.
        for orb in self.orbs[:]:
            distance = orb.pos.distance_to(self.player.pos)

            if distance < self.player.pickup_range:
                direction = self.player.pos - orb.pos

                if distance > 0:
                    orb.pos += safe_normalize(direction) * min(
                        360 * dt, distance
                    )

            distance = orb.pos.distance_to(self.player.pos)

            if distance < self.player.radius + orb.radius + 3:
                leveled_up = self.player.add_xp(orb.value)
                self.orbs.remove(orb)
                self.burst(self.player.pos, PURPLE, 5)

                if leveled_up:
                    self.upgrade_choices = random.sample(
                        UPGRADES, 3
                    )
                    self.state = "levelup"
                    break

        self.bullets = [
            bullet for bullet in self.bullets
            if bullet.life > 0
            and -20 < bullet.pos.x < WIDTH + 20
            and -20 < bullet.pos.y < HEIGHT + 20
        ]

        self.particles = [
            particle for particle in self.particles
            if particle.life > 0
        ]

    def draw_text(self, text, font, color, center):
        image = font.render(text, True, color)
        rect = image.get_rect(center=center)
        self.screen.blit(image, rect)

    def draw_background(self):
        self.screen.fill(BG)

        for x in range(0, WIDTH, 40):
            pygame.draw.line(
                self.screen, GRID, (x, 58), (x, HEIGHT)
            )

        for y in range(58, HEIGHT, 40):
            pygame.draw.line(
                self.screen, GRID, (0, y), (WIDTH, y)
            )

        pygame.draw.rect(
            self.screen, (15, 18, 35), (0, 0, WIDTH, 58)
        )
        pygame.draw.line(
            self.screen, (45, 55, 85),
            (0, 57), (WIDTH, 57), 2
        )

    def draw_hud(self):
        player = self.player

        # Health bar.
        pygame.draw.rect(
            self.screen, (55, 25, 45),
            (18, 15, 220, 16), border_radius=6
        )

        hp_ratio = max(0, player.hp) / player.max_hp
        health_width = int(220 * hp_ratio)

        if health_width > 0:
            color = RED if hp_ratio < 0.3 else GREEN
            pygame.draw.rect(
                self.screen, color,
                (18, 15, health_width, 16), border_radius=6
            )

        self.screen.blit(
            self.small_font.render(
                f"HP {max(0, int(player.hp))}/{player.max_hp}",
                True, WHITE
            ), (22, 35)
        )

        self.screen.blit(
            self.font.render(f"LV {player.level}", True, PURPLE),
            (265, 15)
        )
        self.screen.blit(
            self.font.render(f"SCORE {self.score}", True, CYAN),
            (350, 15)
        )
        self.screen.blit(
            self.font.render(f"KILLS {self.kills}", True, WHITE),
            (500, 15)
        )

        seconds = int(self.elapsed)
        time_text = f"TIME {seconds // 60:02}:{seconds % 60:02}"

        self.screen.blit(
            self.font.render(time_text, True, WHITE), (650, 15)
        )

        # XP bar.
        xp_x = WIDTH - 238

        pygame.draw.rect(
            self.screen, (40, 30, 65),
            (xp_x, 18, 220, 12), border_radius=5
        )

        xp_width = int(220 * player.xp / player.next_xp)

        if xp_width > 0:
            pygame.draw.rect(
                self.screen, PURPLE,
                (xp_x, 18, xp_width, 12), border_radius=5
            )

        self.screen.blit(
            self.small_font.render(
                f"XP {player.xp}/{player.next_xp}", True, WHITE
            ), (xp_x, 34)
        )

        self.screen.blit(
            self.small_font.render(
                "WASD move | Mouse fire | SPACE dash | ESC pause",
                True, MUTED
            ), (18, HEIGHT - 22)
        )

    def draw_overlay(self):
        overlay = pygame.Surface(
            (WIDTH, HEIGHT), pygame.SRCALPHA
        )
        overlay.fill((4, 5, 15, 205))
        self.screen.blit(overlay, (0, 0))

    def draw(self):
        self.draw_background()

        if self.state != "menu":
            for orb in self.orbs:
                orb.draw(self.screen)

            for bullet in self.bullets:
                bullet.draw(self.screen)

            for enemy in self.enemies:
                enemy.draw(self.screen)

            for particle in self.particles:
                particle.draw(self.screen)

            self.player.draw(self.screen)
            self.draw_hud()

        if self.state == "menu":
            self.draw_overlay()
            self.draw_text(
                "NEON", self.title_font, CYAN,
                (WIDTH // 2, 190)
            )
            self.draw_text(
                "SURVIVOR", self.title_font, PURPLE,
                (WIDTH // 2, 260)
            )
            self.draw_text(
                "SURVIVE THE SWARM", self.font, WHITE,
                (WIDTH // 2, 325)
            )
            self.draw_text(
                "Press ENTER to start", self.font, GREEN,
                (WIDTH // 2, 390)
            )
            self.draw_text(
                f"BEST SCORE: {self.high_score}",
                self.font, MUTED, (WIDTH // 2, 430)
            )
            self.draw_text(
                "WASD move | Mouse fire | SPACE dash",
                self.small_font, MUTED, (WIDTH // 2, 475)
            )

        elif self.state == "paused":
            self.draw_overlay()
            self.draw_text(
                "PAUSED", self.big_font, CYAN,
                (WIDTH // 2, HEIGHT // 2 - 35)
            )
            self.draw_text(
                "ESC resume | ENTER restart | M menu",
                self.font, WHITE,
                (WIDTH // 2, HEIGHT // 2 + 25)
            )

        elif self.state == "levelup":
            self.draw_overlay()
            self.draw_text(
                "LEVEL UP!", self.big_font, PURPLE,
                (WIDTH // 2, 155)
            )
            self.draw_text(
                "Choose an upgrade: press 1, 2 or 3",
                self.font, WHITE, (WIDTH // 2, 210)
            )

            for index, upgrade in enumerate(self.upgrade_choices):
                y = 275 + index * 95
                rect = pygame.Rect(
                    WIDTH // 2 - 260, y - 30, 520, 72
                )

                pygame.draw.rect(
                    self.screen, (25, 29, 55),
                    rect, border_radius=12
                )
                pygame.draw.rect(
                    self.screen, PURPLE, rect, 2,
                    border_radius=12
                )

                self.draw_text(
                    f"{index + 1}. {upgrade[0]}",
                    self.font, CYAN, (WIDTH // 2, y - 8)
                )
                self.draw_text(
                    upgrade[1], self.small_font, WHITE,
                    (WIDTH // 2, y + 17)
                )

        elif self.state == "gameover":
            self.draw_overlay()
            self.draw_text(
                "SYSTEM FAILURE", self.big_font, RED,
                (WIDTH // 2, 235)
            )
            self.draw_text(
                f"Score: {self.score}    Kills: {self.kills}",
                self.font, WHITE, (WIDTH // 2, 310)
            )
            self.draw_text(
                f"Best score: {self.high_score}",
                self.font, CYAN, (WIDTH // 2, 350)
            )
            self.draw_text(
                "ENTER: try again | ESC: menu",
                self.font, WHITE, (WIDTH // 2, 420)
            )

        pygame.display.flip()

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            self.save_high_score()
            pygame.quit()
            raise SystemExit

        if event.type != pygame.KEYDOWN:
            return

        if self.state == "menu":
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.start()

        elif self.state == "playing":
            if event.key == pygame.K_ESCAPE:
                self.state = "paused"
            elif event.key == pygame.K_SPACE:
                self.player.dash(pygame.key.get_pressed())

        elif self.state == "paused":
            if event.key == pygame.K_ESCAPE:
                self.state = "playing"
            elif event.key == pygame.K_RETURN:
                self.start()
            elif event.key == pygame.K_m:
                self.state = "menu"

        elif self.state == "levelup":
            if event.key in (pygame.K_1, pygame.K_KP1):
                self.apply_upgrade(self.upgrade_choices[0])
            elif event.key in (pygame.K_2, pygame.K_KP2):
                self.apply_upgrade(self.upgrade_choices[1])
            elif event.key in (pygame.K_3, pygame.K_KP3):
                self.apply_upgrade(self.upgrade_choices[2])

        elif self.state == "gameover":
            if event.key == pygame.K_RETURN:
                self.start()
            elif event.key == pygame.K_ESCAPE:
                self.state = "menu"

    def run(self):
        while True:
            dt = min(self.clock.tick(FPS) / 1000, 0.033)

            for event in pygame.event.get():
                self.handle_event(event)

            self.update(dt)
            self.draw()
