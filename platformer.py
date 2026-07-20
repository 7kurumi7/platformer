"""
横板跳跃游戏 - Platform Adventure
Python + Pygame 实现
控制: 方向键/AD 移动, 空格/W 跳跃, R 重来, ESC 退出
"""

import pygame
import sys
import math
import random

# ============ 常量 ============
WINDOW_WIDTH = 800
WINDOW_HEIGHT = 600
FPS = 60
GRAVITY = 0.65
PLAYER_SPEED = 5
PLAYER_JUMP = -13
PLAYER_DOUBLE_JUMP = -11
LEVEL_WIDTH = 3200

# 颜色
SKY_TOP = (135, 206, 235)
SKY_BOTTOM = (200, 230, 255)
GROUND_COLOR = (101, 67, 33)
GRASS_COLOR = (34, 139, 34)
PLATFORM_COLOR = (139, 90, 43)
PLATFORM_TOP = (50, 160, 50)
PLAYER_BODY = (70, 130, 220)
PLAYER_FACE = (255, 220, 180)
PLAYER_EYE = (255, 255, 255)
PLAYER_PUPIL = (20, 20, 20)
PLAYER_HAT = (220, 50, 50)
COIN_COLOR = (255, 215, 0)
COIN_SHINE = (255, 255, 200)
ENEMY_COLOR = (220, 50, 50)
ENEMY_EYE = (255, 255, 255)
SPIKE_COLOR = (200, 30, 30)
FLAG_POLE = (180, 180, 180)
FLAG_COLOR = (255, 200, 0)
PARTICLE_COLORS = [(255, 215, 0), (255, 180, 0), (255, 255, 100)]
UI_COLOR = (255, 255, 255)
UI_SHADOW = (50, 50, 50)
MENU_BG = (20, 30, 50)
BUTTON_COLOR = (60, 140, 60)
BUTTON_HOVER = (80, 180, 80)


# ============ 字体初始化 ============
def get_font(size):
    """获取支持中文的字体，优先使用系统字体"""
    # Windows 常用中文字体
    candidates = [
        "Microsoft YaHei",     # 微软雅黑
        "SimHei",              # 黑体
        "Microsoft JhengHei",  # 微軟正黑體
        "SimSun",              # 宋体
    ]
    for name in candidates:
        try:
            font = pygame.font.SysFont(name, size)
            # 测试是否能渲染中文
            font.render("测", True, (255, 255, 255))
            return font
        except Exception:
            continue
    # 最后的回退方案
    return pygame.font.Font(None, size)


# ============ 粒子系统 ============
class Particle:
    def __init__(self, x, y, color=None, size=4):
        self.x = x
        self.y = y
        self.vx = random.uniform(-3, 3)
        self.vy = random.uniform(-7, -2)
        self.life = random.randint(20, 40)
        self.max_life = self.life
        self.color = color or random.choice(PARTICLE_COLORS)
        self.size = size

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vy += 0.2
        self.life -= 1

    @property
    def alive(self):
        return self.life > 0

    @property
    def alpha(self):
        return int(255 * (self.life / self.max_life))

    def draw(self, screen, camera_x):
        surface = pygame.Surface((self.size * 2, self.size * 2), pygame.SRCALPHA)
        a = self.alpha
        pygame.draw.circle(surface, (*self.color, a),
                           (self.size, self.size), self.size)
        screen.blit(surface, (self.x - camera_x - self.size, self.y - self.size))


