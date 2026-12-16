"""마구간 초안: before(폐허) / after(재건 A). 같은 부지 42x32."""
import sys, json, random
sys.path.insert(0,'/mnt/project-files/game/blender/lib')
from grid import Block, Grid
import aging, structure as st
from collections import Counter
FW,FD=42,32
X0,Y0=10,5; W,D=22,24; X1,Y1=X0+W-1,Y0+D-1
WALL=9
class B:
    def __init__(s): s.g=Grid(); s.steps=[]
    def put(s,t,x,y,L,rot,c):
        b=Block(len(s.steps),t,c,(x,y,L),rot); s.g.place(b); s.steps.append(b)
    def occ(s,x,y,L): return (x,y,L) in s.g.occ
    def fill(s,cells,L,c,opts,mix=False):
        rr=random.Random(L*7919+len(s.steps))
        for (x,y) in sorted(cells):
            if s.occ(x,y,L): continue
            o=list(opts)
            if mix:
                big=[q for q in o if q[0] not in ('1x1',)]
                rr.shuffle(big); o=big+[q for q in o if q[0]=='1x1']
            for t,rot in o:
                b=Block(-1,t,c,(x,y,L),rot)
                if all(cc in cells and not s.occ(cc[0],cc[1],L) for cc in b.cells()):
                    s.put(t,x,y,L,rot,c); break
WOPT=[('2x6',0),('2x6',90),('2x4',0),('2x4',90),('2x3',0),('2x3',90),('1x6',0),('1x6',90),('1x4',0),('1x4',90),('1x3',0),('1x3',90),('1x2',0),('1x2',90),('1x1',0)]
def barn(trim, wall='red', roof='brown', extras=True):
    s=B()
    ring={(x,y) for x in range(X0,X1+1) for y in range(Y0,Y1+1) if x<X0+2 or x>X1-2 or y<Y0+2 or y>Y1-2}
    corners={(x,y) for (x,y) in ring if (x<X0+2 or x>X1-2) and (y<Y0+2 or y>Y1-2)}
    dx=X0+W//2-4
    door={(x,y) for x in range(dx,dx+8) for y in range(Y0,Y0+2)}
    dframe={(x,y) for x in (dx-1,dx+8) for y in range(Y0,Y0+2)}
    wins=[]
    archs=[]
    for wy in (Y0+3,Y0+10,Y0+17):
        wins.append({(x,y) for x in list(range(X0,X0+2))+list(range(X1-1,X1+1)) for y in range(wy,wy+4)})
        archs.append(wy-1)
    s.fill(ring,0,'gray',[('2x3',0),('2x3',90),('2x2',0),('2x4',0),('2x4',90),('1x2',0),('1x2',90),('1x1',0)],mix=True)
    for L in range(1,WALL+1):
        cells=set(ring)
        step={6:1,7:2,8:3}.get(L,0) if L<=8 else 99
        dopen={(x,y) for x in range(dx+step,dx+8-step) for y in range(Y0,Y0+2)} if step<4 else set()
        cells-=dopen
        if 4<=L<=5:
            for w in wins: cells-=w
        s.fill(corners,L,trim,[('2x2',0)])
        fr=set()
        if dopen:
            xs=[x for x,_ in dopen]
            fr={(x,y) for x in (min(xs)-1,max(xs)+1) for y in range(Y0,Y0+2)}
            if L>=6: fr|={(x,y) for x in range(min(xs)-2,min(xs)) for y in range(Y0,Y0+2)}|{(x,y) for x in range(max(xs)+1,max(xs)+3) for y in range(Y0,Y0+2)}
        elif L==9: fr={(x,y) for x in range(dx+2,dx+6) for y in range(Y0,Y0+2)}
        s.fill(fr&cells,L,trim,[('2x2',0),('2x4',90),('1x2',90),('1x2',0),('1x1',0)])
        if L==6:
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
    return s
# ---- after (재건 A)
a=barn('white')
un=st.unstable_blocks(a.g)
order=sorted(a.steps,key=lambda b:(b.layer,b.pos[0],b.pos[1]))
steps=[Block(i,b.type,b.color,b.pos,b.rot) for i,b in enumerate(order)]
ok,i=st.build_order_stable(steps)
print('after',len(steps),'unstable',len(un),'build ok',ok, steps[i].pos if not ok else '')
if un: print(sorted((a.g.blocks[u].layer,a.g.blocks[u].type,a.g.blocks[u].pos) for u in un)[:8])
dem=Counter(f"{b.type}:{b.color}" for b in steps)
json.dump({"plot":1,"variant":"A","footprint":[FW,FD],"brick_count":len(steps),"demand":dict(dem),
 "steps":[{"i":b.id,"type":b.type,"color":b.color,"pos":list(b.pos),"rot":b.rot} for b in steps]},open('/tmp/pv/stable_after.json','w'))
print(dem)
# ---- before (폐허)
b=barn('white',extras=False)
while True:
    u=st.unstable_blocks(b.g)
    if not u: break
    for x in u: b.g.remove(x)
n0=len(b.g.blocks)
p=aging.AgingParams(seed=5); p.collapse_depth=10; p.roof_hole_r=3.2
aging.ruin(b.g,p,(X0,Y0,X1,Y1),(FW,FD))
# 썩은 건초
aging.assign_conditions(b.g,p)
sb=st.compute_supported_by(b.g)
for bb in b.g.blocks.values(): bb.supported_by=sb[bb.id]
print('before built',n0,'final',len(b.g.blocks),'unstable',len(st.unstable_blocks(b.g)))
json.dump({"plot":1,"blocks":b.g.to_list()},open('/tmp/pv/stable_before.json','w'))
