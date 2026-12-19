from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
import random
bg=Image.open('/tmp/clean/f00195.jpg').convert('RGB').resize((1920,1080))
bg=ImageEnhance.Contrast(ImageEnhance.Color(bg).enhance(1.15)).enhance(1.05)
ov=Image.new('RGBA',bg.size,(0,0,0,0)); d=ImageDraw.Draw(ov)
for y in range(0,560): d.line([(0,y),(1920,y)],fill=(10,12,16,int(150*(1-y/560))))
img=Image.alpha_composite(bg.convert('RGBA'),ov)
F=ImageFont.truetype('/root/.fonts/DMSerifDisplay-Regular.ttf',188)
words=[('SEMPRE,','#C9553D','#FFF6E8',-3),('MAI,','#F2C14E','#1B1A18',2.5),('SOLO','#C9553D','#FFF6E8',-2)]
x=50; random.seed(4)
for w,bgc,fg,rot in words:
    tb=F.getbbox(w); tw,th=tb[2]-tb[0],tb[3]-tb[1]
    pw,ph=tw+70,th+90
    p=Image.new('RGBA',(pw+60,ph+60),(0,0,0,0)); pd=ImageDraw.Draw(p)
    j=lambda: random.uniform(-6,6)
    poly=[(30+j(),30+j()),(30+pw+j(),30+j()),(30+pw+j(),30+ph+j()),(30+j(),30+ph+j())]
    sh=Image.new('RGBA',p.size,(0,0,0,0)); ImageDraw.Draw(sh).polygon([(a+6,b+12) for a,b in poly],fill=(30,15,5,140)); sh=sh.filter(ImageFilter.GaussianBlur(10))
    p=Image.alpha_composite(sh,p); pd=ImageDraw.Draw(p); pd.polygon(poly,fill=bgc)
    pd.text((30+35-tb[0],30+45-tb[1]),w,font=F,fill=fg)
    p=p.rotate(rot,resample=Image.BICUBIC,expand=True)
    img.alpha_composite(p,(int(x),60 if w!='MAI,' else 90)); x+=pw-5
# logo
F2=ImageFont.truetype('/root/.fonts/Montserrat.ttf',44); F2.set_variation_by_axes([800])
dd=ImageDraw.Draw(img); dd.text((42,1000),'GUIDIAMO',font=F2,fill='white',stroke_width=3,stroke_fill=(0,0,0,160))
print('larghezza usata',x)
img.convert('RGB').save('/home/user/lavoro/out/miniatura.jpg',quality=92)
