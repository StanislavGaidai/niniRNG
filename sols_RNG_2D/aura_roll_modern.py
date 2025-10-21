"""
Aura Roll - Modern Minimal UI Update

Что сделано в этой версии (по твоим требованиям):
- Современный минималистичный интерфейс: скруглённые кнопки с подсветкой, аккуратная панель.
- Карта тайловая (трава) с водными барьерами; персонаж спавнится на суше (ищем ближайшую сухую клетку).
- Биомы влияют визуально и на шансы выпадения аур (Snowy, Windy, Starfall, Rainy и др.).
- Инвентарь аур: открывается/закрывается кнопкой Auri, есть крестик для закрытия.
  В инвентаре показано: название ауры, редкость ("1 in N"), количество и кнопка надеть/снять.
- Можно одеть/снять ауру — эффект на персонаже и индикация.
- Улучшенные кнопки (auto roll / ROLL / fast roll) с визуалом.
- Ауры получают биом-бафы: некоторые ауры становятся вероятнее в соответствующем биоме.

Запуск: требуется pygame (pip install pygame)
Сохраните этот файл как aura_roll_modern.py и запустите: python aura_roll_modern.py
"""

import pygame
import random
import time
import math
from collections import defaultdict, deque

pygame.init()

# ---- Окно ----
WIDTH, HEIGHT = 1100, 720
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption('Aura Roll — Modern UI')
clock = pygame.time.Clock()
FONT = pygame.font.SysFont('Calibri', 16)
FONT_B = pygame.font.SysFont('Calibri', 20, bold=True)

# ---- Тайлы карты ----
TILE = 32
COLS = 22
ROWS = 14
MAP_X = 220
MAP_Y = 60
MAP_W = COLS * TILE
MAP_H = ROWS * TILE

# ---- Биомы и их визуальные настройки и шансы (base weights multipliers) ----
BIOMES = [
    ('Rainy', 30),
    ('Windy', 25),
    ('Snowy', 22),
    ('Starfall', 6),
    ('Hell', 8),
    ('Null', 6),
    ('Glitch', 3),
]
BIOME_COLORS = {
    'Rainy': {'grass':(70,140,120), 'sky':(100,170,200)},
    'Windy': {'grass':(110,180,140), 'sky':(170,200,230)},
    'Snowy': {'grass':(200,230,230), 'sky':(200,220,240)},
    'Starfall': {'grass':(80,100,130), 'sky':(20,30,60)},
    'Hell': {'grass':(160,80,60), 'sky':(60,20,20)},
    'Null': {'grass':(90,90,100), 'sky':(50,50,70)},
    'Glitch': {'grass':(120,80,150), 'sky':(40,10,80)},
}

BIOME_CHANGE_INTERVAL = 90.0
current_biome = random.choices([b for b,_ in BIOMES], weights=[w for _,w in BIOMES])[0]
last_biome_change = time.time()

# ---- Ауры (1 in N) --- полный список (сокращён для примера - добавь другие при необходимости)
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
    'Permafrost': 24500,
    'Stormal': 30000,
    'Galaxy': 500000,
    'Sailor': 3000000,
    'Zeus': 4500000,
    'Aegis': 825000000,
}

