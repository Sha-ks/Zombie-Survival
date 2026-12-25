
"""Player, projectile, XP and particle classes."""

import math
import random
import pygame

from settings import *


def safe_normalize(vector):
    """Normalize a vector without dividing by zero."""
    if vector.length_squared() == 0:
        return pygame.Vector2()
    return vector.normalize()


class Particle:
    def __init__(self, pos, color, life=0.4, radius=3):
        self.pos = pygame.Vector2(pos)

        angle = random.uniform(0, math.tau)
        speed = random.uniform(40, 220)

        self.vel = pygame.Vector2(
            math.cos(angle), math.sin(angle)
        ) * speed

        self.life = life
        self.max_life = life
        self.radius = radius
        self.color = color

    def update(self, dt):
        self.life -= dt
        self.pos += self.vel * dt
        self.vel *= max(0, 1 - 2.5 * dt)

    def draw(self, surface):
        if self.life <= 0:
            return

        ratio = max(0, self.life / self.max_life)
        radius = max(1, int(self.radius * ratio))

        pygame.draw.circle(
            surface, self.color,
            (int(self.pos.x), int(self.pos.y)), radius
        )


class Bullet:
    def __init__(self, pos, direction, damage=20):
        self.pos = pygame.Vector2(pos)
        self.vel = safe_normalize(direction) * BULLET_SPEED
        self.damage = damage
        self.radius = 5
        self.life = 1.5

    def update(self, dt):
        self.pos += self.vel * dt
        self.life -= dt

    def draw(self, surface):
        point = (int(self.pos.x), int(self.pos.y))

        pygame.draw.circle(
            surface, (20, 80, 100), point, self.radius + 4
        )
        pygame.draw.circle(
            surface, CYAN, point, self.radius
        )


class XPOrb:
    def __init__(self, pos, value=1):
        self.pos = pygame.Vector2(pos)
        self.value = value
        self.radius = 7
        self.phase = random.random() * math.tau

    def update(self, dt):
        self.phase += dt * 4

    def draw(self, surface):
        radius = self.radius + int(
            (math.sin(self.phase) + 1) * 1.5
        )
        point = (int(self.pos.x), int(self.pos.y))

        pygame.draw.circle(
            surface, (70, 35, 115), point, radius + 4
        )
        pygame.draw.circle(
            surface, PURPLE, point, radius
        )
        pygame.draw.circle(
            surface, (235, 210, 255),
            point, max(2, radius // 3)
        )


class Player:
    def __init__(self):
        self.pos = pygame.Vector2(WIDTH / 2, HEIGHT / 2)
        self.radius = PLAYER_RADIUS
        self.speed = PLAYER_SPEED

        self.max_hp = PLAYER_MAX_HP
        self.hp = self.max_hp
        self.damage = 20
        self.fire_rate = 0.25

        self.pickup_range = 95
        self.xp = 0
        self.level = 1
        self.next_xp = 6

        self.shoot_timer = 0
        self.dash_timer = 0
        self.dash_duration = 0.15
        self.dash_cooldown = 0
        self.dash_cooldown_max = 1.2
        self.invulnerable = 0

        self.dash_dir = pygame.Vector2(1, 0)

    def update(self, dt, keys, mouse_pos, bullets):
        move = pygame.Vector2(
            int(keys[pygame.K_d] or keys[pygame.K_RIGHT])
            - int(keys[pygame.K_a] or keys[pygame.K_LEFT]),

            int(keys[pygame.K_s] or keys[pygame.K_DOWN])
            - int(keys[pygame.K_w] or keys[pygame.K_UP])
        )

        if move.length_squared() > 0:
            move = move.normalize()

        if self.dash_timer > 0:
            self.pos += self.dash_dir * self.speed * 3.8 * dt
            self.dash_timer = max(0, self.dash_timer - dt)
        else:
            self.pos += move * self.speed * dt

        # Keep the player inside the arena.
        self.pos.x = max(
            self.radius, min(WIDTH - self.radius, self.pos.x)
        )
        self.pos.y = max(
            58 + self.radius,
            min(HEIGHT - self.radius, self.pos.y)
        )

        self.shoot_timer -= dt
        self.dash_cooldown = max(
            0, self.dash_cooldown - dt
        )
        self.invulnerable = max(
            0, self.invulnerable - dt
        )

        # Hold the left mouse button to shoot.
        mouse = pygame.Vector2(mouse_pos)
        direction = mouse - self.pos

        if (
            pygame.mouse.get_pressed()[0]
            and self.shoot_timer <= 0
            and direction.length_squared() > 0
        ):
            shot_direction = safe_normalize(direction)

            bullets.append(
                Bullet(
                    self.pos + shot_direction * (self.radius + 7),
                    shot_direction,
                    self.damage
                )
            )
            self.shoot_timer = self.fire_rate

    def dash(self, keys):
        if self.dash_cooldown > 0:
            return

        move = pygame.Vector2(
            int(keys[pygame.K_d] or keys[pygame.K_RIGHT])
            - int(keys[pygame.K_a] or keys[pygame.K_LEFT]),

            int(keys[pygame.K_s] or keys[pygame.K_DOWN])
            - int(keys[pygame.K_w] or keys[pygame.K_UP])
        )

        if move.length_squared() == 0:
            move = pygame.Vector2(
                pygame.mouse.get_pos()
            ) - self.pos

        if move.length_squared() > 0:
            self.dash_dir = move.normalize()

        self.dash_timer = self.dash_duration
        self.dash_cooldown = self.dash_cooldown_max
        self.invulnerable = max(
            self.invulnerable, self.dash_duration
        )

    def add_xp(self, amount):
        self.xp += amount

        if self.xp >= self.next_xp:
            self.xp -= self.next_xp
            self.level += 1
            self.next_xp = int(self.next_xp * 1.35) + 2
            return True

        return False

    def draw(self, surface):
        point = (int(self.pos.x), int(self.pos.y))

        # Flash while temporarily invulnerable.
        if (
            self.invulnerable <= 0
            or int(self.invulnerable * 20) % 2 == 0
        ):
            pygame.draw.circle(
                surface, (20, 65, 90),
                point, self.radius + 8
            )
            pygame.draw.circle(
                surface, CYAN, point, self.radius
            )
            pygame.draw.circle(
                surface, WHITE, point, 6
            )

            direction = (
                pygame.Vector2(pygame.mouse.get_pos())
                - self.pos
            )

            if direction.length_squared() > 0:
                tip = (
                    self.pos
                    + safe_normalize(direction) * (self.radius + 10)
                )
                pygame.draw.line(
                    surface, WHITE, point,
                    (int(tip.x), int(tip.y)), 3
                )
