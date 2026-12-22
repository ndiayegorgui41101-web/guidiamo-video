from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
import random, sys
def base():
    bg=Image.open('/tmp/clean/f00300.jpg').convert('RGB').resize((1920,1080))
    bg=ImageEnhance.Brightness(bg).enhance(0.6).filter(ImageFilter.GaussianBlur(3)); return bg.convert('RGBA')
SER='/root/.fonts/DMSerifDisplay-Regular.ttf'
def cut(img,text,bgc,fg,rot,xy,size,seed):
    font=ImageFont.truetype(SER,size); random.seed(seed); tb=font.getbbox(text); tw,th=tb[2]-tb[0],tb[3]-tb[1]; pw,ph=tw+int(size*.32),th+int(size*.36)
    p=Image.new('RGBA',(pw+60,ph+60),(0,0,0,0)); j=lambda: random.uniform(-7,7)
    poly=[(30+j(),30+j()),(30+pw+j(),30+j()),(30+pw+j(),30+ph+j()),(30+j(),30+ph+j())]
    sh=Image.new('RGBA',p.size,(0,0,0,0)); ImageDraw.Draw(sh).polygon([(a+8,b+14) for a,b in poly],fill=(0,0,0,170)); sh=sh.filter(ImageFilter.GaussianBlur(12))
    p=Image.alpha_composite(sh,p); d=ImageDraw.Draw(p); d.polygon(poly,fill=bgc); d.text((30+(pw-tw)/2-tb[0],30+(ph-th)/2-tb[1]),text,font=font,fill=fg)
    p=p.rotate(rot,resample=Image.BICUBIC,expand=True); img.alpha_composite(p,xy)
def stamp(img,txt,col,xy,rot=-12,size=170):
    G=ImageFont.truetype('/root/.fonts/Montserrat.ttf',size); G.set_variation_by_axes([900])
    tb=G.getbbox(txt); w,h=tb[2]-tb[0]+110,tb[3]-tb[1]+110
    s=Image.new('RGBA',(w+40,h+40),(0,0,0,0)); d=ImageDraw.Draw(s)
    d.rectangle([20,20,20+w,20+h],fill=col); d.rectangle([40,40,w,h],outline='#FFF6E8',width=9)
    d.text((20+55-tb[0],20+55-tb[1]),txt,font=G,fill='#FFF6E8')
    s=s.rotate(rot,resample=Image.BICUBIC,expand=True)
    sh=Image.new('RGBA',s.size,(0,0,0,0)); sh.paste((0,0,0,160),(0,0),s); sh=sh.filter(ImageFilter.GaussianBlur(14))
    img.alpha_composite(sh,(xy[0]+10,xy[1]+18)); img.alpha_composite(s,xy)
def sign(img,n,xy,w,rot):
    s=Image.open(f'/tmp/img/{n}.png').convert('RGB')
    for c in [(0,0),(s.width-1,0),(0,s.height-1),(s.width-1,s.height-1)]: ImageDraw.floodfill(s,c,(1,255,1),thresh=40)
    s=s.convert('RGBA'); s.putdata([(0,0,0,0) if p[:3]==(1,255,1) else p for p in s.getdata()]); s=s.resize((w,int(w*s.height/s.width)),Image.LANCZOS).rotate(rot,resample=Image.BICUBIC,expand=True)
    sh=Image.new('RGBA',s.size,(0,0,0,0)); sh.paste((0,0,0,150),(0,0),s); sh=sh.filter(ImageFilter.GaussianBlur(14))
    img.alpha_composite(sh,(xy[0]+12,xy[1]+20)); img.alpha_composite(s,xy)
def logo(img):
    F2=ImageFont.truetype('/root/.fonts/Montserrat.ttf',44); F2.set_variation_by_axes([800]); ImageDraw.Draw(img).text((1560,1000),'GUIDIAMO',font=F2,fill='white')
C,Y,K,W='#C9553D','#F2C14E','#1B1A18','#FFF6E8'
# A: prima parte del titolo
a=base()
cut(a,'SE CAPISCI',Y,K,3,(40,40),170,1)
cut(a,'QUESTI',C,W,-3,(80,330),170,2)
cut(a,'6 TRUCCHI',Y,K,2,(50,620),200,3)
sign(a,24,(1240,80),560,-6); stamp(a,'FALSO','#D93A2B',(1180,640),-10,150); logo(a)
a.convert('RGB').save('/home/user/lavoro/out/miniatura_A.jpg',quality=92)
# B: 6 TRUCCHI + NON SBAGLI PIU
b=base()
cut(b,'6 TRUCCHI',Y,K,-3,(40,60),250,4)
cut(b,'NON SBAGLI PIÙ',C,W,2,(60,470),150,5)
sign(b,14,(1280,300),520,7); stamp(b,'FALSO','#D93A2B',(980,740),-10,120); logo(b)
b.convert('RGB').save('/home/user/lavoro/out/miniatura_B.jpg',quality=92)
