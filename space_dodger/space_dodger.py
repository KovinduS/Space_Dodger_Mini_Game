# =============================================================================
# SPACE DODGER - A Pygame Mini PC Game
# =============================================================================
# HOW TO RUN:
#   1. Make sure Python is installed (https://www.python.org/)
#   2. Install Pygame if not already installed:
#          pip install pygame
#   3. Run this file:
#          python space_dodger.py
# =============================================================================
# CONTROLS:
#   LEFT / RIGHT Arrow Keys  — Move the spaceship
#   SPACE                    — Shoot laser
#   R                        — Restart after Game Over
#   ESC                      — Quit the game
# =============================================================================
# FEATURES:
#   - Endless survival gameplay with increasing difficulty
#   - Shoot asteroids with lasers for bonus points
#   - Shield power-up (blue gem) — temporary invincibility
#   - Score multiplier power-up (golden star) — 2x points for 5 seconds
#   - High score saved to local file (highscore.txt)
#   - Particle explosion effects
#   - Starfield scrolling background
# =============================================================================

import pygame
import random
import sys
import os
import math

# ---------------------------------------------------------------------------
# INITIALISATION
# ---------------------------------------------------------------------------
pygame.init()
pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)

# Screen dimensions
SCREEN_W, SCREEN_H = 900, 650
screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
pygame.display.set_caption("🚀 Space Dodger")

clock = pygame.time.Clock()
FPS = 60

# ---------------------------------------------------------------------------
# COLOUR PALETTE
# ---------------------------------------------------------------------------
BLACK      = (0,   0,   0)
WHITE      = (255, 255, 255)
DARK_SPACE = (5,   5,   20)
NEON_CYAN  = (0,   240, 255)
NEON_PINK  = (255, 0,   150)
NEON_GREEN = (57,  255, 20)
ORANGE     = (255, 140, 0)
YELLOW     = (255, 220, 0)
RED        = (220, 30,  30)
BLUE       = (30,  100, 255)
PURPLE     = (150, 50,  255)
GREY       = (120, 120, 120)
GOLD       = (255, 200, 0)
SILVER     = (192, 192, 192)

# ---------------------------------------------------------------------------
# FONTS
# ---------------------------------------------------------------------------
font_tiny   = pygame.font.SysFont("consolas", 14, bold=True)
font_small  = pygame.font.SysFont("consolas", 20, bold=True)
font_medium = pygame.font.SysFont("consolas", 32, bold=True)
font_large  = pygame.font.SysFont("consolas", 56, bold=True)
font_xl     = pygame.font.SysFont("consolas", 72, bold=True)

# ---------------------------------------------------------------------------
# SOUND GENERATION (pure synthesised, no external files needed)
# Works with numpy if available; silently falls back if not.
# ---------------------------------------------------------------------------
def _make_sound_safe(freq, dur_ms, vol=0.3):
    """Generate a stereo sine-wave Sound. Falls back to silence on failure."""
    try:
        import array as _arr
        sr  = 22050
        n   = int(sr * dur_ms / 1000)
        # Build mono samples using stdlib math — no numpy required
        mono = _arr.array("h", [
            int(math.sin(2 * math.pi * freq * i / sr)
                * max(0.0, 1.0 - i / n)  # linear fade-out
                * 32767 * vol)
            for i in range(n)
        ])
        # Duplicate to stereo (L, R interleaved)
        stereo = _arr.array("h", [v for v in mono for _ in range(2)])
        # Try numpy path first (pygame.sndarray needs 2-D array natively)
        try:
            import numpy as np
            arr = np.array(stereo, dtype=np.int16).reshape(-1, 2)
            return pygame.sndarray.make_sound(arr)
        except ImportError:
            pass
        # Fallback: try passing the flat stereo array directly
        return pygame.sndarray.make_sound(stereo)
    except Exception:
        return None   # Silently play nothing if sound init fails

snd_shoot    = _make_sound_safe(880,  60,  0.25)
snd_explode  = _make_sound_safe(120,  200, 0.35)
snd_powerup  = _make_sound_safe(1046, 120, 0.30)
snd_gameover = _make_sound_safe(220,  500, 0.40)

def play(snd):
    if snd:
        snd.play()

# ---------------------------------------------------------------------------
# HIGH SCORE FILE
# ---------------------------------------------------------------------------
HS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "highscore.txt")