# Цвета аур
AURA_COLORS = {name: (min(255, hash(name) % 200 + 30), (hash(name[::-1])//3) % 200 + 30, (hash(name+name)//7) % 200 + 30) for name in AURAS}
# некоторые переопределения для эстетики
AURA_COLORS.update({'Glacier':(180,230,255),'Wind':(200,240,255),'Comet':(255,240,200),'Sailor':(40,120,200),'Zeus':(220,220,255),'Aegis':(240,245,255)})

# ---- Compute base weights from odds
AURA_NAMES = list(AURAS.keys())
AURA_BASE_WEIGHTS = [1.0/float(AURAS[n]) for n in AURA_NAMES]

# ---- Карта тайлов: 0 grass, 1 water
map_tiles = [[0 for _ in range(COLS)] for _ in range(ROWS)]
# create some ponds
for r in range(2,5):
    for c in range(2,6): map_tiles[r][c] = 1
for r in range(8,11):
    for c in range(10,16): map_tiles[r][c] = 1
for r in range(4,7):
    for c in range(17,20): map_tiles[r][c] = 1

# ---- UI layout ----
AURI_BTN = pygame.Rect(20, 80, 160, 64)
ITEMS_BTN = pygame.Rect(20, 160, 160, 64)
ROLL_BTN = pygame.Rect(WIDTH//2 - 90, HEIGHT - 80, 180, 56)
AUTO_BTN = pygame.Rect(WIDTH//2 - 290, HEIGHT - 78, 160, 52)
FAST_BTN = pygame.Rect(WIDTH//2 + 150, HEIGHT - 78, 160, 52)
INVENTORY_PANEL = pygame.Rect(120, 80, 820, 560)

# ---- Персонаж ----
# spawn on nearest land tile
def find_spawn():
    for r in range(ROWS):
        for c in range(COLS):
            if map_tiles[r][c] == 0:
                x = MAP_X + c*TILE + TILE//2
                y = MAP_Y + r*TILE + TILE//2
                return [x,y]
    return [MAP_X + TILE, MAP_Y + TILE]

player_pos = find_spawn()
PLAYER_R = 14
PLAYER_SPEED = 160

# ---- Инвентарь и состояние ----
inventory = defaultdict(int)
inventory_order = []
equipped = None
inventory_open = False
items_open = False
log_msgs = deque(maxlen=8)

auto_roll = False
fast_roll = False
last_roll = 0
ROLL_COOLDOWN = 1.0

particles = []
active_effects = []

# ---- Helpers ----

def draw_rounded_rect(surf, rect, color, rad=8, border=0, border_color=(0,0,0)):
    """Simple rounded rect by drawing circles at corners"""
    x,y,w,h = rect
    pygame.draw.rect(surf, color, (x+rad, y, w-2*rad, h))
    pygame.draw.rect(surf, color, (x, y+rad, w, h-2*rad))
    pygame.draw.circle(surf, color, (x+rad, y+rad), rad)
    pygame.draw.circle(surf, color, (x+w-rad, y+rad), rad)
    pygame.draw.circle(surf, color, (x+rad, y+h-rad), rad)
    pygame.draw.circle(surf, color, (x+w-rad, y+h-rad), rad)
    if border:
        pygame.draw.rect(surf, border_color, (x+rad, y, w-2*rad, h), border)


def draw_text(surf, text, pos, font=FONT, color=(255,255,255)):
    surf.blit(font.render(text, True, color), pos)


def add_log(msg):
    log_msgs.appendleft(msg)

add_log(f'Biome: {current_biome}')

# ---- Rolling logic with biome adjustments ----

def adjusted_weights_for_biome():
    weights = list(AURA_BASE_WEIGHTS)
    for i,name in enumerate(AURA_NAMES):
        # Snowy boosts Glacier & Permafrost
        if current_biome == 'Snowy' and name in ('Glacier','Permafrost'):
            weights[i] *= 6.0
        if current_biome == 'Windy' and name in ('Wind','Stormal'):
            weights[i] *= 5.0
        if current_biome == 'Starfall' and name in ('Comet','Galaxy'):
            weights[i] *= 7.0
        if current_biome == 'Rainy' and name in ('Sailor','Aquatic','Aquamarine'):
            weights[i] *= 4.0
        if current_biome == 'Glitch' and 'Glitch' in name:
            weights[i] *= 100.0
        if current_biome == 'Hell' and name in ('Rage','Rage Heated'):
            weights[i] *= 5.0
    return weights


def roll_aura():
    weights = adjusted_weights_for_biome()
    choice = random.choices(AURA_NAMES, weights=weights, k=1)[0]
    return choice


def on_obtain(aura):
    inventory[aura] += 1
    add_log(f'Obtained: {aura}  (1 in {AURAS[aura]})')
    update_inventory_order()
    spawn_obtain_particles(aura)
    # cutscene chance
    if random.randint(1,1000) == 1:
        show_cutscene(aura)


def update_inventory_order():
    items = list(inventory.items())
    items.sort(key=lambda x: (AURAS.get(x[0], 0) or 0), reverse=True)
    inventory_order[:] = [n for n,_ in items]

# ---- Particles and visual effects ----

def spawn_obtain_particles(aura):
    c = AURA_COLORS.get(aura, (255,255,255))
    odds = AURAS.get(aura, 1000000)
    rarity = max(1.0, math.log(max(2, odds), 2))
    count = int(12 + min(80, rarity*8))
    for _ in range(count):
        ang = random.random()*math.pi*2
        speed = random.uniform(0.5, 3.0) * (0.6 + rarity/8)
        particles.append({'x':player_pos[0],'y':player_pos[1],'vx':math.cos(ang)*speed,'vy':math.sin(ang)*speed-1.0,'life':random.uniform(0.6,2.0),'color':c,'r':int(2+rarity/3)})
    active_effects.append({'aura':aura,'t':time.time(),'dur':4.0,'rarity':rarity})

# ---- Cutscene ----

def show_cutscene(aura):
    start = time.time()
    dur = 2.0
    col = AURA_COLORS.get(aura,(255,255,255))
    while time.time() - start < dur:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit(); exit()
        t = (time.time() - start)/dur
        screen.fill((0,0,0))
        s = pygame.Surface((WIDTH, HEIGHT))
        s.set_alpha(210)
        s.fill((0,0,0))
        screen.blit(s,(0,0))
        draw_star(screen, WIDTH//2, HEIGHT//2, 64 + 12*math.sin(time.time()*4), 6, time.time()*2.5, col)
        pygame.display.flip()
        clock.tick(60)
    add_log(f'Cutscene: {aura}')


def draw_star(surf,x,y,radius,points,rot,color):
    pts=[]
    for i in range(points*2):
        ang = rot + i*math.pi*2/(points*2)
        rad = radius if i%2==0 else radius*0.45
        pts.append((x+math.cos(ang)*rad,y+math.sin(ang)*rad))
    pygame.draw.polygon(surf,color,pts)

# ---- Collision helper ----

def tile_at(px,py):
    cx = int((px - MAP_X)//TILE)
    cy = int((py - MAP_Y)//TILE)
    if cx<0 or cy<0 or cx>=COLS or cy>=ROWS:
        return 1
    return map_tiles[cy][cx]

# ---- UI drawing helpers ----

def ui_button(rect, txt, active=False, hover=False):
    base = (30,30,40)
    if hover:
        bg = (70,80,95)
    else:
        bg = (50,55,70)
    s = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
    draw_rounded_rect(s, (0,0,rect.w,rect.h), bg, rad=10)
    if active:
        draw_rounded_rect(s, (2,2,rect.w-4,rect.h-4), (100,90,220), rad=8, border=2, border_color=(120,110,240))
    screen.blit(s,(rect.x,rect.y))
    draw_text(screen, txt, (rect.x+12, rect.y+rect.h//2-8), FONT_B, (230,230,230))

# ---- Main loop ----
rolling = False
roll_start = 0
ANIM = 1.6
running = True
while running:
    dt = clock.tick(60)/1000.0
    now = time.time()

    mouse = pygame.mouse.get_pos()
    m_pressed = pygame.mouse.get_pressed()

    for ev in pygame.event.get():
        if ev.type == pygame.QUIT:
            running = False
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button==1:
            mx,my = ev.pos
            if AURI_BTN.collidepoint(mx,my):
                inventory_open = not inventory_open
            elif ITEMS_BTN.collidepoint(mx,my):
                items_open = not items_open
            elif ROLL_BTN.collidepoint(mx,my):
                if now - last_roll >= ROLL_COOLDOWN:
                    rolling = True; roll_start = now; last_roll = now
            elif AUTO_BTN.collidepoint(mx,my):
                auto_roll = not auto_roll
            elif FAST_BTN.collidepoint(mx,my):
                fast_roll = not fast_roll
            elif inventory_open and INVENTORY_PANEL.collidepoint(mx,my):
                # close button top-right
                close_btn = pygame.Rect(INVENTORY_PANEL.x+INVENTORY_PANEL.w-36, INVENTORY_PANEL.y+8, 28,28)
                if close_btn.collidepoint(mx,my):
                    inventory_open = False
                else:
                    # grid click
                    per_row = 6
                    cell_w = (INVENTORY_PANEL.w-40)//per_row
                    cell_h = 64
                    rx = mx - (INVENTORY_PANEL.x+20)
                    ry = my - (INVENTORY_PANEL.y+48)
                    if rx>=0 and ry>=0:
                        col = int(rx // cell_w)
                        row = int(ry // cell_h)
                        idx = row*per_row + col
                        if 0<=idx<len(inventory_order):
                            sel = inventory_order[idx]
                            # toggle equip
                            if equipped == sel:
                                equipped = None; add_log(f'Unequipped: {sel}')
                            else:
                                equipped = sel; add_log(f'Equipped: {sel}')

    # controls W A S D
    keys = pygame.key.get_pressed()
    dx=dy=0
    if keys[pygame.K_w]: dy -=1
    if keys[pygame.K_s]: dy +=1
    if keys[pygame.K_a]: dx -=1
    if keys[pygame.K_d]: dx +=1
    if dx!=0 or dy!=0:
        mag = math.hypot(dx,dy)
        dx/=mag; dy/=mag
        nx = player_pos[0] + dx*PLAYER_SPEED*dt
        ny = player_pos[1] + dy*PLAYER_SPEED*dt
        if tile_at(nx, player_pos[1])==0:
            player_pos[0] = nx
        if tile_at(player_pos[0], ny)==0:
            player_pos[1] = ny

    # auto roll
    if auto_roll and now - last_roll >= ROLL_COOLDOWN:
        rolling = True; roll_start = now; last_roll = now

    # biome change
    if now - last_biome_change >= BIOME_CHANGE_INTERVAL:
        last_biome_change = now
        prev = current_biome
        current_biome = random.choices([b for b,_ in BIOMES], weights=[w for _,w in BIOMES])[0]
        add_log(f'Biome: {prev} -> {current_biome}')

    # roll logic
    if rolling:
        if fast_roll:
            r = roll_aura(); on_obtain(r); rolling = False
        else:
            if now - roll_start >= ANIM:
                r = roll_aura(); on_obtain(r); rolling = False
            else:
                if random.random() < 0.15:
                    ang = random.random()*math.pi*2
                    particles.append({'x':player_pos[0]+random.randint(-6,6),'y':player_pos[1]+random.randint(-6,6),'vx':math.cos(ang)*random.uniform(-1,1),'vy':math.sin(ang)*random.uniform(-1,1)-0.5,'life':random.uniform(0.3,0.9),'color':(200,230,255),'r':2})

    # update particles
    for p in particles[:]:
        p['x'] += p['vx']
        p['y'] += p['vy']
        p['vy'] += 0.06
        p['life'] -= dt
        if p['life']<=0: particles.remove(p)

    for ef in active_effects[:]:
        if time.time() - ef['t'] > ef['dur']: active_effects.remove(ef)

    # ---- draw world ----
    # sky
    sky = BIOME_COLORS.get(current_biome, {'sky':(100,150,200)})['sky']
    screen.fill(sky)

    # map background (grass)
    grass_col = BIOME_COLORS.get(current_biome, {'grass':(90,180,100)})['grass']
    pygame.draw.rect(screen, grass_col, (MAP_X, MAP_Y, MAP_W, MAP_H))
    # tiles
    for r in range(ROWS):
        for c in range(COLS):
            x = MAP_X + c*TILE; y = MAP_Y + r*TILE
            if map_tiles[r][c]==1:
                pygame.draw.rect(screen, (40,120,200), (x,y,TILE,TILE))
                pygame.draw.rect(screen, (20,60,100),(x,y,TILE,TILE),1)
            else:
                # slight texture
                pygame.draw.rect(screen, grass_col, (x,y,TILE,TILE))
                if (r+c)%2==0:
                    pygame.draw.rect(screen, (min(255,grass_col[0]+6),min(255,grass_col[1]+8),min(255,grass_col[2]+6)), (x+2,y+2,6,6))

    # draw player
    pygame.draw.circle(screen, (255,200,210), (int(player_pos[0]), int(player_pos[1])), PLAYER_R)
    pygame.draw.circle(screen, (20,20,20), (int(player_pos[0]), int(player_pos[1])), PLAYER_R, 2)

    # draw equipped aura effects
    if equipped:
        col = AURA_COLORS.get(equipped,(255,255,255))
        odds = AURAS.get(equipped,1000000)
        scale = max(1.0, math.log(max(2, odds),2))
        # halo rings
        for i in range(3):
            pygame.draw.circle(screen, col, (int(player_pos[0]), int(player_pos[1])), int(PLAYER_R + 6 + i*(4+scale)), 2)
        # gentle rotating sparkles
        t = pygame.time.get_ticks()/600.0
        for i in range(int(4+scale//4)):
            ang = t + i*2*math.pi/(4+int(scale//4))
            rx = player_pos[0] + math.cos(ang)*(PLAYER_R+10+scale)
            ry = player_pos[1] + math.sin(ang)*(PLAYER_R+10+scale)
            pygame.draw.circle(screen, col, (int(rx),int(ry)), max(2,int(scale/4)))

    # draw particles
    for p in particles:
        pygame.draw.circle(screen, p['color'], (int(p['x']), int(p['y'])), int(p['r']))

    # UI left buttons
    hover = AURI_BTN.collidepoint(mouse)
    ui_button(AURI_BTN, 'Auri', active=inventory_open, hover=hover)
    hover2 = ITEMS_BTN.collidepoint(mouse)
    ui_button(ITEMS_BTN, 'Items', active=items_open, hover=hover2)

    # bottom buttons
    ui_button(AUTO_BTN, 'Auto Roll', active=auto_roll, hover=AUTO_BTN.collidepoint(mouse))
    ui_button(ROLL_BTN, 'ROLL', hover=ROLL_BTN.collidepoint(mouse))
    ui_button(FAST_BTN, 'Fast Roll', active=fast_roll, hover=FAST_BTN.collidepoint(mouse))

    # show cooldown/progress if rolling
    if rolling and not fast_roll:
        prog = min(1.0, (now - roll_start)/ANIM)
        pygame.draw.rect(screen, (20,20,20), (ROLL_BTN.x, ROLL_BTN.y-12, ROLL_BTN.w, 8))
        pygame.draw.rect(screen, (80,200,255), (ROLL_BTN.x, ROLL_BTN.y-12, int(ROLL_BTN.w*prog), 8))

    # inventory panel
    if inventory_open:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0,0,0,160))
        screen.blit(overlay, (0,0))
        # panel
        pygame.draw.rect(screen, (18,18,22), INVENTORY_PANEL)
        pygame.draw.rect(screen, (90,90,100), INVENTORY_PANEL, 2)
        draw_text(screen, 'Inventory — click item to equip/unequip', (INVENTORY_PANEL.x+16, INVENTORY_PANEL.y+12), FONT_B)
        # close cross
        cx = INVENTORY_PANEL.x + INVENTORY_PANEL.w - 36
        cy = INVENTORY_PANEL.y + 8
        pygame.draw.rect(screen, (40,40,40), (cx,cy,28,28))
        draw_text(screen, 'X', (cx+8,cy+3), FONT_B)
        # grid
        per_row = 6
        cell_w = (INVENTORY_PANEL.w-40)//per_row
        cell_h = 64
        for idx, name in enumerate(inventory_order):
            row = idx//per_row; col = idx%per_row
            x = INVENTORY_PANEL.x + 20 + col*cell_w
            y = INVENTORY_PANEL.y + 48 + row*cell_h
            pygame.draw.rect(screen, (30,30,36), (x,y,cell_w-12,cell_h-8))
            colc = AURA_COLORS.get(name,(220,220,220))
            pygame.draw.circle(screen, colc, (x+34, y+cell_h//2-4), 20)
            draw_text(screen, name, (x+70, y+8), FONT_B)
            draw_text(screen, f'1 in {AURAS.get(name,"?")}', (x+70, y+28), FONT)
            draw_text(screen, f'x{inventory[name]}', (x+cell_w-60, y+8), FONT)
            if equipped == name:
                pygame.draw.rect(screen, (200,200,80), (x,y,cell_w-12,cell_h-8), 2)

    # chat / log at top
    chat_rect = pygame.Rect(220, 12, 820, 36)
    pygame.draw.rect(screen, (14,14,16), chat_rect)
    pygame.draw.rect(screen, (80,80,90), chat_rect, 1)
    draw_text(screen, f'Biome: {current_biome}', (chat_rect.x+8, chat_rect.y+8), FONT_B)
    for i,m in enumerate(list(log_msgs)):
        draw_text(screen, m, (chat_rect.x+200, chat_rect.y+6 + i*14), FONT)

    pygame.display.flip()

pygame.quit()
