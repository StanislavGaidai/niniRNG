"""
Aura Roll - обновлённый дизайн по макету пользователя

Что добавлено в этой версии:
- Интерфейс по твоему макету: слева кнопки Auri и Items, внизу кнопки auto roll / ROLL / fast roll.
- Инвентарь аур открывается/закрывается по кнопке Auri (переключение). При открытом инвентаре фон затемняется.
- Карта реализована как тайловое поле травы с областями воды (барьеры), куда персонаж не может заходить.
- Управление персонажем: W A S D, коллизии с водой.
- Разнообразные визуальные эффекты аур: свечение, искры, звёзды, пар; интенсивность и радиус зависят от редкости (1 in N).
- Экипированная аура отображается на персонаже как ореол и дополнительные частицы. Чем реже — тем больше эффектов.
- Катсцена и лог остаются: при выпадении редкой (>=1/1000) добавляется сообщение в чат, и есть шанс показа короткой катсцены.

Запуск: нужен pygame (pip install pygame). Сохранить файл и запустить python.
"""

import pygame
import random
import time
import math
from collections import defaultdict, deque

pygame.init()

# ---- Окно ----
WIDTH, HEIGHT = 1000, 700
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption('Aura Roll - Revised UI')
clock = pygame.time.Clock()
FONT = pygame.font.SysFont('arial', 16)
BIG = pygame.font.SysFont('arial', 22)

# ---- Тайлы карты ----TILE
TILE_SIZE = 32
MAP_COLS = 20
MAP_ROWS = 12
MAP_X = 200
MAP_Y = 60
MAP_W = MAP_COLS * TILE_SIZE
MAP_H = MAP_ROWS * TILE_SIZE

# ---- Биомы (упрощённо для цвета фона карты) ----
BIOME_COLOR = (80, 200, 255)  # не критично

# ---- Определим карту: 0 = grass, 1 = water/barrier
# Для простоты — создаём поле травы и добавим водяные участки вручную
map_tiles = [[0 for _ in range(MAP_COLS)] for _ in range(MAP_ROWS)]
# Нарисуем 2 пруда-препятствия
for r in range(2,5):
    for c in range(2,6):
        map_tiles[r][c] = 1
for r in range(7,10):
    for c in range(10,16):
        map_tiles[r][c] = 1

# ---- UI-прямоугольники ----
AURI_BTN = pygame.Rect(20, 80, 80, 60)
ITEMS_BTN = pygame.Rect(20, 160, 80, 60)
ROLL_BTN = pygame.Rect(420, 620, 160, 40)  # центр
AUTO_BTN = pygame.Rect(260, 620, 120, 36)
FAST_BTN = pygame.Rect(600, 620, 120, 36)
INVENTORY_PANEL = pygame.Rect(120, 80, 600, 520)
CHAT_RECT = pygame.Rect(20, 20, 920, 40)

