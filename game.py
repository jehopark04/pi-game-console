import time, random
import board, digitalio
from PIL import Image, ImageDraw, ImageFont
from adafruit_rgb_display import st7789
from data import STAGES, INVEST_30, STARTUP_40, ENDINGS
from sprites import SCALE, BODY, BABY, PALETTES, AGE_SPRITE
import army

W = H = 240
FPS = 20
FONT = ImageFont.truetype("assets/fonts/Galmuri11.ttf", 12)
FONT_BIG = ImageFont.truetype("assets/fonts/Galmuri11.ttf", 24)

cs  = digitalio.DigitalInOut(board.CE0)
dc  = digitalio.DigitalInOut(board.D25)
rst = digitalio.DigitalInOut(board.D24)

bl = digitalio.DigitalInOut(board.D26)
bl.switch_to_output()
bl.value = True

spi = board.SPI()
disp = st7789.ST7789(spi, width=W, height=H, rotation=180, y_offset=80,
                     cs=cs, dc=dc, rst=rst, baudrate=24000000)

def btn(pin):
    d = digitalio.DigitalInOut(pin)
    d.direction = digitalio.Direction.INPUT
    d.pull = digitalio.Pull.UP
    return d

UP, DOWN = btn(board.D17), btn(board.D22)
LEFT, RIGHT = btn(board.D27), btn(board.D23)
CENTER = btn(board.D4)
BTN_A, BTN_B = btn(board.D5), btn(board.D6)

img = Image.new("RGB", (W, H))
draw = ImageDraw.Draw(img)

scene = "title"
prev_a = False
PW, PH = 8 * SCALE, 12 * SCALE   # 캐릭터 크기 (24x36)
SPEED = 4            # 한 프레임에 움직이는 픽셀 수
px, py = 8, 130      # 캐릭터 왼쪽 위 좌표
age = 0
UP_DOOR   = (150, 50, 232, 120)    # (왼, 위, 오른, 아래)
DOWN_DOOR = (150, 160, 232, 230)
INVEST_DOORS = ((150, 46, 232, 82), (150, 118, 232, 154), (150, 190, 232, 224))   # 투자 종목 문 3개
choices = {}         # 나이: 고른 선택지 이름
picked = None        # 방금 고른 선택지 (결과 화면에 보여 줄 것)
success = {}         # 확률 선택의 성공 여부 {30: True, 40: False}

def move_player():
    global px, py
    if not LEFT.value:
        px -= SPEED
    if not RIGHT.value:
        px += SPEED
    if not UP.value:
        py -= SPEED
    if not DOWN.value:
        py += SPEED
    px = max(0, min(W - PW, px))
    py = max(40, min(H - PH, py))   # 위쪽 40칸은 글자 자리

def draw_player():
    name = AGE_SPRITE.get(age, "worker")
    grid = BABY if name == "baby" else BODY
    colors = PALETTES[name]
    for row, line in enumerate(grid):
        for col, ch in enumerate(line):
            if ch in colors:
                x, y = px + col * SCALE, py + row * SCALE
                draw.rectangle((x, y, x + SCALE - 1, y + SCALE - 1), fill=colors[ch])

def draw_background():
    draw.rectangle((0, 0, W, H), fill=(25, 30, 60))        # 하늘
    draw.rectangle((0, 40, W, 42), fill=(80, 80, 120))     # 글자 영역 구분선
    draw.rectangle((0, 226, W, H), fill=(60, 45, 30))      # 땅

