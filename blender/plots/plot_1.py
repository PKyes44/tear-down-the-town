"""부지 1 "낡은 마구간" 생성기 (CLAUDE.md 5장 산출물 중 데이터 3종 + 잔해).

  python -I blender/plots/plot_1.py          -> export/plots/plot_1/{old,new_A,plot,parts}.json, export/town/rubble_1.json

순수 Python (bpy 불필요). 시드 고정이라 다시 돌리면 같은 결과.
폐허(old)와 재건 A(new_A)는 같은 마구간 생성기에서 나온다: 폐허 = 같은 건물을 aging.py 로 무너뜨린 것.
블록 수: old 정확히 TARGET_OLD 개 (CLAUDE.md 3장 곡선의 부지 1 값).
폐허 블록 집합 = 재건 A 블록 집합 (철거한 블록 그대로 재건, 2026-12-17 결정). 잔해는 길막 + 여분.
"""
import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "blender" / "lib"))
from grid import Block, Grid, save_json  # noqa: E402
import aging  # noqa: E402
import structure as st  # noqa: E402
import parts as parts_lib  # noqa: E402

TARGET_OLD = 1168
FW, FD = 42, 38                 # 부지 격자 (칸) = 약 8.0 x 7.2 m
W, D = 26, 32                   # 건물 바깥 치수 (칸). D 는 짝수 (지붕 경사가 2칸씩)
X0, Y0 = (FW - W) // 2, 6       # 앞(-y)에 마당·길 6칸
X1, Y1 = X0 + W - 1, Y0 + D - 1
WALL = 11                       # 벽 단수 (약 2.5 m)
DH = WALL - 2                   # 문 꼭대기 단 (아치 계단 3단 포함)
WL0, WL1 = 4, 6                 # 옆 창 단 범위
WYS = [Y0 + 3 + 6 * i for i in range((D - 6) // 6)]  # 옆 창 y 시작
NEW_DIMS = (24, 28, 10)          # 재건 A: 폐허보다 조금 작게 (공급 > 수요)


def set_dims(w, d, wall):
    """마구간 치수를 바꾼다 (barn() 이 모듈 전역값을 쓴다)."""
    global W, D, X0, Y0, X1, Y1, WALL, DH, WYS
    W, D, WALL = w, d, wall
    X0, Y0 = (FW - W) // 2, 6
    X1, Y1 = X0 + W - 1, Y0 + D - 1
    DH = WALL - 2
    WYS = [Y0 + 3 + 6 * i for i in range((D - 6) // 6)]


AGING_SEED = 5
RUBBLE_SURPLUS = {"2x4:gray": 40, "2x3:gray": 20}   # 잔해: 길막 역할. 재건에는 필요 없는 여분 블록

class B:
    def __init__(s, pref=None): s.g=Grid(); s.steps=[]; s.pref=pref  # pref: 남은 수요 Counter (있으면 그 블록을 먼저 고른다)
    def put(s,t,x,y,L,rot,c):
        b=Block(len(s.steps),t,c,(x,y,L),rot); s.g.place(b); s.steps.append(b)
        if s.pref is not None: s.pref[f"{t}:{c}"]-=1
    def occ(s,x,y,L): return (x,y,L) in s.g.occ
    def fill(s,cells,L,c,opts,mix=False):
        rr=random.Random(L*7919+len(s.steps))
        for (x,y) in sorted(cells):
            if s.occ(x,y,L): continue
            o=list(opts)
            if mix:
                big=[q for q in o if q[0] not in ('1x1',)]
                rr.shuffle(big); o=big+[q for q in o if q[0]=='1x1']
                if s.pref is not None:
                    o.sort(key=lambda q: s.pref[f"{q[0]}:{c}"] <= 0)
            for t,rot in o:
                b=Block(-1,t,c,(x,y,L),rot)
                if all(cc in cells and not s.occ(cc[0],cc[1],L) for cc in b.cells()):
                    s.put(t,x,y,L,rot,c); break
WOPT=[('2x6',0),('2x6',90),('2x4',0),('2x4',90),('2x3',0),('2x3',90),('1x6',0),('1x6',90),('1x4',0),('1x4',90),('1x3',0),('1x3',90),('1x2',0),('1x2',90),('1x1',0)]
def barn(trim, wall='red', roof='brown', extras=True, pref=None, target=None):
    s=B(pref)
    ring={(x,y) for x in range(X0,X1+1) for y in range(Y0,Y1+1) if x<X0+2 or x>X1-2 or y<Y0+2 or y>Y1-2}
    corners={(x,y) for (x,y) in ring if (x<X0+2 or x>X1-2) and (y<Y0+2 or y>Y1-2)}
    dx=X0+W//2-4
    door={(x,y) for x in range(dx,dx+8) for y in range(Y0,Y0+2)}
    dframe={(x,y) for x in (dx-1,dx+8) for y in range(Y0,Y0+2)}
    wins=[]
    archs=[]
    for wy in WYS:
        wins.append({(x,y) for x in list(range(X0,X0+2))+list(range(X1-1,X1+1)) for y in range(wy,wy+4)})
        archs.append(wy-1)
    s.fill(ring,0,'gray',[('2x3',0),('2x3',90),('2x2',0),('2x4',0),('2x4',90),('1x2',0),('1x2',90),('1x1',0)],mix=True)
    for L in range(1,WALL+1):
        cells=set(ring)
        step={DH-2:1,DH-1:2,DH:3}.get(L,0) if L<=DH else 99
        dopen={(x,y) for x in range(dx+step,dx+8-step) for y in range(Y0,Y0+2)} if step<4 else set()
        cells-=dopen
        if WL0<=L<=WL1:
            for w in wins: cells-=w
        s.fill(corners,L,trim,[('2x2',0)])
        fr=set()
        if dopen:
            xs=[x for x,_ in dopen]
            fr={(x,y) for x in (min(xs)-1,max(xs)+1) for y in range(Y0,Y0+2)}
            if L>=DH-2: fr|={(x,y) for x in range(min(xs)-2,min(xs)) for y in range(Y0,Y0+2)}|{(x,y) for x in range(max(xs)+1,max(xs)+3) for y in range(Y0,Y0+2)}
        elif L==DH+1: fr={(x,y) for x in range(dx+2,dx+6) for y in range(Y0,Y0+2)}
        s.fill(fr&cells,L,trim,[('2x2',0),('2x4',90),('1x2',90),('1x2',0),('1x1',0)])
        if L==WL1+1:
            for ay in archs:
                for ax in (X0,X0+1,X1-1,X1):
                    if all(not s.occ(ax,y,L) for y in range(ay,ay+6)): s.put('arch6',ax,ay,L,0,trim)
        if L in (3,):  # 창 아래 가로 띠
            band=set()
            for w in wins:
                ys=[y for _,y in w]; band|={(x,y) for (x,y) in ring if (x<X0+2 or x>X1-2) and min(ys)-1<=y<=max(ys)+1}
            s.fill(band&cells,L,trim,[('2x4',0),('2x2',0),('1x2',0),('1x2',90)])
        if L%2:
            for (x,y) in [(X0,Y0+2),(X1-1,Y0+2),(X0+2,Y0),(X0+2,Y1-1)]:
                if (x,y) in cells and not s.occ(x,y,L): s.put('1x1',x,y,L,0,wall)
        s.fill(cells,L,wall,WOPT,mix=True)
    # roof: ridge along y, slopes step 1 cell/layer in x
    L=WALL+1; k=0
    while True:
        xl=X0+k; xr=X1-1-k
        if xr-xl<2: break
        rq=random.Random(L)
        for y in range(Y0,Y1+1,2):
            for xx,rt in ((xl,270),(xr,90)):
                if rq.random()<0.4:
                    s.put('slope12',xx,y,L,rt,roof); s.put('slope12',xx,y+1,L,rt,roof)
                else:
                    s.put('slope',xx,y,L,rt,roof)
        gab={(x,y) for x in range(xl+2,xr) for y in (Y0,Y0+1,Y1-1,Y1)}
        hay={(x,y) for x in range(X0+W//2-2,X0+W//2+2) for y in (Y0,Y0+1)}
        if WALL+3<=L<=WALL+4: gab-=hay
        if L==WALL+5: gab-={(x,y) for x in range(X0+W//2-1,X0+W//2+1) for y in (Y0,Y0+1)}
        if L==WALL+6: s.fill(gab&{(x,y) for x in range(X0+W//2-2,X0+W//2+2) for y in (Y0,Y0+1)},L,trim,[('2x4',90),('1x2',90)])
        if WALL+3<=L<=WALL+4: s.fill({(x,y) for x in (X0+W//2-3,X0+W//2+2) for y in (Y0,Y0+1)}&gab,L,trim,[('1x2',0)])
        if L==WALL+5: s.fill({(x,y) for x in (X0+W//2-3,X0+W//2-2,X0+W//2+1,X0+W//2+2) for y in (Y0,Y0+1)}&gab,L,trim,[('2x2',0),('1x2',0)])
        s.fill(gab,L,wall,WOPT,mix=True)
        L+=1;k+=1
    s.fill({(x,y) for x in range(xl,xr+2) for y in range(Y0,Y1+1)},L,trim,[('2x6',0),('2x4',0),('1x2',0),('2x2',0)])
    if extras:
        r=random.Random(2)
        # 울타리: 흰 기둥 3단, 갈색 가로대
        for side in (X0-6,X1+5):
            for y in range(Y0,Y1-4,6):
                for LL in range(0,2): s.put('column',side,y,LL,0,trim)
                s.put('1x6',side,y,2,0,'brown')
            s.put('column',side,y+6,0,0,trim); s.put('column',side,y+6,1,0,trim); s.put('1x1',side,y+6,2,0,'brown')
        # 건초더미
        for (x,y) in [(X0-4,Y0-4),(X0-2,Y0-4),(X0-3,Y0-4)]:
            pass
        for (x,y,LL) in [(dx-6,Y0-4,0),(dx-4,Y0-4,0),(dx-5,Y0-4,1),(dx+11,Y0-4,0),(dx+11,Y0-2,0)]:
            if True:
                s.put('2x3',x,y,LL,90,'yellow') if all(not s.occ(cx,cy,LL) for cx,cy in Block(0,'2x3','yellow',(x,y,LL),90).cells()) else None
        # 문 앞 자갈길
        s.fill({(x,y) for x in range(dx,dx+8) for y in range(0,Y0)},0,'gray',[('2x3',0),('2x2',0),('1x3',90),('1x2',0),('1x1',0)],mix=True)
        # 풀밭 띠
        grass={(x,y) for x in list(range(X0-3,X0))+list(range(X1+1,X1+4)) for y in range(Y0+1,Y1)}
        for (x,y) in sorted(grass):
            if r.random()<0.18 and not s.occ(x,y,0): s.put('1x1',x,y,0,0,'green')
        if target:  # 풀(1x1 초록) 개수로 총 블록 수를 정확히 맞춘다
            free=[c for c in sorted(grass) if not s.occ(c[0],c[1],0)]
            while len(s.steps) < target and free:
                x,y=free.pop(r.randrange(len(free))); s.put('1x1',x,y,0,0,'green')
            while len(s.steps) > target:
                gb=[b for b in s.steps if b.type=='1x1' and b.color=='green']
                if not gb: raise SystemExit('target too small')
                vic=gb[-1]; s.g.remove(vic.id); s.steps.remove(vic)
    return s


def build_new_a():
    set_dims(*NEW_DIMS)
    a = barn("white", target=TARGET_OLD)
    order = sorted(a.steps, key=lambda b: (b.layer, -_edge(b), b.pos[0], b.pos[1]))
    return [Block(i, b.type, b.color, b.pos, b.rot) for i, b in enumerate(order)]


def _edge(b):
    """바깥일수록 큰 값: 같은 층은 바깥에서 안쪽으로 쌓는다 (CLAUDE.md 5장)."""
    x, y = b.pos[0], b.pos[1]
    return -min(abs(x - X0), abs(x - X1), abs(y - Y0), abs(y - Y1))


def build_old(new_steps):
    """폐허 = 재건 A 와 똑같은 블록 집합을 무너뜨린 것. 블록은 하나도 사라지지 않고 자리만 바뀐다
    (빠진 블록은 마당에 떨어져 있다). 그래서 철거한 블록만으로 그대로 재건할 수 있다."""
    set_dims(*NEW_DIMS)
    b = barn("white", target=TARGET_OLD)
    g = b.g
    orig = {blk.id: blk for blk in b.steps}
    p = aging.AgingParams(seed=AGING_SEED, fallen_ratio=1.0)
    p.collapse_depth = 11
    p.roof_hole_r = 3.4
    p.holes = 0.04
    rnd = random.Random(AGING_SEED + 1)
    box = (X0, Y0, X1, Y1)
    aging.ruin(g, p, box, (FW, FD))
    drop_hanging(g)
    # move_to_hanging 삭제 (2026-12-17): 지지대가 없어졌고, 받침 기준 판정에서는 매달린 블록이 버티지 못한다
    # 사라진 블록이 있으면 마당에 떨어진 채로 되돌려 놓는다
    missing = [orig[i] for i in orig if i not in g.blocks]
    failed = aging.place_fallen(g, missing, box, (FW, FD), rnd, max_layer=5)
    if failed:
        raise SystemExit(f"떨어진 블록 {len(failed)}개를 놓을 자리가 없다")
    assert not st.unstable_blocks(g)
    key = lambda bl: f"{bl.type}:{bl.color}"
    if Counter(map(key, g.blocks.values())) != Counter(map(key, new_steps)):
        raise SystemExit("폐허와 재건 A 의 블록 구성이 다르다")
    aging.assign_conditions(g, p)
    h = Grid()
    for n, blk in enumerate(sorted(g.blocks.values(), key=lambda b: (b.layer, b.pos[0], b.pos[1]))):
        h.place(Block(n, blk.type, blk.color, blk.pos, blk.rot, blk.condition, blk.glued))
    sb = st.compute_supported_by(h)
    for blk in h.blocks.values():
        blk.supported_by = sb[blk.id]
    return h


def _rests_on_something(g, blk) -> bool:
    if blk.layer == 0:
        return True
    for x, y in blk.bottom_contact():
        o = g.occ.get((x, y, blk.layer - 1))
        if o is not None and (x, y) in g.blocks[o].top_contact():
            return True
    return False


def drop_hanging(g):
    """폐허에서 아래로 받침이 없는(위에 매달린) 블록은 실제라면 떨어졌을 것이므로 뺀다.
    매달린 곳마다 지지대가 필요해지는 걸 막고, 지지대 학습은 add_hanging_props 로 의도한 곳에만 둔다."""
    while True:
        hang = [i for i, blk in g.blocks.items() if not _rests_on_something(g, blk)]
        if not hang:
            return
        for i in hang:
            g.remove(i)
        for i in st.unstable_blocks(g):
            g.remove(i)


def move_to_hanging(g, box, rnd, n=2):
    """매달린 블록 2곳 ("매달린 블록을 먼저 빼야 인방이 풀린다" 학습용): 마당에 떨어진 1x2/1x1 블록을 앞면 높은 곳 아래로 옮긴다
    (블록 집합은 그대로)."""
    x0, y0, x1, y1 = box
    fallen = [b for b in g.blocks.values() if b.layer == 0 and b.type in ("1x2", "1x1")
              and all(not (x0 <= x <= x1 and y0 <= y <= y1) for x, y in b.cells())]
    placed = 0
    for blk in sorted(list(g.blocks.values()), key=lambda b: (-b.layer, b.pos)):
        if placed >= n or not fallen:
            break
        if blk.layer < 4 or blk.pos[1] not in (Y0, Y0 + 1) or blk.type in ("slope", "slope12"):
            continue
        L = blk.layer - 1
        src = fallen[0]
        for x, y in sorted(blk.bottom_contact()):
            nb = Block(src.id, src.type, src.color, (x, y, L), 0)
            if any((cx, cy, L) in g.occ for cx, cy in nb.cells()):
                continue
            if any((cx, cy, L - 1) in g.occ for cx, cy in nb.cells()):
                continue  # 아래가 비어 있어야 매달린 블록
            g.remove(src.id)
            g.place(nb)
            if st.unstable_blocks(g):
                g.remove(nb.id); g.place(src); continue
            fallen.pop(0); placed += 1
            break


def build_rubble(need: Counter, seed=11):
    """길막 잔해 더미: 필요한 블록을 20x14칸 안에 둔덕 모양으로 쌓는다 (모두 접지)."""
    rnd = random.Random(seed)
    g = Grid()
    items = [k for k, n in need.items() for _ in range(n)]
    rnd.shuffle(items)
    nid = 0
    RW, RD = 20, 14
    for key in items:
        t, c = key.split(":")
        placed = False
        for L in range(0, 8):
            rmax = 1.0 - L / 9  # 위층일수록 가운데로 모인다 (둔덕 모양)
            for _ in range(120):
                px = int(RW / 2 + rnd.gauss(0, RW / 4) * rmax)
                py = int(RD / 2 + rnd.gauss(0, RD / 4) * rmax)
                b = Block(nid, t, c, (px, py, L), rnd.choice((0, 90, 180, 270)))
                if any(not (0 <= x < RW and 0 <= y < RD) or (x, y, L) in g.occ for x, y in b.cells()):
                    continue
                if L > 0 and not any(
                        (x, y, L - 1) in g.occ and (x, y) in g.blocks[g.occ[(x, y, L - 1)]].top_contact()
                        for x, y in b.bottom_contact()):
                    continue
                g.place(b); nid += 1; placed = True
                break
            if placed:
                break
        if not placed:
            raise RuntimeError(f"잔해 배치 실패: {key}")
    cr = random.Random(seed + 1)
    for b in g.blocks.values():
        r = cr.random()
        b.condition = "cracked" if r < 0.25 else "dirty" if r < 0.75 else "ok"
    sb = st.compute_supported_by(g)
    for b in g.blocks.values():
        b.supported_by = sb[b.id]
    assert not st.unstable_blocks(g)
    return g


def main():
    out = ROOT / "export" / "plots" / "plot_1"
    steps = build_new_a()
    old = build_old(steps)
    supply = Counter(f"{b.type}:{b.color}" for b in old.blocks.values())
    demand = Counter(f"{b.type}:{b.color}" for b in steps)
    short = Counter({k: demand[k] - supply[k] for k in demand if demand[k] > supply[k]})
    rubble_need = short + Counter(RUBBLE_SURPLUS)
    rubble = build_rubble(rubble_need)
    assert st.safe_order(old)["ok"], "끝까지 해체하는 순서가 없음"
    save_json(out / "old.json", {"plot": 1, "blocks": old.to_list()})
    save_json(out / "new_A.json", {
        "plot": 1, "variant": "A", "footprint": [FW, FD], "brick_count": len(steps),
        "demand": dict(sorted(demand.items())),
        "steps": [{"i": b.id, "type": b.type, "color": b.color, "pos": list(b.pos), "rot": b.rot} for b in steps]})
    save_json(out / "plot.json", {
        "plot": 1, "ring": 1, "grid_origin": [0, 0], "footprint": [FW, FD],
        "supply": dict(sorted(supply.items())), "variants": ["A"],
        "unlock_tool": None, "opens_path_to": [],
        "rubble": ["rubble_1"], "self_sufficient_A": True,
        "cam_before_after": {"pos": [0, 0, 0], "rot": [0, 0, 0], "fov": 50}})
    # 철거 부위 (2026-12-17): 부위 하나를 다 뜯으면 SP. old 를 만든 치수(NEW_DIMS) 기준
    plist = parts_lib.split(old.blocks.values(), (X0, Y0, X1, Y1), WALL, (X0 - 6, X1 + 5))
    save_json(out / "parts.json", {"plot": 1, "parts": plist})
    print("부위: " + ", ".join(f"{p['name']} {len(p['blocks'])}" for p in plist))
    save_json(ROOT / "export" / "town" / "rubble_1.json", {"id": "rubble_1", "blocks": rubble.to_list()})
    print(f"old {len(old.blocks)}  new_A {len(steps)}  rubble {len(rubble.blocks)}")
    print(f"부족(잔해에서 조달) {sum(short.values())}개 {len(short)}종: {dict(short)}")
    surplus = Counter({k: supply[k] - demand[k] for k in supply if supply[k] > demand[k]})
    print(f"잉여 {sum(surplus.values())}개 {len(surplus)}종")


if __name__ == "__main__":
    main()
