from PIL import Image, ImageDraw, ImageFont
F="/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf"; FR="/usr/share/fonts/truetype/nanum/NanumGothic.ttf"
import sys
sys.path.insert(0, "blender/lib"); sys.path.insert(0, "blender/town")
import palette, recolor
C=dict(palette.BRICK_COLORS)
K=dict(barn_red="붉은 벽돌",cream="크림 회반죽",white="흰 회반죽",pink="분홍 회반죽",butter="버터 회반죽",timber="검은 목골조",
 tile_dark="묵은 기와",thatch="초가",bottle="진초록 칠",glass="유리",red="기와",blue="슬레이트",gray="돌 회색",brown="갈색")
NAMES={1:"마구간",2:"목공소",3:"빵집",4:"잡화점",5:"물레방앗간",6:"돌다리",7:"여관",8:"빨래터",9:"학교",10:"온실",11:"풍차",12:"교회"}
rows=[(n,NAMES[n],s_["accent"],s_["sub"],s_["roof_c"]) for n,s_ in sorted(recolor.SCHEMES.items())]
ROOFN={"brown":"짙은 나무"}
MAINN={}
S=2; W=1000*S; RH=96*S; TOP=150*S
im=Image.new("RGB",(W,TOP+RH*len(rows)+40*S),"#F6F3EC"); d=ImageDraw.Draw(im)
f1=ImageFont.truetype(F,30*S); f2=ImageFont.truetype(F,21*S); f3=ImageFont.truetype(FR,15*S); f4=ImageFont.truetype(F,17*S)
d.text((30*S,24*S),"완성 마을 색 v6 (영국 시골 마을 톤)",font=f1,fill="#2b2b2b")
d.text((30*S,68*S),"지붕은 거의 기와, 벽은 회반죽·벽돌·목골조. 조합 그림: 벽 = 주색, 문·창·기둥 = 보조색",font=f3,fill="#555")
for x,t in [(30,"부지"),(300,"주색"),(500,"보조색"),(700,"지붕"),(880,"조합")]:
    d.text((x*S,110*S),t,font=f4,fill="#777")
def chip(x,y,key,label=None):
    d.rounded_rectangle((x,y,x+56*S,y+56*S),radius=8*S,fill=C[key],outline="#00000022",width=1)
    d.text((x+66*S,y+6*S),label or K[key],font=f4,fill="#2b2b2b"); d.text((x+66*S,y+32*S),C[key],font=f3,fill="#777")
for i,(n,name,a,b,r) in enumerate(rows):
    y=TOP+i*RH
    if i%2==0: d.rectangle((0,y,W,y+RH),fill="#EEE9DE")
    cy=y+20*S
    d.text((30*S,y+30*S),f"{n:>2}  {name}",font=f2,fill="#2b2b2b")
    chip(300*S,cy,a,MAINN.get((n,a))); chip(500*S,cy,b); chip(700*S,cy,r,ROOFN.get(r) if r!="navy" else "남색 지붕")
    # mini house: wall=main, door/windows=sub, roof
    hx,hy=880*S,y+14*S
    d.polygon([(hx-4*S,hy+30*S),(hx+44*S,hy),(hx+92*S,hy+30*S)],fill=C[r])
    d.rectangle((hx+4*S,hy+30*S,hx+84*S,hy+70*S),fill=C[a])
    d.rectangle((hx+36*S,hy+44*S,hx+52*S,hy+70*S),fill=C[b])
    for wx in (hx+12*S,hx+62*S): d.rectangle((wx,hy+40*S,wx+14*S,hy+54*S),fill=C[b])
im.save("/mnt/project-files/town/personal_colors_v6.png")
print(im.size)