def load_high_score():
    try:
        with open(HS_FILE, "r") as f:
            return int(f.read().strip())
    except Exception:
        return 0

def save_high_score(score):
    try:
        with open(HS_FILE, "w") as f:
            f.write(str(score))
    except Exception:
        pass

# ---------------------------------------------------------------------------
# HELPER — draw text with optional shadow / glow
# ---------------------------------------------------------------------------
def draw_text(surf, text, font, color, x, y, center=True, shadow=True, shadow_color=BLACK):
    if shadow:
        sh = font.render(text, True, shadow_color)
        sr = sh.get_rect()
        if center:
            sr.center = (x + 2, y + 2)
        else:
            sr.topleft = (x + 2, y + 2)
        surf.blit(sh, sr)
    img = font.render(text, True, color)
    r   = img.get_rect()
    if center:
        r.center = (x, y)
    else:
        r.topleft = (x, y)
    surf.blit(img, r)

# ---------------------------------------------------------------------------
# PARTICLE SYSTEM
# ---------------------------------------------------------------------------
class Particle:
    def __init__(self, x, y, color):
        angle  = random.uniform(0, 2 * math.pi)
        speed  = random.uniform(1.5, 6)
        self.x = x
        self.y = y
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed
        self.color   = color
        self.life    = random.randint(20, 45)
        self.max_life = self.life
        self.radius  = random.randint(2, 5)

    def update(self):
        self.x   += self.vx
        self.y   += self.vy
        self.vy  += 0.1   # gentle gravity
        self.life -= 1

    def draw(self, surf):
        alpha  = int(255 * self.life / self.max_life)
        radius = max(1, int(self.radius * self.life / self.max_life))
        color  = (*self.color[:3], alpha)
        # Draw on a temporary surface for alpha support
        tmp = pygame.Surface((radius * 2 + 2, radius * 2 + 2), pygame.SRCALPHA)
        pygame.draw.circle(tmp, color, (radius + 1, radius + 1), radius)
        surf.blit(tmp, (int(self.x) - radius - 1, int(self.y) - radius - 1))

    @property
    def dead(self):
        return self.life <= 0

def spawn_explosion(particles, x, y, color, count=18):
    for _ in range(count):
        particles.append(Particle(x, y, color))

# ---------------------------------------------------------------------------
# STARFIELD BACKGROUND
# ---------------------------------------------------------------------------
class Star:
    def __init__(self, speed_mult=1.0):
        self.reset(speed_mult)
        self.y = random.randint(0, SCREEN_H)  # initial random position

    def reset(self, speed_mult=1.0):
        self.x      = random.randint(0, SCREEN_W)
        self.y      = -5
        self.speed  = random.uniform(0.4, 2.5) * speed_mult
        self.size   = random.randint(1, 3)
        brightness  = random.randint(100, 255)
        self.color  = (brightness, brightness, brightness)

    def update(self, speed_mult=1.0):
        self.y += self.speed * speed_mult
        if self.y > SCREEN_H:
            self.reset(speed_mult)

    def draw(self, surf):
        pygame.draw.circle(surf, self.color, (int(self.x), int(self.y)), self.size)