# ============ 玩家 ============
class Player:
    WIDTH = 28
    HEIGHT = 38

    def __init__(self, x, y):
        self.start_x = x
        self.start_y = y
        self.reset()

    def reset(self):
        self.x = self.start_x
        self.y = self.start_y
        self.vx = 0
        self.vy = 0
        self.on_ground = False
        self.on_moving_platform = None  # 记录站立的移动平台
        self.facing_right = True
        self.can_double_jump = True
        self.jump_pressed = False
        self.lives = 3
        self.invincible = 0
        self.walk_frame = 0
        self.walk_timer = 0

    @property
    def rect(self):
        return pygame.Rect(self.x, self.y, self.WIDTH, self.HEIGHT)

    def take_damage(self):
        if self.invincible > 0:
            return False
        self.lives -= 1
        self.invincible = 90
        self.vy = -8
        return True

    def update(self, platforms, spikes, enemies, coins, particles):
        if self.invincible > 0:
            self.invincible -= 1

        # 水平移动
        keys = pygame.key.get_pressed()
        self.vx = 0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            self.vx = -PLAYER_SPEED
            self.facing_right = False
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            self.vx = PLAYER_SPEED
            self.facing_right = True

        # 走路动画
        if self.vx != 0 and self.on_ground:
            self.walk_timer += 1
            if self.walk_timer >= 6:
                self.walk_timer = 0
                self.walk_frame = (self.walk_frame + 1) % 4
        elif self.on_ground:
            self.walk_frame = 0
            self.walk_timer = 0

        # 如果站在移动平台上，先跟着平台移动
        if self.on_moving_platform:
            plat = self.on_moving_platform
            delta_x = plat.rect.x - plat.prev_x
            self.x += delta_x

        # 重力
        self.vy += GRAVITY
        if self.vy > 15:
            self.vy = 15

        # 移动X
        self.x += self.vx

        # 水平碰撞检测
        for plat in platforms:
            if plat.rect.colliderect(self.rect):
                if self.vx > 0:
                    self.x = plat.rect.left - self.WIDTH
                elif self.vx < 0:
                    self.x = plat.rect.right

        # 限制在关卡内
        if self.x < 0:
            self.x = 0
        if self.x > LEVEL_WIDTH - self.WIDTH:
            self.x = LEVEL_WIDTH - self.WIDTH

        # 移动Y
        self.y += self.vy
        self.on_ground = False
        self.on_moving_platform = None

        # 垂直碰撞检测
        for plat in platforms:
            if plat.rect.colliderect(self.rect):
                if self.vy > 0:  # 下落 -> 落在平台上
                    self.y = plat.rect.top - self.HEIGHT
                    self.vy = 0
                    self.on_ground = True
                    self.can_double_jump = True
                    # 记录是否站在移动平台上
                    if isinstance(plat, MovingPlatform):
                        self.on_moving_platform = plat
                elif self.vy < 0:  # 上升 -> 撞头
                    self.y = plat.rect.bottom
                    self.vy = 0

        # 掉出屏幕底部 -> 死亡
        if self.y > WINDOW_HEIGHT + 100:
            self.lives -= 1
            self.invincible = 0
            if self.lives > 0:
                self.__init__(self.start_x, self.start_y)
            return "fall"

        # 碰到尖刺
        if self.invincible <= 0:
            for spike in spikes:
                if spike.collide(self.rect):
                    self.lives -= 1
                    if self.lives > 0:
                        self.invincible = 90
                        self.vy = -8
                        for _ in range(20):
                            particles.append(Particle(
                                self.x + self.WIDTH / 2,
                                self.y + self.HEIGHT / 2,
                                color=(255, 50, 50), size=5
                            ))
                        self.__init__(self.start_x, self.start_y)
                    return "spike"

        # 碰到敌人
        if self.invincible <= 0:
            for enemy in enemies:
                if enemy.rect.colliderect(self.rect):
                    if self.vy > 0 and self.y + self.HEIGHT - enemy.rect.top < 20:
                        # 踩死敌人
                        enemy.alive = False
                        self.vy = -10
                        for _ in range(15):
                            particles.append(Particle(
                                enemy.rect.centerx, enemy.rect.centery,
                                color=(255, 100, 100), size=4
                            ))
                    else:
                        if self.take_damage():
                            for _ in range(15):
                                particles.append(Particle(
                                    self.x + self.WIDTH / 2,
                                    self.y + self.HEIGHT / 2,
                                    color=(255, 100, 100), size=4
                                ))
                            return "enemy"

        # 收集金币
        for coin in coins:
            if not coin.collected and coin.rect.colliderect(self.rect):
                coin.collected = True
                for _ in range(12):
                    particles.append(Particle(
                        coin.x, coin.y,
                        color=(255, 215, 0), size=3
                    ))

        return None

    def jump(self):
        if self.on_ground:
            self.vy = PLAYER_JUMP
            self.on_ground = False
            self.on_moving_platform = None
            self.can_double_jump = True
        elif self.can_double_jump:
            self.vy = PLAYER_DOUBLE_JUMP
            self.can_double_jump = False

    def draw(self, screen, camera_x):
        sx = self.x - camera_x
        sy = self.y

        if self.invincible > 0 and self.invincible % 6 < 3:
            return

        # 身体
        pygame.draw.rect(screen, PLAYER_BODY,
                         (sx + 2, sy + 8, self.WIDTH - 4, self.HEIGHT - 10),
                         border_radius=6)

        # 头
        head_radius = 10
        head_x = sx + self.WIDTH // 2
        head_y = sy + 8
        pygame.draw.circle(screen, PLAYER_FACE, (head_x, head_y), head_radius)

        # 帽子
        hat_points = [
            (head_x - 12, head_y - 4),
            (head_x - 10, head_y - 14),
            (head_x + 2, head_y - 16),
            (head_x + 12, head_y - 6),
            (head_x + 10, head_y - 2),
        ]
        pygame.draw.polygon(screen, PLAYER_HAT, hat_points)

        # 眼睛
        eye_offset = 4 if self.facing_right else -4
        eye_x = head_x + eye_offset
        eye_y = head_y - 1
        pygame.draw.circle(screen, PLAYER_EYE, (eye_x, eye_y), 4)
        pupil_x = head_x + eye_offset + (1 if self.facing_right else -1)
        pygame.draw.circle(screen, PLAYER_PUPIL, (pupil_x, eye_y), 2)

        # 腿
        leg_offset = 0
        if self.on_ground and self.vx != 0:
            leg_offsets = [0, 3, 0, -3]
            leg_offset = leg_offsets[self.walk_frame]

        leg_y = sy + self.HEIGHT - 4
        leg_width = 6
        pygame.draw.rect(screen, (30, 30, 80),
                         (sx + 5 + leg_offset, leg_y, leg_width, 6),
                         border_radius=3)
        pygame.draw.rect(screen, (30, 30, 80),
                         (sx + self.WIDTH - 11 - leg_offset, leg_y, leg_width, 6),
                         border_radius=3)

        # 手臂
        arm_offset = -leg_offset
        arm_y = sy + 18
        pygame.draw.rect(screen, PLAYER_BODY,
                         (sx - 2 + arm_offset, arm_y, 5, 12),
                         border_radius=2)
        pygame.draw.rect(screen, PLAYER_BODY,
                         (sx + self.WIDTH - 3 - arm_offset, arm_y, 5, 12),
                         border_radius=2)


