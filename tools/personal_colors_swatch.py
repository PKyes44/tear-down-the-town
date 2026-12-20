from PIL import Image, ImageDraw, ImageFont
F="/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf"; FR="/usr/share/fonts/truetype/nanum/NanumGothic.ttf"
C=dict(barn_red="#9A4332",cream="#DCCDAA",caramel="#A86A35",brown="#7A5238",apricot="#D9A27A",teal="#42716D",
 moss="#6F8440",gray="#8C877E",oxblood="#7C3A33",white="#EAE3D2",pink="#D9AE9F",lake="#5E7E94",mustard="#B89239",
 bottle="#3F5E48",glass="#8FAEA2",rose="#C08880",navy="#3E4C66",red="#B0603F",blue="#535D68")
K=dict(barn_red="헛간 빨강",cream="크림",caramel="캐러멜",brown="짙은 갈색",apricot="살구색",teal="청록",moss="이끼 초록",gray="돌 회색",
 oxblood="검붉은색",white="흰색",pink="분홍 회반죽",lake="물빛 청회",mustard="겨자색",bottle="병색 초록",glass="세이지 유리",rose="장밋빛",navy="남색",red="테라코타",blue="슬레이트")
ROOFN={"brown":"짙은 나무"}
MAINN={(6,"brown"):"짙은 나무 갈색",(12,"gray"):"돌 회색 벽"}
rows=[(1,"마구간","barn_red","cream","brown"),(2,"목공소","caramel","brown","brown"),(3,"빵집","apricot","cream","red"),
 (4,"잡화점","teal","cream","blue"),(5,"물레방앗간","moss","gray","red"),(6,"지붕 덮인 다리","brown","cream","brown"),
 (7,"여관","pink","brown","red"),(8,"빨래터","lake","cream","blue"),(9,"학교","mustard","cream","red"),
 (10,"온실","bottle","glass","glass"),(11,"풍차","rose","cream","brown"),(12,"교회","gray","navy","navy")]
S=2; W=1000*S; RH=96*S; TOP=150*S
im=Image.new("RGB",(W,TOP+RH*len(rows)+40*S),"#F6F3EC"); d=ImageDraw.Draw(im)
f1=ImageFont.truetype(F,30*S); f2=ImageFont.truetype(F,21*S); f3=ImageFont.truetype(FR,15*S); f4=ImageFont.truetype(F,17*S)
d.text((30*S,24*S),"건물별 퍼스널 컬러 v5 (영국 마을 레퍼런스 반영)",font=f1,fill="#2b2b2b")
d.text((30*S,68*S),"따뜻한 색 건물 = 테라코타·나무 지붕,  차가운 색 건물 = 슬레이트 지붕.  조합 그림: 벽 = 주색, 문·창 = 보조색 (흰색은 크림으로 통합)",font=f3,fill="#555")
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
im.save("/mnt/project-files/town/personal_colors_v5.png")
print(im.size)
