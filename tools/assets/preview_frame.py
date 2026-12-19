import json, numpy as np, sys
from PIL import Image, ImageDraw
A='app/src/main/assets/'
far=Image.open(A+'far.png').convert('RGBA'); near=Image.open(A+'near.png'); det=Image.open(A+'detective.png'); car=Image.open(A+'car.png')
meta=json.load(open(A+'scene.json'))
rng=np.random.default_rng(3)
def frame(camX, detX, frameIdx, carX=None, flip=False):
    vw,vh=270,600
    f=Image.new('RGBA',(vw,vh),(10,6,20,255))
    ratio=(540-vw)/(1080-vw)
    f.alpha_composite(far.crop((int(camX*ratio),0,int(camX*ratio)+vw,600)))
    f.alpha_composite(near.crop((camX,0,camX+vw,600)))
    d=ImageDraw.Draw(f,'RGBA')
    px=detX-camX; py=meta['feet_y']
    d.ellipse([px-11,py-1,px+11,py+3],fill=(0,0,0,110))
    spr=det.crop((frameIdx*32,0,frameIdx*32+32,80))
    if flip: spr=spr.transpose(Image.FLIP_LEFT_RIGHT)
    f.alpha_composite(spr,(px-16,py-78))
    if carX is not None:
        f.alpha_composite(car,(carX-camX,meta['car_bottom_y']-car.size[1]))
    a=np.asarray(f).astype(float)
    for _ in range(380):
        x,y=rng.uniform(0,vw),rng.uniform(0,vh); near_=rng.random(); ln=int(4+near_*8)
        p=a[min(599,int(y)),min(269,int(x)),:3]; lum=p.sum()/765; boost=0.55+lum*2.2
        col=np.minimum(255,(np.array([150,165,215])+p)*0.5*boost); al=0.15+near_*0.35
        for k in range(ln):
            xx,yy=int(x-k*0.25),int(y-k)
            if 0<=xx<vw and 0<=yy<vh: a[yy,xx,:3]=a[yy,xx,:3]*(1-al)+col*al
    yy,xx=np.mgrid[0:vh,0:vw]; r=np.hypot(xx-vw/2,yy-vh*0.55)/(max(vw,vh)*0.75)
    v=np.clip((r-0.55)/0.45,0,1)*200/255; a[...,:3]*=(1-v)[...,None]
    return Image.fromarray(a.astype(np.uint8)).resize((1080,2400),Image.NEAREST)
frame(40,150,2+2,carX=190).save(sys.argv[1]+'/ingame-1.png')
frame(560,700,0).save(sys.argv[1]+'/ingame-2.png')