# ============ 平台 ============
class Platform:
    def __init__(self, x, y, w, h, is_ground=False):
        self.rect = pygame.Rect(x, y, w, h)
        self.is_ground = is_ground

    def draw(self, screen, camera_x):
        sx = self.rect.x - camera_x
        if sx + self.rect.width < -50 or sx > WINDOW_WIDTH + 50:
            return

        if self.is_ground:
            pygame.draw.rect(screen, GROUND_COLOR,
                             (sx, self.rect.y, self.rect.width, self.rect.height))
            pygame.draw.rect(screen, GRASS_COLOR,
                             (sx, self.rect.y, self.rect.width, 6))
            for i in range(self.rect.x // 40, (self.rect.x + self.rect.width) // 40):
                px = i * 40 - camera_x
                if px > sx - 10:
                    pygame.draw.line(screen, (80, 50, 20),
                                     (px, self.rect.y + 8),
                                     (px - 8, self.rect.y + 25), 2)
        else:
            pygame.draw.rect(screen, PLATFORM_COLOR,
                             (sx, self.rect.y, self.rect.width, self.rect.height),
                             border_radius=4)
            pygame.draw.rect(screen, PLATFORM_TOP,
                             (sx, self.rect.y, self.rect.width, 5),
                             border_radius=3)


# ============ 移动平台 ============
class MovingPlatform(Platform):
    def __init__(self, x, y, w, h, move_range, speed):
        super().__init__(x, y, w, h)
        self.start_x = x
        self.start_y = y
        self.move_range = move_range
        self.speed = speed
        self.direction = 1
        self.prev_x = x
        self.prev_y = y

    def update(self):
        self.prev_x = self.rect.x
        self.prev_y = self.rect.y
        self.rect.x += self.speed * self.direction
        if abs(self.rect.x - self.start_x) > self.move_range:
            self.direction *= -1

    def draw(self, screen, camera_x):
        sx = self.rect.x - camera_x
        if sx + self.rect.width < -50 or sx > WINDOW_WIDTH + 50:
            return
        # 轨道虚线
        track_y = self.rect.y + self.rect.height // 2
        track_start = self.start_x - self.move_range
        track_end = self.start_x + self.move_range
        for tx in range(int(track_start), int(track_end), 12):
            dot_x = tx - camera_x
            if -10 < dot_x < WINDOW_WIDTH + 10:
                pygame.draw.circle(screen, (100, 100, 100), (dot_x, track_y), 2)

        # 平台本体 - 用亮色区分
        pygame.draw.rect(screen, (80, 180, 140),
                         (sx, self.rect.y, self.rect.width, self.rect.height),
                         border_radius=6)
        pygame.draw.rect(screen, (130, 230, 180),
                         (sx + 2, self.rect.y + 2, self.rect.width - 4, 5),
                         border_radius=3)
        # 箭头标记方向
        arrow_x = sx + self.rect.width // 2
        arrow_y = self.rect.y + self.rect.height // 2
        if self.direction > 0:
            pygame.draw.polygon(screen, (255, 255, 255),
                                [(arrow_x + 2, arrow_y - 4),
                                 (arrow_x + 8, arrow_y),
                                 (arrow_x + 2, arrow_y + 4)])
        else:
            pygame.draw.polygon(screen, (255, 255, 255),
                                [(arrow_x - 2, arrow_y - 4),
                                 (arrow_x - 8, arrow_y),
                                 (arrow_x - 2, arrow_y + 4)])


# ============ 金币 ============
class Coin:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.radius = 10
        self.collected = False
        self.angle = random.uniform(0, math.pi * 2)
        self.bob_offset = 0
        self.bob_timer = random.uniform(0, math.pi * 2)

    @property
    def rect(self):
        return pygame.Rect(self.x - self.radius, self.y - self.radius,
                           self.radius * 2, self.radius * 2)

    def update(self):
        self.angle += 0.05
        self.bob_timer += 0.04
        self.bob_offset = math.sin(self.bob_timer) * 4

    def draw(self, screen, camera_x):
        if self.collected:
            return
        sx = self.x - camera_x
        sy = self.y + self.bob_offset

        scale_x = abs(math.cos(self.angle))
        if scale_x < 0.15:
            scale_x = 0.15

        for i in range(3):
            r = self.radius - i * 2
            c = (COIN_COLOR[0] - i * 30, COIN_COLOR[1] - i * 15, COIN_COLOR[2])
            c = tuple(max(0, v) for v in c)
            pygame.draw.ellipse(screen, c,
                                (sx - r * scale_x, sy - r,
                                 r * 2 * scale_x, r * 2))

        if scale_x > 0.4:
            pygame.draw.ellipse(screen, COIN_SHINE,
                                (sx - 2 * scale_x, sy - self.radius + 2,
                                 4 * scale_x, 5))


# ============ 敌人 ============
class Enemy:
    WIDTH = 28
    HEIGHT = 28

    def __init__(self, x, y, patrol_left, patrol_right):
        self.rect = pygame.Rect(x, y, self.WIDTH, self.HEIGHT)
        self.start_x = x
        self.patrol_left = patrol_left
        self.patrol_right = patrol_right
        self.speed = 2
        self.direction = 1
        self.alive = True
        self.anim_timer = 0
        self.squish = 0

    def update(self):
        if not self.alive:
            self.squish += 1
            return

        self.anim_timer += 1
        self.rect.x += self.speed * self.direction
        if self.rect.x <= self.patrol_left:
            self.rect.x = self.patrol_left
            self.direction = 1
        elif self.rect.x >= self.patrol_right:
            self.rect.x = self.patrol_right
            self.direction = -1

    def draw(self, screen, camera_x):
        if not self.alive and self.squish > 15:
            return

        sx = self.rect.x - camera_x
        sy = self.rect.y

        if not self.alive:
            pygame.draw.ellipse(screen, ENEMY_COLOR,
                                (sx, sy + 15, self.WIDTH, 10))
            return

        bounce = abs(math.sin(self.anim_timer * 0.1)) * 3
        body_rect = pygame.Rect(sx, sy + bounce, self.WIDTH, self.HEIGHT - 4)

        pygame.draw.rect(screen, ENEMY_COLOR, body_rect, border_radius=8)

        spike_count = 3
        for i in range(spike_count):
            tip_x = sx + (i + 1) * self.WIDTH / (spike_count + 1)
            tip_y = sy + bounce - 6
            base_left = tip_x - 4
            base_right = tip_x + 4
            base_y = sy + bounce + 4
            pygame.draw.polygon(screen, ENEMY_COLOR,
                                [(tip_x, tip_y), (base_left, base_y),
                                 (base_right, base_y)])

        eye_y = sy + bounce + 8
        for ex in [sx + 8, sx + 18]:
            pygame.draw.circle(screen, ENEMY_EYE, (ex, eye_y), 5)
            pupil_x = ex + self.direction * 2
            pygame.draw.circle(screen, (20, 20, 20), (pupil_x, eye_y + 1), 2)

        foot_phase = self.anim_timer * 0.2
        for i, fx in enumerate([sx + 6, sx + 20]):
            foot_off = math.sin(foot_phase + i * math.pi) * 3
            pygame.draw.rect(screen, (40, 40, 40),
                             (fx, sy + self.HEIGHT - 5 + foot_off, 7, 6),
                             border_radius=2)


# ============ 尖刺 ============
class Spike:
    def __init__(self, x, y, width, height):
        self.x = x
        self.y = y
        self.width = width
        self.height = height

    def collide(self, player_rect):
        margin = 6
        spike_rect = pygame.Rect(self.x + margin, self.y + margin,
                                 self.width - margin * 2, self.height - margin)
        return spike_rect.colliderect(player_rect)

    def draw(self, screen, camera_x):
        sx = self.x - camera_x
        spike_w = 16

        num_spikes = self.width // spike_w
        for i in range(num_spikes):
            tip_x = sx + i * spike_w + spike_w // 2
            tip_y = self.y
            base_left = sx + i * spike_w + 2
            base_right = sx + (i + 1) * spike_w - 2
            base_y = self.y + self.height

            pygame.draw.polygon(screen, SPIKE_COLOR,
                                [(tip_x, tip_y), (base_left, base_y),
                                 (base_right, base_y)])
            highlight = (
                min(255, SPIKE_COLOR[0] + 60),
                min(255, SPIKE_COLOR[1] + 40),
                min(255, SPIKE_COLOR[2] + 40)
            )
            pygame.draw.polygon(screen, highlight,
                                [(tip_x - 2, tip_y + 4),
                                 (base_left + 2, base_y),
                                 (tip_x, base_y)], 0)


# ============ 旗帜/终点 ============
class Flag:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.pole_height = 80
        self.wave_timer = 0

    @property
    def rect(self):
        return pygame.Rect(self.x - 10, self.y, 20, self.pole_height)

    def update(self):
        self.wave_timer += 0.05

    def draw(self, screen, camera_x):
        sx = self.x - camera_x

        pygame.draw.rect(screen, FLAG_POLE,
                         (sx - 2, self.y, 5, self.pole_height))
        pygame.draw.circle(screen, (255, 215, 0), (sx, self.y), 6)

        wave = math.sin(self.wave_timer) * 8
        flag_points = [
            (sx + 2, self.y + 10),
            (sx + 2, self.y + 40),
            (sx + 35 + wave, self.y + 35),
            (sx + 30 + wave * 0.7, self.y + 22),
            (sx + 40 + wave, self.y + 15),
            (sx + 28 + wave * 0.5, self.y + 10),
        ]
        pygame.draw.polygon(screen, FLAG_COLOR, flag_points)
        star_x = sx + 16 + wave * 0.5
        star_y = self.y + 22
        pygame.draw.circle(screen, (255, 255, 255), (int(star_x), int(star_y)), 4)


# ============ 镜头 ============
class Camera:
    def __init__(self):
        self.x = 0

    def update(self, player):
        target_x = player.x - WINDOW_WIDTH // 3
        self.x += (target_x - self.x) * 0.12
        if self.x < 0:
            self.x = 0
        if self.x > LEVEL_WIDTH - WINDOW_WIDTH:
            self.x = LEVEL_WIDTH - WINDOW_WIDTH


# ============ 背景装饰 ============
class Cloud:
    def __init__(self):
        self.x = random.uniform(0, LEVEL_WIDTH)
        self.y = random.uniform(30, 200)
        self.speed = random.uniform(0.2, 0.6)
        self.scale = random.uniform(0.6, 1.5)
        self.parts = []
        for _ in range(random.randint(4, 7)):
            ox = random.uniform(-18, 18) * self.scale
            oy = random.uniform(-6, 6) * self.scale
            r = random.uniform(10, 18) * self.scale
            self.parts.append((ox, oy, r))

    def update(self):
        self.x += self.speed
        if self.x > LEVEL_WIDTH + 100:
            self.x = -100
            self.y = random.uniform(30, 200)

    def draw(self, screen, camera_x, parallax=0.5):
        sx = self.x - camera_x * parallax
        if sx < -120 or sx > WINDOW_WIDTH + 120:
            return
        for ox, oy, r in self.parts:
            pygame.draw.circle(screen, (255, 255, 255),
                               (int(sx + ox), int(self.y + oy)), int(r))


# ============ 主游戏类 ============
class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Platform Adventure - mao xian tiao yue")
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        self.clock = pygame.time.Clock()

        # 使用支持中文的系统字体
        self.font_large = get_font(64)
        self.font_medium = get_font(36)
        self.font_small = get_font(24)

        self.state = "MENU"
        self.score = 0
        self.total_coins = 0

        self.clouds = [Cloud() for _ in range(12)]
        self._build_level()

    def _build_level(self):
        """构建关卡"""
        self.platforms = []
        self.coins = []
        self.enemies = []
        self.spikes = []
        self.particles = []
        self.camera = Camera()

        # ===== 平台布局 =====
        # 区域1: 起始区 (0-600)
        self.platforms.append(Platform(0, 540, 520, 60, is_ground=True))
        self.platforms.append(Platform(280, 450, 100, 16))
        self.platforms.append(Platform(430, 380, 100, 16))

        # 区域2: 中间地面 (620-1100)
        self.platforms.append(Platform(620, 540, 480, 60, is_ground=True))
        self.platforms.append(Platform(660, 440, 110, 16))
        self.platforms.append(Platform(850, 370, 100, 16))
        self.platforms.append(Platform(1020, 300, 130, 16))

        # 区域3: 过渡区 (1100-1800)
        self.platforms.append(Platform(1120, 540, 560, 60, is_ground=True))
        self.platforms.append(Platform(1180, 470, 80, 16))
        self.platforms.append(Platform(1350, 420, 90, 16))

        # 移动平台区域 - 帮助玩家过间隙到下一段地面
        self.platforms.append(MovingPlatform(1520, 400, 90, 16, 50, 1.0))
        self.platforms.append(MovingPlatform(1680, 340, 80, 16, 45, 0.8))

        # 区域4: 后半段地面 (1750-2300)
        self.platforms.append(Platform(1750, 540, 550, 60, is_ground=True))
        self.platforms.append(Platform(1800, 460, 80, 16))
        self.platforms.append(Platform(1950, 390, 100, 16))
        self.platforms.append(Platform(2120, 320, 100, 16))

        # 区域5: 终段挑战 (2300-3200)
        self.platforms.append(Platform(2200, 540, 500, 60, is_ground=True))
        self.platforms.append(Platform(2320, 460, 90, 16))
        self.platforms.append(Platform(2500, 380, 90, 16))
        self.platforms.append(Platform(2680, 430, 80, 16))

        # 一个移动平台帮过最后一段
        self.platforms.append(MovingPlatform(2750, 360, 80, 16, 55, 0.9))

        # 终点地面
        self.platforms.append(Platform(2780, 540, 420, 60, is_ground=True))

        # ===== 金币 =====
        coin_positions = [
            (330, 420), (480, 350),                          # 起始区
            (700, 410), (880, 340), (1060, 270),             # 中间区
            (1210, 440), (1380, 390),                        # 过渡区
            (1580, 365), (1720, 300),                        # 移动平台附近
            (1830, 430), (1980, 360), (2150, 290),           # 后半段
            (2350, 430), (2530, 350), (2700, 400),           # 终段
            (2800, 330),                                      # 移动平台上空
            (2900, 500), (2950, 460),                        # 终点附近
        ]
        for cx, cy in coin_positions:
            self.coins.append(Coin(cx, cy))
        self.total_coins = len(self.coins)

        # ===== 敌人 =====
        self.enemies.append(Enemy(750, 512, 650, 1050))
        self.enemies.append(Enemy(1250, 512, 1150, 1600))
        self.enemies.append(Enemy(1900, 512, 1780, 2250))
        self.enemies.append(Enemy(2500, 512, 2350, 2700))

        # ===== 尖刺 =====
        self.spikes.append(Spike(540, 520, 60, 20))     # 第一段地面末尾间隙
        self.spikes.append(Spike(1110, 520, 30, 20))    # 中段地面末尾
        self.spikes.append(Spike(1740, 520, 25, 20))    # 过渡段末尾
        self.spikes.append(Spike(2760, 520, 25, 20))    # 终段前

        # ===== 旗帜 =====
        self.flag = Flag(3020, 460)

        # ===== 玩家 =====
        self.player = Player(80, 490)

    def reset_game(self):
        self.score = 0
        self.particles = []
        self._build_level()

    def spawn_particles(self, x, y, count, color=None, size=4):
        for _ in range(count):
            self.particles.append(Particle(x, y, color, size))

    def handle_input(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return False

                if self.state == "MENU":
                    if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                        self.state = "PLAYING"
                        self.reset_game()

                elif self.state == "PLAYING":
                    if event.key in (pygame.K_SPACE, pygame.K_w, pygame.K_UP):
                        self.player.jump()
                    if event.key == pygame.K_r:
                        self.reset_game()

                elif self.state in ("WIN", "GAME_OVER"):
                    if event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_r):
                        self.state = "PLAYING"
                        self.reset_game()

        return True

    def update(self):
        if self.state != "PLAYING":
            for p in self.particles[:]:
                p.update()
                if not p.alive:
                    self.particles.remove(p)
            return

        # 先更新移动平台（在玩家之前，这样 prev_x 是正确的）
        for plat in self.platforms:
            if isinstance(plat, MovingPlatform):
                plat.update()

        # 更新玩家
        result = self.player.update(
            self.platforms, self.spikes, self.enemies, self.coins, self.particles
        )

        # 更新敌人
        for enemy in self.enemies:
            enemy.update()
        self.enemies = [e for e in self.enemies if e.alive or e.squish < 20]

        # 更新金币
        collected = sum(1 for c in self.coins if c.collected)
        self.score = collected
        for coin in self.coins:
            coin.update()

        # 更新旗帜
        self.flag.update()

        # 更新粒子
        for p in self.particles[:]:
            p.update()
            if not p.alive:
                self.particles.remove(p)

        # 更新镜头
        self.camera.update(self.player)

        # 更新云
        for cloud in self.clouds:
            cloud.update()

        # 检查到达旗帜
        if self.player.rect.colliderect(self.flag.rect):
            self.state = "WIN"
            self.spawn_particles(self.flag.x, self.flag.y + 40, 40,
                                 color=(255, 215, 0), size=5)

        # 检查死亡
        if result or self.player.lives <= 0:
            if self.player.lives <= 0:
                self.state = "GAME_OVER"
                self.spawn_particles(self.player.x + 14, self.player.y + 19,
                                     30, color=(255, 50, 50), size=5)

    def draw_menu(self):
        self.screen.fill(MENU_BG)

        for cloud in self.clouds:
            cloud.draw(self.screen, 0, parallax=0.5)

        # 标题
        title = self.font_large.render("冒险跳跃", True, (255, 220, 50))
        title_shadow = self.font_large.render("冒险跳跃", True, UI_SHADOW)
        tx = WINDOW_WIDTH // 2 - title.get_width() // 2
        ty = 120
        self.screen.blit(title_shadow, (tx + 3, ty + 3))
        self.screen.blit(title, (tx, ty))

        subtitle = self.font_small.render("Platform Adventure", True, (180, 200, 220))
        sx = WINDOW_WIDTH // 2 - subtitle.get_width() // 2
        self.screen.blit(subtitle, (sx, ty + 55))

        # 开始按钮
        btn_w, btn_h = 220, 55
        btn_x = WINDOW_WIDTH // 2 - btn_w // 2
        btn_y = 280
        mouse_x, mouse_y = pygame.mouse.get_pos()
        hover = btn_x <= mouse_x <= btn_x + btn_w and btn_y <= mouse_y <= btn_y + btn_h

        btn_color = BUTTON_HOVER if hover else BUTTON_COLOR
        pygame.draw.rect(self.screen, btn_color,
                         (btn_x, btn_y, btn_w, btn_h), border_radius=12)
        pygame.draw.rect(self.screen, (255, 255, 255),
                         (btn_x, btn_y, btn_w, btn_h), 2, border_radius=12)
        btn_text = self.font_medium.render("按 空格键 开始", True, (255, 255, 255))
        self.screen.blit(btn_text,
                         (btn_x + btn_w // 2 - btn_text.get_width() // 2,
                          btn_y + btn_h // 2 - btn_text.get_height() // 2))

        # 操作说明
        instructions = [
            ("方向键 / AD", "移动"),
            ("空格 / W / 上键", "跳跃（支持二段跳）"),
            ("踩敌人头顶", "消灭敌人"),
            ("收集金币", "获取分数"),
            ("到达旗帜", "通关！"),
        ]

        start_y = 380
        for i, (key, desc) in enumerate(instructions):
            y = start_y + i * 32
            key_text = self.font_small.render(key, True, (150, 200, 255))
            desc_text = self.font_small.render(desc, True, (200, 200, 200))
            self.screen.blit(key_text, (WINDOW_WIDTH // 2 - 170, y))
            self.screen.blit(desc_text, (WINDOW_WIDTH // 2 + 20, y))

        self._draw_decorative_player(WINDOW_WIDTH // 2 + 60, 250)

    def _draw_decorative_player(self, x, y):
        pygame.draw.rect(self.screen, PLAYER_BODY, (x, y, 24, 28), border_radius=4)
        pygame.draw.circle(self.screen, PLAYER_FACE, (x + 12, y + 4), 8)
        pygame.draw.polygon(self.screen, PLAYER_HAT,
                            [(x + 2, y + 1), (x + 4, y - 8),
                             (x + 14, y - 9), (x + 22, y)])
        pygame.draw.circle(self.screen, PLAYER_EYE, (x + 15, y + 3), 3)
        pygame.draw.circle(self.screen, PLAYER_PUPIL, (x + 16, y + 3), 1.5)

    def draw_hud(self):
        # 金币数
        coin_str = f"Coin: {self.score}/{self.total_coins}"
        score_text = self.font_small.render(coin_str, True, UI_COLOR)
        shadow = self.font_small.render(coin_str, True, UI_SHADOW)
        self.screen.blit(shadow, (13, 10))
        self.screen.blit(score_text, (10, 8))

        # 生命（红心）
        life_str = "Life: "
        lives_text = self.font_small.render(life_str, True, UI_COLOR)
        self.screen.blit(lives_text, (WINDOW_WIDTH - 155, 10))
        for i in range(self.player.lives):
            heart_x = WINDOW_WIDTH - 90 + i * 25
            pygame.draw.circle(self.screen, (255, 60, 60), (heart_x, 18), 8)
            pygame.draw.circle(self.screen, (255, 180, 180), (heart_x - 2, 15), 3)

    def draw_background(self):
        # 天空渐变
        for y in range(WINDOW_HEIGHT):
            t = y / WINDOW_HEIGHT
            r = int(SKY_TOP[0] + (SKY_BOTTOM[0] - SKY_TOP[0]) * t)
            g = int(SKY_TOP[1] + (SKY_BOTTOM[1] - SKY_TOP[1]) * t)
            b = int(SKY_TOP[2] + (SKY_BOTTOM[2] - SKY_TOP[2]) * t)
            pygame.draw.line(self.screen, (r, g, b), (0, y), (WINDOW_WIDTH, y))

        cam_x = self.camera.x

        # 远山
        for mountain_x in range(-200, LEVEL_WIDTH + 200, 300):
            mx = mountain_x - cam_x * 0.3
            if -300 < mx < WINDOW_WIDTH + 300:
                h = random.Random(mountain_x).randint(60, 140)
                points = [
                    (mx - 80, WINDOW_HEIGHT),
                    (mx - 30, WINDOW_HEIGHT - h),
                    (mx + 40, WINDOW_HEIGHT - h + 20),
                    (mx + 110, WINDOW_HEIGHT),
                ]
                pygame.draw.polygon(self.screen, (140, 180, 140), points)
                if h > 100:
                    snow_points = [
                        (mx - 30, WINDOW_HEIGHT - h),
                        (mx - 15, WINDOW_HEIGHT - h + 15),
                        (mx + 15, WINDOW_HEIGHT - h + 5),
                    ]
                    pygame.draw.polygon(self.screen, (240, 245, 250), snow_points)

        # 近山
        for mountain_x in range(-100, LEVEL_WIDTH + 200, 250):
            mx = mountain_x - cam_x * 0.6
            if -250 < mx < WINDOW_WIDTH + 250:
                h = random.Random(mountain_x + 999).randint(40, 90)
                points = [
                    (mx - 60, WINDOW_HEIGHT),
                    (mx - 20, WINDOW_HEIGHT - h),
                    (mx + 30, WINDOW_HEIGHT - h + 10),
                    (mx + 80, WINDOW_HEIGHT),
                ]
                pygame.draw.polygon(self.screen, (100, 150, 100), points)

        # 云朵
        for cloud in self.clouds:
            cloud.draw(self.screen, cam_x, parallax=0.4)

    def draw(self):
        self.screen.fill(SKY_TOP)

        if self.state == "MENU":
            self.draw_menu()
            return

        self.draw_background()

        cam_x = self.camera.x

        for plat in self.platforms:
            plat.draw(self.screen, cam_x)

        for spike in self.spikes:
            spike.draw(self.screen, cam_x)

        self.flag.draw(self.screen, cam_x)

        for coin in self.coins:
            coin.draw(self.screen, cam_x)

        for enemy in self.enemies:
            enemy.draw(self.screen, cam_x)

        for p in self.particles:
            p.draw(self.screen, cam_x)

        self.player.draw(self.screen, cam_x)

        self.draw_hud()

        if self.state == "WIN":
            self._draw_overlay("== 通关成功! ==",
                               f"收集了 {self.score} 个金币!",
                               (50, 180, 50),
                               "按 空格键 再来一次")

        if self.state == "GAME_OVER":
            self._draw_overlay("== 游戏结束 ==",
                               f"收集了 {self.score} 个金币",
                               (180, 40, 40),
                               "按 空格键 重新开始")

    def _draw_overlay(self, title, subtitle, color, hint):
        overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
        overlay.set_alpha(160)
        overlay.fill((10, 10, 20))
        self.screen.blit(overlay, (0, 0))

        t = self.font_large.render(title, True, (255, 255, 255))
        ts = self.font_large.render(title, True, UI_SHADOW)
        tx = WINDOW_WIDTH // 2 - t.get_width() // 2
        ty = 200
        self.screen.blit(ts, (tx + 2, ty + 2))
        self.screen.blit(t, (tx, ty))

        s = self.font_medium.render(subtitle, True, (220, 220, 220))
        self.screen.blit(s, (WINDOW_WIDTH // 2 - s.get_width() // 2, ty + 60))

        h = self.font_small.render(hint, True, (180, 180, 180))
        self.screen.blit(h, (WINDOW_WIDTH // 2 - h.get_width() // 2, ty + 110))

    def run(self):
        running = True
        while running:
            running = self.handle_input()
            self.update()
            self.draw()
            pygame.display.flip()
            self.clock.tick(FPS)

        pygame.quit()
        sys.exit()


if __name__ == "__main__":
    game = Game()
    game.run()