def draw_door(door, label):
    x1, y1, x2, y2 = door
    draw.rectangle(door, fill=(110, 70, 35), outline=(60, 35, 15), width=3)
    draw.ellipse((x2 - 14, (y1 + y2) // 2 - 3, x2 - 8, (y1 + y2) // 2 + 3), fill=(255, 215, 0))
    draw.text(((x1 + x2) // 2, (y1 + y2) // 2), label, font=FONT, fill=(255, 255, 255), anchor="mm")

def hit(door):
    x1, y1, x2, y2 = door
    return px < x2 and px + PW > x1 and py < y2 and py + PH > y1

def stage_data():
    if age == 30 and choices.get(30) == "투자":
        return INVEST_30
    if age == 40 and choices.get(27) == "창업":
        return STARTUP_40
    return STAGES.get(age)

def stage_doors():   # (문 위치, 선택지) 목록
    st = stage_data()
    if "mid" in st:   # 투자 종목은 문이 3개
        return list(zip(INVEST_DOORS, (st["up"], st["mid"], st["down"])))
    return [(UP_DOOR, st["up"]), (DOWN_DOOR, st["down"])]

def is_blocked(choice):   # 투자에 실패했으면 40살 사업 문은 막힘
    return age == 40 and "fail" in choice and success.get(30) is False

def stock_crashed():      # 급등주 실패
    return choices.get(30) == "급등주" and success.get(30) is False

def choose(choice):
    global scene, picked
    choices[age] = choice["label"]
    picked = choice
    if "fail" in choice:                                  # 투자, 사업은 확률로 정함
        rate = 0.5
        if success.get(30):                               # 사업: 투자에 성공했으면 확률 증가
            rate += 0.2 if choices[30] == "급등주" else 0.1
        rate = choice.get("rate", rate)                   # 투자: 종목마다 정해진 확률
        success[age] = random.random() < rate
    scene = "result"

def next_stage():
    global age, scene, px, py
    px, py = 8, 130
    if stock_crashed():      # 급등주 실패면 바로 엔딩
        scene = "ending"
        return
    if picked["next"] is None or (age == 40 and not success.get(40, True)):   # 사업 실패면 바로 엔딩
        scene = "ending"
        return
    age = picked["next"]
    scene = "stage"
    if age == 22:
        scene = "army"
        army.start()

def draw_title():
    draw.rectangle((0, 0, W, H), fill=(10, 10, 25))
    draw.text((W // 2, 90), "자수성가", font=FONT_BIG, fill=(255, 215, 0), anchor="mm")
    draw.text((W // 2, 170), "A 버튼을 눌러 시작", font=FONT, fill=(200, 200, 200), anchor="mm")

def draw_baby():
    draw_background()
    draw.text((8, 8), "0살", font=FONT, fill=(255, 255, 255))
    draw.text((8, 28), "중산층 가정에서 태어났다", font=FONT, fill=(255, 255, 255))
    draw_player()

def draw_stage():
    draw_background()
    draw.text((8, 8), f"{age}살", font=FONT, fill=(255, 255, 255))
    st = stage_data()
    if st:
        draw.text((8, 24), st["text"], font=FONT, fill=(255, 255, 255))
        for door, choice in stage_doors():
            draw_door(door, choice["label"])
            if "info" in choice:     # 투자 종목은 문 아래에 금액과 확률
                draw.text((door[2], door[3] + 2), choice["info"], font=FONT, fill=(255, 215, 0), anchor="ra")
            if is_blocked(choice):   # 막힌 문은 X 표시
                x1, y1, x2, y2 = door
                draw.line((x1, y1, x2, y2), fill=(255, 60, 60), width=5)
                draw.line((x1, y2, x2, y1), fill=(255, 60, 60), width=5)
    draw_player()

def draw_result():
    draw.rectangle((0, 0, W, H), fill=(10, 10, 25))
    draw.text((W // 2, 80), f"{age}살의 선택: {picked['label']}", font=FONT, fill=(255, 215, 0), anchor="mm")
    if success.get(age, True):
        draw.text((W // 2, 120), picked["result"], font=FONT, fill=(255, 255, 255), anchor="mm")
    else:
        draw.text((W // 2, 120), picked["fail"], font=FONT, fill=(255, 80, 80), anchor="mm")
    draw.text((W // 2, 200), "A: 다음으로", font=FONT, fill=(200, 200, 200), anchor="mm")

def draw_army():
    draw_background()
    draw.text((8, 8), "22살 군대", font=FONT, fill=(255, 255, 255))
    draw.text((8, 24), "총알을 피해 오른쪽 끝까지!", font=FONT, fill=(255, 255, 255))
    draw.text((W - 8, 8), "♥" * army.hearts, font=FONT, fill=(255, 60, 60), anchor="ra")
    for x, y in army.bullets:
        draw.rectangle((x, y, x + army.SIZE, y + army.SIZE), fill=(255, 220, 0))
    if not army.is_safe() or int(time.monotonic() * 10) % 2:   # 무적일 때는 깜빡이기
        draw_player()

def draw_gameover():
    draw.rectangle((0, 0, W, H), fill=(40, 0, 0))
    draw.text((W // 2, 100), "GAME OVER", font=FONT_BIG, fill=(255, 60, 60), anchor="mm")
    draw.text((W // 2, 170), "A: 처음으로", font=FONT, fill=(200, 200, 200), anchor="mm")

def ending_type():
    if stock_crashed():                      # 30살 급등주 실패
        return "poor_stock"
    if success.get(40) is False:             # 40살 사업 실패
        return "poor"
    if choices.get(60) == "계속 일하기":      # 60살 이후 계속 일하기
        return "broken"
    if success.get(40):                      # 40살 사업 성공 + 은퇴
        return "rich"
    return "happy"                           # 40살 현상 유지 + 은퇴

def draw_ending():
    e = ENDINGS[ending_type()]
    draw.rectangle((0, 0, W, H), fill=(10, 10, 25))
    draw.text((W // 2, 80), e["title"], font=FONT_BIG, fill=e["color"], anchor="mm")
    draw.text((W // 2, 130), e["lines"][0], font=FONT, fill=(255, 255, 255), anchor="mm")
    draw.text((W // 2, 150), e["lines"][1], font=FONT, fill=(255, 255, 255), anchor="mm")
    draw.text((W // 2, 210), "A: 처음으로", font=FONT, fill=(200, 200, 200), anchor="mm")

while True:
    now = time.monotonic()

    a = not BTN_A.value          # 누르면 LOW라서 반전
    a_pressed = a and not prev_a  # 이번 프레임에 처음 눌림
    prev_a = a

    if scene == "title" and a_pressed:
        scene = "baby"
    elif scene == "baby":
        move_player()
        if px >= W - PW:          # 오른쪽 끝에 닿으면
            scene = "stage"
            age = 15
            px, py = 8, 130
    elif scene == "stage":
        old = px, py
        move_player()
        for door, choice in stage_doors():
            if hit(door):
                if is_blocked(choice):
                    px, py = old      # 막힌 문은 못 들어감
                else:
                    choose(choice)
                break
    elif scene == "result" and a_pressed:
        next_stage()
    elif scene == "army":
        move_player()
        army.update(px, py, PW, PH)
        if army.hearts <= 0:
            scene = "gameover"
        elif px >= W - PW:                    # 오른쪽 끝까지 가면 통과
            scene = "stage"
            age = 30 if choices.get(20) == "바로 취업" else 27
            px, py = 8, 130
    elif scene == "gameover" and a_pressed:
        scene = "title"
        age = 0
        px, py = 8, 130
        choices.clear()
        success.clear()
    elif scene == "ending" and a_pressed:
        scene = "title"
        age = 0
        choices.clear()
        success.clear()

    if scene == "title":
        draw_title()
    elif scene == "baby":
        draw_baby()
    elif scene == "stage":
        draw_stage()
    elif scene == "result":
        draw_result()
    elif scene == "army":
        draw_army()
    elif scene == "gameover":
        draw_gameover()
    elif scene == "ending":
        draw_ending()
    disp.image(img)

    time.sleep(max(0, 1 / FPS - (time.monotonic() - now)))
