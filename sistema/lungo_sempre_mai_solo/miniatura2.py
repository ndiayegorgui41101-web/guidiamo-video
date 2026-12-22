from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
import random

bg=Image.open('/tmp/clean/f00390.jpg').convert('RGB').resize((1920,1080))
bg=ImageEnhance.Brightness(bg).enhance(0.55).filter(ImageFilter.GaussianBlur(3))
img=bg.convert('RGBA')
F=ImageFont.truetype('/root/.fonts/DMSerifDisplay-Regular.ttf',250)
def cut(text,bgc,fg,rot,xy,font,seed):
    random.seed(seed); tb=font.getbbox(text); tw,th=tb[2]-tb[0],tb[3]-tb[1]; pw,ph=tw+80,th+90
    p=Image.new('RGBA',(pw+60,ph+60),(0,0,0,0)); j=lambda: random.uniform(-7,7)
    poly=[(30+j(),30+j()),(30+pw+j(),30+j()),(30+pw+j(),30+ph+j()),(30+j(),30+ph+j())]
    sh=Image.new('RGBA',p.size,(0,0,0,0)); ImageDraw.Draw(sh).polygon([(a+8,b+14) for a,b in poly],fill=(0,0,0,170)); sh=sh.filter(ImageFilter.GaussianBlur(12))
    p=Image.alpha_composite(sh,p); d=ImageDraw.Draw(p); d.polygon(poly,fill=bgc); d.text((30+40-tb[0],30+45-tb[1]),text,font=font,fill=fg)
    p=p.rotate(rot,resample=Image.BICUBIC,expand=True); img.alpha_composite(p,xy); return p.size
cut('SEMPRE','#C9553D','#FFF6E8',3,(40,20),F,1)
cut('MAI','#F2C14E','#1B1A18',-4,(120,370),F,2)
cut('SOLO','#C9553D','#FFF6E8',2.5,(60,710),F,3)
# timbro FALSO grande a destra
G=ImageFont.truetype('/root/.fonts/Montserrat.ttf',210); G.set_variation_by_axes([900])
tb=G.getbbox('FALSO'); w,h=tb[2]-tb[0]+120,tb[3]-tb[1]+120
s=Image.new('RGBA',(w+40,h+40),(0,0,0,0)); d=ImageDraw.Draw(s)
d.rectangle([20,20,20+w,20+h],fill='#D93A2B'); d.rectangle([42,42,w-2,h-2],outline='#FFF6E8',width=10)
d.text((20+60-tb[0],20+60-tb[1]),'FALSO',font=G,fill='#FFF6E8')
s=s.rotate(-12,resample=Image.BICUBIC,expand=True)
sh=Image.new('RGBA',s.size,(0,0,0,0)); sh.paste((0,0,0,160),(0,0),s); sh=sh.filter(ImageFilter.GaussianBlur(14))
img.alpha_composite(sh,(1010+10,360+18)); img.alpha_composite(s,(1010,360))
F2=ImageFont.truetype('/root/.fonts/Montserrat.ttf',44); F2.set_variation_by_axes([800])
ImageDraw.Draw(img).text((1560,1000),'GUIDIAMO',font=F2,fill='white')
img.convert('RGB').save('/home/user/lavoro/out/miniatura2.jpg',quality=92)