# ---------------------------------------------------------------------------
# PLAYER SPACESHIP
# ---------------------------------------------------------------------------
class Player:
    WIDTH  = 50
    HEIGHT = 54
    SPEED  = 6

    def __init__(self):
        self.x = SCREEN_W // 2
        self.y = SCREEN_H - 80
        self.rect         = pygame.Rect(0, 0, self.WIDTH - 10, self.HEIGHT - 10)
        self.shield       = False
        self.shield_timer = 0
        self.multiplier   = 1
        self.mult_timer   = 0
        self.invuln_timer = 0   # brief invincibility after hit (future use)
        self.laser_cooldown = 0
        self.angle        = 0   # for thruster animation
        self.thruster_phase = 0

    @property
    def center(self):
        return (self.x, self.y)

    def update(self, keys):
        # Movement
        if keys[pygame.K_LEFT]:
            self.x -= self.SPEED
        if keys[pygame.K_RIGHT]:
            self.x += self.SPEED
        # Clamp within screen
        half = self.WIDTH // 2
        self.x = max(half, min(SCREEN_W - half, self.x))

        # Update timers
        if self.shield_timer > 0:
            self.shield_timer -= 1
            if self.shield_timer == 0:
                self.shield = False
        if self.mult_timer > 0:
            self.mult_timer -= 1
            if self.mult_timer == 0:
                self.multiplier = 1
        if self.laser_cooldown > 0:
            self.laser_cooldown -= 1

        self.thruster_phase += 0.25
        self.rect.center = (self.x, self.y)

    def draw(self, surf):
        x, y = self.x, self.y

        # --- Thruster flame ---
        flame_h = int(10 + 6 * math.sin(self.thruster_phase))
        flame_w = 10
        flame_pts = [
            (x - flame_w // 2, y + 24),
            (x + flame_w // 2, y + 24),
            (x,                y + 24 + flame_h),
        ]
        pygame.draw.polygon(surf, ORANGE, flame_pts)
        pygame.draw.polygon(surf, YELLOW, [
            (x - 4, y + 24),
            (x + 4, y + 24),
            (x,     y + 24 + flame_h // 2),
        ])

        # --- Spaceship body ---
        # Main hull (elongated hexagon)
        hull = [
            (x,          y - 26),   # nose
            (x + 18,     y - 5),    # right shoulder
            (x + 22,     y + 18),   # right tail
            (x,          y + 24),   # tail centre
            (x - 22,     y + 18),   # left tail
            (x - 18,     y - 5),    # left shoulder
        ]
        pygame.draw.polygon(surf, NEON_CYAN, hull)
        pygame.draw.polygon(surf, WHITE, hull, 2)

        # Cockpit (dark oval)
        pygame.draw.ellipse(surf, (20, 20, 60), (x - 9, y - 18, 18, 22))
        pygame.draw.ellipse(surf, NEON_CYAN,    (x - 9, y - 18, 18, 22), 2)

        # Wing accents
        wing_l = [(x - 22, y + 18), (x - 36, y + 28), (x - 18, y - 5)]
        wing_r = [(x + 22, y + 18), (x + 36, y + 28), (x + 18, y - 5)]
        pygame.draw.polygon(surf, NEON_PINK, wing_l)
        pygame.draw.polygon(surf, WHITE,    wing_l, 2)
        pygame.draw.polygon(surf, NEON_PINK, wing_r)
        pygame.draw.polygon(surf, WHITE,    wing_r, 2)

        # --- Shield bubble ---
        if self.shield:
            pulse = int(180 + 60 * math.sin(self.thruster_phase * 2))
            s_surf = pygame.Surface((100, 100), pygame.SRCALPHA)
            pygame.draw.circle(s_surf, (0, 180, 255, pulse // 4), (50, 50), 46)
            pygame.draw.circle(s_surf, (0, 220, 255, pulse),       (50, 50), 46, 2)
            surf.blit(s_surf, (x - 50, y - 50))

        # --- Multiplier badge ---
        if self.multiplier > 1:
            draw_text(surf, f"x{self.multiplier}", font_small, GOLD, x, y - 50)

    def shoot(self):
        if self.laser_cooldown == 0:
            self.laser_cooldown = 15
            play(snd_shoot)
            return Laser(self.x, self.y - 28)
        return None

    def activate_shield(self, duration=300):
        self.shield       = True
        self.shield_timer = duration

    def activate_multiplier(self, mult=2, duration=300):
        self.multiplier = mult
        self.mult_timer = duration


# ---------------------------------------------------------------------------
# LASER
# ---------------------------------------------------------------------------
class Laser:
    WIDTH  = 5
    HEIGHT = 18
    SPEED  = 14

    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.rect = pygame.Rect(x - 2, y - self.HEIGHT // 2, self.WIDTH, self.HEIGHT)

    def update(self):
        self.y   -= self.SPEED
        self.rect.y = int(self.y - self.HEIGHT // 2)

    def draw(self, surf):
        # Glowing laser beam
        for w, a in [(10, 60), (7, 130), (4, 220)]:
            tmp = pygame.Surface((w, self.HEIGHT + 4), pygame.SRCALPHA)
            pygame.draw.rect(tmp, (*NEON_CYAN, a), tmp.get_rect(), border_radius=3)
            surf.blit(tmp, (int(self.x) - w // 2, int(self.y) - self.HEIGHT // 2 - 2))

    @property
    def off_screen(self):
        return self.y < -self.HEIGHT


# ---------------------------------------------------------------------------
# ASTEROID
# ---------------------------------------------------------------------------
class Asteroid:
    COLORS = [
        (160, 82,  45),   # brown
        (105, 105, 105),  # grey
        (139, 90,  43),   # dark brown
        (180, 100, 40),   # rust
    ]

    def __init__(self, speed_mult=1.0):
        self.radius   = random.randint(18, 40)
        self.x        = random.randint(self.radius, SCREEN_W - self.radius)
        self.y        = -self.radius
        self.speed    = random.uniform(2.0, 4.5) * speed_mult
        self.vx       = random.uniform(-1.2, 1.2)
        self.angle    = random.uniform(0, 360)
        self.rot_rate = random.uniform(-2.5, 2.5)
        self.color    = random.choice(self.COLORS)
        self.hp       = 1 if self.radius < 30 else 2   # big asteroids need 2 hits
        self._build_shape()
        self.rect     = pygame.Rect(self.x - self.radius, self.y - self.radius,
                                    self.radius * 2, self.radius * 2)

    def _build_shape(self):
        """Build a random jagged polygon for the asteroid."""
        n_pts = random.randint(8, 13)
        self.pts_base = []
        for i in range(n_pts):
            a  = 2 * math.pi * i / n_pts
            r  = self.radius * random.uniform(0.7, 1.0)
            self.pts_base.append((r * math.cos(a), r * math.sin(a)))

    def _rotated_pts(self):
        rad = math.radians(self.angle)
        cos_a, sin_a = math.cos(rad), math.sin(rad)
        pts = []
        for px, py in self.pts_base:
            rx = px * cos_a - py * sin_a + self.x
            ry = px * sin_a + py * cos_a + self.y
            pts.append((rx, ry))
        return pts

    def update(self):
        self.y     += self.speed
        self.x     += self.vx
        self.angle  = (self.angle + self.rot_rate) % 360
        self.rect.center = (int(self.x), int(self.y))
        # Bounce off walls
        if self.x - self.radius < 0 or self.x + self.radius > SCREEN_W:
            self.vx *= -1

    def draw(self, surf):
        pts = self._rotated_pts()
        if len(pts) >= 3:
            pygame.draw.polygon(surf, self.color, pts)
            pygame.draw.polygon(surf, WHITE, pts, 1)
            # Crater detail
            for k in range(2):
                cx = self.x + random.randint(-self.radius // 3, self.radius // 3)
                cy = self.y + random.randint(-self.radius // 3, self.radius // 3)
                r  = random.randint(2, self.radius // 4)
                pygame.draw.circle(surf, (80, 60, 40), (int(cx), int(cy)), r)

    def hit(self):
        """Returns True if asteroid is destroyed."""
        self.hp -= 1
        return self.hp <= 0

    @property
    def off_screen(self):
        return self.y - self.radius > SCREEN_H


# ---------------------------------------------------------------------------
# POWER-UP
# ---------------------------------------------------------------------------
class PowerUp:
    SHIELD   = "shield"
    MULTIPLY = "multiply"

    def __init__(self, kind=None):
        self.kind = kind or random.choice([self.SHIELD, self.MULTIPLY])
        self.x    = random.randint(30, SCREEN_W - 30)
        self.y    = -20
        self.speed = 2.5
        self.radius = 16
        self.phase  = 0
        self.rect   = pygame.Rect(self.x - self.radius, self.y - self.radius,
                                  self.radius * 2, self.radius * 2)

    def update(self):
        self.y     += self.speed
        self.phase += 0.1
        self.rect.center = (int(self.x), int(self.y))

    def draw(self, surf):
        bob = int(4 * math.sin(self.phase))
        cx, cy = int(self.x), int(self.y) + bob

        if self.kind == self.SHIELD:
            color_inner = (0, 120, 255)
            color_outer = (0, 200, 255)
            label       = "S"
        else:
            color_inner = GOLD
            color_outer = ORANGE
            label       = "x2"

        # Glow ring
        tmp = pygame.Surface((self.radius * 4, self.radius * 4), pygame.SRCALPHA)
        pygame.draw.circle(tmp, (*color_outer, 60), (self.radius * 2, self.radius * 2), self.radius * 2)
        surf.blit(tmp, (cx - self.radius * 2, cy - self.radius * 2))

        pygame.draw.circle(surf, color_inner, (cx, cy), self.radius)
        pygame.draw.circle(surf, color_outer, (cx, cy), self.radius, 3)
        draw_text(surf, label, font_tiny, WHITE, cx, cy)

    @property
    def off_screen(self):
        return self.y - self.radius > SCREEN_H


# ---------------------------------------------------------------------------
# HUD (heads-up display)
# ---------------------------------------------------------------------------
def draw_hud(surf, score, high_score, player, level, lives):
    # Top bar background
    bar = pygame.Surface((SCREEN_W, 48), pygame.SRCALPHA)
    bar.fill((0, 0, 20, 180))
    surf.blit(bar, (0, 0))

    # Score
    draw_text(surf, f"SCORE: {score:07d}", font_small, NEON_CYAN, 10, 24,
              center=False, shadow=True)
    # High score
    draw_text(surf, f"BEST: {high_score:07d}", font_small, YELLOW,
              SCREEN_W // 2, 24, center=True)
    # Level
    draw_text(surf, f"LV {level}", font_small, NEON_GREEN,
              SCREEN_W - 130, 24, shadow=True)

    # Lives (draw small ship icons)
    for i in range(lives):
        lx = SCREEN_W - 20 - i * 28
        ly = 44
        pts = [(lx, ly - 10), (lx + 8, ly + 4), (lx - 8, ly + 4)]
        pygame.draw.polygon(surf, NEON_CYAN, pts)

    # Shield & multiplier timers
    if player.shield:
        frac = player.shield_timer / 300
        pygame.draw.rect(surf, BLUE, (10, SCREEN_H - 18, 120, 10), border_radius=5)
        pygame.draw.rect(surf, NEON_CYAN, (10, SCREEN_H - 18, int(120 * frac), 10),
                         border_radius=5)
        draw_text(surf, "SHIELD", font_tiny, NEON_CYAN, 70, SCREEN_H - 28, center=False)

    if player.multiplier > 1:
        frac = player.mult_timer / 300
        pygame.draw.rect(surf, ORANGE, (150, SCREEN_H - 18, 120, 10), border_radius=5)
        pygame.draw.rect(surf, GOLD, (150, SCREEN_H - 18, int(120 * frac), 10),
                         border_radius=5)
        draw_text(surf, f"x{player.multiplier} BOOST", font_tiny, GOLD, 210, SCREEN_H - 28, center=False)


# ---------------------------------------------------------------------------
# SCREENS
# ---------------------------------------------------------------------------
def draw_gradient_bg(surf):
    """Draw a vertical gradient background (deep space look)."""
    for y in range(SCREEN_H):
        t   = y / SCREEN_H
        r   = int(5  + 10  * t)
        g   = int(5  + 5   * t)
        b   = int(20 + 30  * t)
        pygame.draw.line(surf, (r, g, b), (0, y), (SCREEN_W, y))


def start_screen(surf, stars, high_score):
    """Display title / start screen. Returns True when player presses ENTER."""
    phase = 0
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_RETURN:
                    return
                if event.key == pygame.K_ESCAPE:
                    pygame.quit(); sys.exit()

        draw_gradient_bg(surf)
        for s in stars:
            s.update()
            s.draw(surf)

        phase += 0.03
        pulse = int(200 + 55 * math.sin(phase * 1.5))
        glow  = int(150 + 105 * math.sin(phase))

        # Title glow layers
        for offset, alpha in [(6, 30), (4, 60), (2, 120)]:
            t = font_xl.render("SPACE DODGER", True, (0, glow, 255))
            t.set_alpha(alpha)
            r = t.get_rect(center=(SCREEN_W // 2 + offset, 200 + offset))
            surf.blit(t, r)

        draw_text(surf, "SPACE DODGER", font_xl, (0, pulse, 255), SCREEN_W // 2, 200)
        draw_text(surf, "A  N E O N  A R C A D E  E X P E R I E N C E",
                  font_tiny, NEON_CYAN, SCREEN_W // 2, 258)

        # Controls info box
        box = pygame.Surface((460, 180), pygame.SRCALPHA)
        box.fill((0, 10, 40, 200))
        pygame.draw.rect(box, NEON_CYAN, box.get_rect(), 2, border_radius=10)
        surf.blit(box, (SCREEN_W // 2 - 230, 290))

        lines = [
            ("← → ARROW KEYS", "Move spaceship"),
            ("SPACE",           "Shoot laser"),
            ("R",               "Restart (game over)"),
            ("ESC",             "Quit"),
        ]
        for i, (key, desc) in enumerate(lines):
            y_pos = 305 + i * 36
            draw_text(surf, key,  font_small, GOLD,       SCREEN_W // 2 - 110, y_pos)
            draw_text(surf, desc, font_small, SILVER,     SCREEN_W // 2 + 100, y_pos)

        # Blinking prompt
        if int(pygame.time.get_ticks() / 500) % 2 == 0:
            draw_text(surf, "PRESS  ENTER  TO  START", font_medium, NEON_GREEN,
                      SCREEN_W // 2, 500)

        draw_text(surf, f"HIGH SCORE: {high_score:07d}", font_small, YELLOW,
                  SCREEN_W // 2, 545)

        # Simple ship preview
        preview_surf = pygame.Surface((200, 100), pygame.SRCALPHA)
        # Draw mini ship
        mx, my = 100, 60
        hull = [(mx, my - 26), (mx + 18, my - 5), (mx + 22, my + 18),
                (mx, my + 24), (mx - 22, my + 18), (mx - 18, my - 5)]
        pygame.draw.polygon(preview_surf, NEON_CYAN, hull)
        pygame.draw.polygon(preview_surf, WHITE, hull, 2)
        pygame.draw.ellipse(preview_surf, (20, 20, 60), (mx - 9, my - 18, 18, 22))
        surf.blit(preview_surf, (SCREEN_W // 2 - 100, 570))

        pygame.display.flip()
        clock.tick(FPS)


def game_over_screen(surf, stars, score, high_score):
    """Display game over screen. Returns True to restart, False to quit."""
    phase      = 0
    new_record = score >= high_score
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:
                    return True
                if event.key == pygame.K_ESCAPE:
                    return False

        draw_gradient_bg(surf)
        for s in stars:
            s.update()
            s.draw(surf)

        phase += 0.04

        draw_text(surf, "GAME OVER", font_xl, RED, SCREEN_W // 2, 180)

        if new_record:
            pulse = int(200 + 55 * math.sin(phase * 3))
            draw_text(surf, "★  NEW HIGH SCORE  ★", font_medium,
                      (255, pulse, 0), SCREEN_W // 2, 265)

        draw_text(surf, f"SCORE: {score:07d}",     font_medium, WHITE,   SCREEN_W // 2, 320)
        draw_text(surf, f"BEST:  {high_score:07d}", font_medium, YELLOW, SCREEN_W // 2, 365)

        if int(pygame.time.get_ticks() / 600) % 2 == 0:
            draw_text(surf, "R — RESTART    ESC — QUIT", font_small, NEON_GREEN,
                      SCREEN_W // 2, 450)

        pygame.display.flip()
        clock.tick(FPS)


# ---------------------------------------------------------------------------
# MAIN GAME LOOP
# ---------------------------------------------------------------------------
def run_game():
    high_score = load_high_score()

    # Stars (shared background between screens)
    stars = [Star() for _ in range(160)]

    # Show start screen
    start_screen(screen, stars, high_score)

    while True:   # restart loop
        # ---- reset state ----
        player     = Player()
        lasers     = []
        asteroids  = []
        powerups   = []
        particles  = []
        score      = 0
        lives      = 3
        level      = 1
        frame      = 0
        speed_mult = 1.0

        # Timing for spawning
        asteroid_interval = 90    # frames between asteroid spawns
        powerup_interval  = 480   # frames between power-up spawns
        next_asteroid     = asteroid_interval
        next_powerup      = powerup_interval
        score_tick        = 0     # accumulate sub-score each frame

        running = True
        game_over = False

        while running:
            dt = clock.tick(FPS)

            # --- EVENTS ---
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    save_high_score(high_score)
                    pygame.quit(); sys.exit()
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        save_high_score(high_score)
                        pygame.quit(); sys.exit()
                    if event.key == pygame.K_SPACE and not game_over:
                        laser = player.shoot()
                        if laser:
                            lasers.append(laser)

            if game_over:
                break

            keys = pygame.key.get_pressed()
            player.update(keys)

            # --- LEVEL SCALING ---
            level      = 1 + score // 1500
            speed_mult = 1.0 + (level - 1) * 0.18
            asteroid_interval = max(30, 90 - (level - 1) * 8)

            # --- SPAWN ASTEROIDS ---
            frame += 1
            if frame >= next_asteroid:
                asteroids.append(Asteroid(speed_mult))
                next_asteroid = frame + asteroid_interval + random.randint(-10, 10)

            # --- SPAWN POWER-UPS ---
            if frame >= next_powerup:
                powerups.append(PowerUp())
                next_powerup = frame + powerup_interval + random.randint(-60, 60)
                play(snd_powerup)

            # --- UPDATE ENTITIES ---
            for s in stars:
                s.update(speed_mult * 0.6)

            # Lasers
            for laser in lasers[:]:
                laser.update()
                if laser.off_screen:
                    lasers.remove(laser)

            # Asteroids
            for ast in asteroids[:]:
                ast.update()
                if ast.off_screen:
                    asteroids.remove(ast)

            # Power-ups
            for pu in powerups[:]:
                pu.update()
                if pu.off_screen:
                    powerups.remove(pu)

            # Particles
            for p in particles[:]:
                p.update()
                if p.dead:
                    particles.remove(p)

            # --- COLLISION: LASER vs ASTEROID ---
            for laser in lasers[:]:
                for ast in asteroids[:]:
                    if laser.rect.colliderect(ast.rect):
                        lasers.remove(laser)
                        destroyed = ast.hit()
                        if destroyed:
                            spawn_explosion(particles, ast.x, ast.y,
                                            (255, 140, 0), count=24)
                            play(snd_explode)
                            asteroids.remove(ast)
                            bonus = int(50 * player.multiplier * (1 + (level - 1) * 0.1))
                            score += bonus
                        else:
                            spawn_explosion(particles, ast.x, ast.y,
                                            (180, 100, 40), count=8)
                        break   # one laser can only hit one asteroid

            # --- COLLISION: PLAYER vs ASTEROID ---
            for ast in asteroids[:]:
                if player.rect.colliderect(ast.rect):
                    if player.shield:
                        # Shield absorbs the hit
                        spawn_explosion(particles, ast.x, ast.y,
                                        (0, 200, 255), count=20)
                        play(snd_explode)
                        asteroids.remove(ast)
                    else:
                        spawn_explosion(particles, player.x, player.y,
                                        (255, 60, 60), count=40)
                        play(snd_explode)
                        asteroids.remove(ast)
                        lives -= 1
                        if lives <= 0:
                            play(snd_gameover)
                            game_over = True
                            break
                        # Brief shield after hit to prevent multi-damage
                        player.activate_shield(120)
                        break

            # --- COLLISION: PLAYER vs POWER-UP ---
            for pu in powerups[:]:
                if player.rect.colliderect(pu.rect):
                    play(snd_powerup)
                    if pu.kind == PowerUp.SHIELD:
                        player.activate_shield(300)
                    else:
                        player.activate_multiplier(2, 300)
                    spawn_explosion(particles, pu.x, pu.y,
                                    GOLD if pu.kind == PowerUp.MULTIPLY else BLUE,
                                    count=15)
                    powerups.remove(pu)

            # --- SCORE: time-based ticks ---
            score_tick += speed_mult * player.multiplier * 0.5
            if score_tick >= 1:
                score += int(score_tick) * level
                score_tick -= int(score_tick)

            # Update high score live
            if score > high_score:
                high_score = score

            # ================================================================
            # DRAW
            # ================================================================
            draw_gradient_bg(screen)

            for s in stars:
                s.draw(screen)

            for ast in asteroids:
                ast.draw(screen)

            for pu in powerups:
                pu.draw(screen)

            for p in particles:
                p.draw(screen)

            player.draw(screen)

            for laser in lasers:
                laser.draw(screen)

            draw_hud(screen, score, high_score, player, level, lives)

            pygame.display.flip()

        # --- GAME OVER ---
        save_high_score(high_score)
        pygame.time.delay(600)   # brief pause before showing screen

        if not game_over_screen(screen, stars, score, high_score):
            break   # player chose to quit


# ---------------------------------------------------------------------------
# ENTRY POINT
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    run_game()
    pygame.quit()
    sys.exit()
