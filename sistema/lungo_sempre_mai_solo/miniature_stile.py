import sys; sys.path.insert(0,'/home/user/guidiamo-video/sistema')
from miniature import *
def parole(img,x=60,y=115,size=118):
    testo_box(img,(x,y),'SEMPRE,',size,ang=2)
    testo_box(img,(x+40,y+175),'MAI,',size,fg=BIANCO,bg=None)
    testo_box(img,(x,y+350),'SOLO',size,fg=BIANCO,bg=ROSSO,ang=-2)
def A():
    img=sfondo_blu(); parole(img)
    incolla_segnale(img,'rotatoria',1010,260,280,8)
    testo_box(img,(830,470),'FALSO!',96,fg=BIANCO,bg=ROSSO,ang=-6)
    logo(img); return img
def B():
    img=sfondo_blu(); parole(img)
    testo_box(img,(800,200),'VERO',92,fg=BIANCO,bg=VERDE,ang=4)
    testo_box(img,(840,400),'FALSO',92,fg=BIANCO,bg=ROSSO,ang=-4)
    logo(img); return img
def C():
    img=sfondo_blu(); parole(img)
    testo_box(img,(760,170),'1 SU 3',110,ang=-3)
    ImageDraw.Draw(img).text((770,330),'È VERA',font=f(84,900),fill=BIANCO)
    incolla_segnale(img,'divieto_sorpasso',1090,520,220,-6)
    logo(img); return img
for n,fn in [('A',A),('B',B),('C',C)]:
    fn().convert('RGB').save(f'/home/user/lavoro/out/stile_{n}.jpg',quality=92)
from PIL import Image
g=Image.new('RGB',(1280,1080+20),(24,24,24))
for i,n in enumerate('ABC'): g.paste(Image.open(f'/home/user/lavoro/out/stile_{n}.jpg').resize((640,360)),((i%2)*640,(i//2)*370))
g.save('/tmp/stili.jpg')