# ---- Персонаж ----
player_pos = [MAP_X + TILE_SIZE*4 + TILE_SIZE//2, MAP_Y + TILE_SIZE*3 + TILE_SIZE//2]
PLAYER_R = 14
player_speed = 160  # px/sec

# ---- Ауры (имя -> odds 1 in N) ----
AURAS = {
    'Common': 2,
    'Uncommon': 4,
    'Good': 5,
    'Natural': 8,
    'Rare': 16,
    'Divinus': 32,
    'Crystallized': 64,
    'Rage': 128,
    'Topaz': 150,
    'Glacier': 256,
    'Wind': 300,
    'Ruby': 350,
    'Forbidden': 404,
    'Emerald': 500,
    'Gilded': 512,
    'Ink': 700,
    'Jackpot': 777,
    'Sapphire': 800,
    'Aquamarine': 900,
    'Comet': 12000,
    'Galaxy': 500000,
    'Permafrost': 24500,
    'Sailor': 3000000,
    'Zeus': 4500000,
}

AURA_COLORS = {
    'Common': (200,200,200),
    'Uncommon': (100,200,100),
    'Good': (120,180,220),
    'Rare': (150,100,220),
    'Divinus': (255,200,50),
    'Crystallized': (220,250,255),
    'Rage': (220,60,60),
    'Topaz': (255,200,0),
    'Glacier': (180,230,255),
    'Wind': (200,240,255),
    'Ruby': (200,20,40),
    'Emerald': (20,160,80),
    'Gilded': (230,200,120),
    'Ink': (10,10,20),
    'Jackpot': (255,215,0),
    'Sapphire': (15,82,186),
    'Aquamarine': (127,255,212),
    'Comet': (255,255,200),
    'Galaxy': (100,20,140),
    'Permafrost': (200,240,255),
    'Sailor': (40,120,200),
    'Zeus': (220,220,255),
}

# Precompute names & weights
AURA_NAMES = list(AURAS.keys())
AURA_WEIGHTS = [1.0/float(AURAS[n]) if AURAS[n] else 0.0 for n in AURA_NAMES]

# ---- Инвентарь и состояние UI ----
inventory = defaultdict(int)
inventory_order = []
equipped = None
inventory_open = False
items_open = False
log_msgs = deque(maxlen=6)

auto_roll = False
fast_roll = False
last_roll = 0
ROLL_COOLDOWN = 1.0

# Частицы (глобальные) и эффекты экипированной ауры
particles = []
active_effects = []

# ---- Вспомогательные функции ----

def draw_text(surf, text, pos, font=FONT, color=(255,255,255)):
    surf.blit(font.render(text, True, color), pos)


def add_log(msg):
    log_msgs.appendleft(msg)

add_log('Игра запущена')

# ---- Логика выпадения ауры ----

def roll_aura():
    # Подправим веса случайно (биомы можно добавить позже)
    choice = random.choices(AURA_NAMES, weights=AURA_WEIGHTS, k=1)[0]
    return choice


def on_obtain(aura):
    inventory[aura] += 1
    add_log(f'Выпала: {aura} (1 in {AURAS[aura]})')
    update_inventory_order()
    spawn_obtain_effect(aura)
    # шанс редкой катсцены
    if random.randint(1,1000) == 1:
        show_cutscene(aura)


def update_inventory_order():
    items = list(inventory.items())
    items.sort(key=lambda x: (AURAS.get(x[0], 0) or 0), reverse=True)
    inventory_order[:] = [n for n,_ in items]

# ---- Частицы и эффекты аур ----

def spawn_obtain_effect(aura):
    color = AURA_COLORS.get(aura, (255,255,255))
    odds = AURAS.get(aura, 1000000)
    rarity_scale = max(1.0, math.log(max(2, odds), 2))  # чем больше odds, тем крупнее эффект
    count = int(20 * min(5, rarity_scale))
    radius = int(30 * min(6, rarity_scale))
    for i in range(count):
        ang = random.random() * math.pi*2
        speed = random.uniform(1, 3) * (0.5 + rarity_scale/6)
        particles.append({
            'x': player_pos[0], 'y': player_pos[1],
            'vx': math.cos(ang)*speed, 'vy': math.sin(ang)*speed - 1.0,
            'life': random.uniform(0.8, 2.0) * (0.5+rarity_scale/6),
            'color': color, 'r': int(3 + rarity_scale/2)
        })
    # добавим эффект вокруг персонажа, длительностью
    active_effects.append({'aura': aura, 'time': time.time(), 'duration': 4.0, 'rarity_scale': rarity_scale})

# ---- Катсцена ----

def show_cutscene(aura):
    start = time.time()
    dur = 2.0
    color = AURA_COLORS.get(aura, (255,255,255))
    while time.time() - start < dur:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit(); exit()
        t = (time.time() - start) / dur
        screen.fill((0,0,0))
        s = pygame.Surface((WIDTH, HEIGHT))
        s.set_alpha(180)
        s.fill((0,0,0))
        screen.blit(s, (0,0))
        # звезда
        draw_star(screen, WIDTH//2, HEIGHT//2, 60 + 20*math.sin(time.time()*4), 6, time.time()*3, color)
        pygame.display.flip()
        clock.tick(60)
    add_log(f'Катсцена: {aura}')


def draw_star(surf, x, y, radius, points, rot, color):
    pts = []
    for i in range(points*2):
        ang = rot + i * math.pi*2/(points*2)
        r = radius if i%2==0 else radius*0.45
        pts.append((x + math.cos(ang)*r, y + math.sin(ang)*r))
    pygame.draw.polygon(surf, color, pts)

# ---- Коллизия с водой ----

def is_solid(px, py):
    cx = int((px - MAP_X) // TILE_SIZE)
    cy = int((py - MAP_Y) // TILE_SIZE)
    if cx < 0 or cy < 0 or cx >= MAP_COLS or cy >= MAP_ROWS:
        return True
    return map_tiles[cy][cx] == 1

# ---- UI helper ----

def draw_button(rect, text, active=False):
    pygame.draw.rect(screen, (250,250,250), rect)
    pygame.draw.rect(screen, (30,30,30), rect, 3)
    draw_text(screen, text, (rect.x+8, rect.y+12), BIG, (10,10,10))
    if active:
        pygame.draw.rect(screen, (255,200,50), rect, 3)

# ---- Основной цикл ----
rolling = False
roll_start = 0
ANIM = 1.8
running = True
while running:
    dt = clock.tick(60) / 1000.0
    now = time.time()

    for ev in pygame.event.get():
        if ev.type == pygame.QUIT:
            running = False
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            mx,my = ev.pos
            if AURI_BTN.collidepoint(mx,my):
                inventory_open = not inventory_open
            elif ITEMS_BTN.collidepoint(mx,my):
                items_open = not items_open
            elif ROLL_BTN.collidepoint(mx,my):
                if now - last_roll >= ROLL_COOLDOWN:
                    rolling = True
                    roll_start = now
                    last_roll = now
            elif AUTO_BTN.collidepoint(mx,my):
                auto_roll = not auto_roll
            elif FAST_BTN.collidepoint(mx,my):
                fast_roll = not fast_roll
            else:
                # если инвентарь открыт, проверим клики по нему
                if inventory_open and INVENTORY_PANEL.collidepoint(mx,my):
                    relx = mx - INVENTORY_PANEL.x
                    rely = my - INVENTORY_PANEL.y
                    per_row = 6
                    cell_w = INVENTORY_PANEL.width // per_row
                    cell_h = 48
                    col = int(relx // cell_w)
                    row = int((rely-32) // cell_h)
                    idx = row * per_row + col
                    if 0 <= idx < len(inventory_order):
                        sel = inventory_order[idx]
                        if inventory[sel] > 0:
                            equipped = sel
                            add_log(f'Надета: {sel}')

    # движение персонажа (кс контролем коллизий)
    keys = pygame.key.get_pressed()
    dx = dy = 0
    if keys[pygame.K_w]: dy -= 1
    if keys[pygame.K_s]: dy += 1
    if keys[pygame.K_a]: dx -= 1
    if keys[pygame.K_d]: dx += 1
    if dx != 0 or dy != 0:
        length = math.hypot(dx,dy)
        if length != 0:
            dx /= length; dy /= length
        nx = player_pos[0] + dx * player_speed * dt
        ny = player_pos[1] + dy * player_speed * dt
        # проверим коллизию: два этапа
        if not is_solid(nx, player_pos[1]):
            player_pos[0] = nx
        if not is_solid(player_pos[0], ny):
            player_pos[1] = ny

    # авто-ролл
    if auto_roll and now - last_roll >= ROLL_COOLDOWN:
        rolling = True
        roll_start = now
        last_roll = now

    # обработка ролла
    if rolling:
        if fast_roll:
            r = roll_aura()
            on_obtain(r)
            rolling = False
        else:
            if now - roll_start >= ANIM:
                r = roll_aura()
                on_obtain(r)
                rolling = False
            else:
                # во время анимации можно генерировать визуальные частицы
                if random.random() < 0.2:
                    ang = random.random()*math.pi*2
                    particles.append({'x': player_pos[0]+random.randint(-6,6), 'y': player_pos[1]+random.randint(-6,6), 'vx': math.cos(ang)*random.uniform(-2,2), 'vy': math.sin(ang)*random.uniform(-2,2)-1.0, 'life': random.uniform(0.4,1.0), 'color': (220,255,255), 'r':2})

    # обновляем частицы
    for p in particles[:]:
        p['x'] += p['vx']
        p['y'] += p['vy']
        p['vy'] += 0.06
        p['life'] -= dt
        if p['life'] <= 0:
            particles.remove(p)

    # очистка устаревших эффектов
    for ef in active_effects[:]:
        if time.time() - ef['time'] > ef['duration']:
            active_effects.remove(ef)

    # ---- Рисование UI и мира ----
    screen.fill((40,40,50))

    # фон карты (травяной)
    pygame.draw.rect(screen, (80,180,90), (MAP_X, MAP_Y, MAP_W, MAP_H))
    # нарисуем тайлы травы (легкий шум)
    for r in range(MAP_ROWS):
        for c in range(MAP_COLS):
            x = MAP_X + c*TILE_SIZE
            y = MAP_Y + r*TILE_SIZE
            if map_tiles[r][c] == 1:
                pygame.draw.rect(screen, (40,120,200), (x,y,TILE_SIZE,TILE_SIZE))
                pygame.draw.rect(screen, (10,50,80), (x,y,TILE_SIZE,TILE_SIZE),2)
            else:
                # немного текстуры травы
                pygame.draw.rect(screen, (80,180,90), (x,y,TILE_SIZE,TILE_SIZE))
                pygame.draw.rect(screen, (60,160,70), (x+2,y+2,6,6))

    # персонаж
    pygame.draw.circle(screen, (255,180,200), (int(player_pos[0]), int(player_pos[1])), PLAYER_R)
    pygame.draw.circle(screen, (0,0,0), (int(player_pos[0]), int(player_pos[1])), PLAYER_R, 2)

    # эффект экипированной ауры
    if equipped:
        col = AURA_COLORS.get(equipped, (255,255,255))
        odds = AURAS.get(equipped, 1000000)
        scale = max(1.0, math.log(max(2, odds),2))
        # ореол: несколько кругов
        for i in range(3):
            pygame.draw.circle(screen, col, (int(player_pos[0]), int(player_pos[1])), int(PLAYER_R + 6 + i*int(4*min(4,scale))), 2)
        # дополнительные частицы при наличии активного эффекта
        for ef in active_effects:
            if ef['aura'] == equipped:
                # создаём несколько динамических частиц
                for _ in range(int(1+scale/2)):
                    ang = random.random()*2*math.pi
                    r = PLAYER_R + random.uniform(6, 10 + scale*2)
                    particles.append({'x': player_pos[0] + math.cos(ang)*r, 'y': player_pos[1] + math.sin(ang)*r, 'vx': math.cos(ang)*random.uniform(-0.6,0.6), 'vy': math.sin(ang)*random.uniform(-0.6,0.6), 'life': random.uniform(0.6,1.6), 'color': col, 'r': int(2+scale/3)})

    # рисуем частицы
    for p in particles:
        pygame.draw.circle(screen, p['color'], (int(p['x']), int(p['y'])), int(p['r']))

    # UI-кнопки слева
    draw_button(AURI_BTN, 'Auri', inventory_open)
    draw_button(ITEMS_BTN, 'Items', items_open)

    # нижние кнопки
    draw_button(AUTO_BTN, 'auto roll', auto_roll)
    draw_button(ROLL_BTN, 'ROLL', False)
    draw_button(FAST_BTN, 'fast roll', fast_roll)

    # если инвентарь открыт — затемнить фон и показать панель
    if inventory_open:
        overlay = pygame.Surface((WIDTH, HEIGHT))
        overlay.set_alpha(160)
        overlay.fill((0,0,0))
        screen.blit(overlay, (0,0))

        pygame.draw.rect(screen, (20,20,30), INVENTORY_PANEL)
        pygame.draw.rect(screen, (180,180,180), INVENTORY_PANEL, 3)
        draw_text(screen, 'Inventory (click to equip)', (INVENTORY_PANEL.x+10, INVENTORY_PANEL.y+6), BIG)
        # grid
        per_row = 6
        cell_w = INVENTORY_PANEL.width // per_row
        cell_h = 48
        for idx, name in enumerate(inventory_order):
            row = idx // per_row
            col = idx % per_row
            x = INVENTORY_PANEL.x + col * cell_w + 6
            y = INVENTORY_PANEL.y + 32 + row * cell_h
            pygame.draw.rect(screen, (30,30,40), (x,y,cell_w-12,cell_h-8))
            clr = AURA_COLORS.get(name, (220,220,220))
            pygame.draw.circle(screen, clr, (x+24, y+cell_h//2 - 4), 16)
            draw_text(screen, f'{name} x{inventory[name]}', (x+56, y+8), FONT)
            if name == equipped:
                pygame.draw.rect(screen, (255,200,50), (x,y,cell_w-12,cell_h-8), 2)

    # чат
    pygame.draw.rect(screen, (10,10,10), CHAT_RECT)
    pygame.draw.rect(screen, (120,120,120), CHAT_RECT, 2)
    draw_text(screen, 'Chat / Log:', (CHAT_RECT.x+6, CHAT_RECT.y+6), FONT)
    for i,m in enumerate(list(log_msgs)):
        draw_text(screen, m, (10 + 6 + i*0, CHAT_RECT.y + 20 + i*14), FONT)

    pygame.display.flip()

pygame.quit()
