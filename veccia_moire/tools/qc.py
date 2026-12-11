import sys, numpy as np, cv2
from PIL import Image
d=sys.argv[1]
o=np.asarray(Image.open(f'{d}/_orig_upright.png').convert('RGB')); r=np.asarray(Image.open(f'{d}/IMG_1351_demoire_master.png').convert('RGB'))
def lab(x): return cv2.cvtColor(x.astype(np.float32)/255,cv2.COLOR_RGB2LAB)
lo,lr=lab(o),lab(r)
# chroma maps side by side (b channel x8)
def v(x): return np.clip((x-3)*10+128,0,255).astype(np.uint8)
side=np.hstack([v(lo[...,2]),v(lr[...,2])]); cv2.imwrite(f'{d}/qc_bmap.png',cv2.resize(side,None,fx=0.3,fy=0.3,interpolation=cv2.INTER_AREA))
side=np.hstack([np.clip(lo[...,1]*10+128,0,255),np.clip(lr[...,1]*10+128,0,255)]).astype(np.uint8); cv2.imwrite(f'{d}/qc_amap.png',cv2.resize(side,None,fx=0.3,fy=0.3,interpolation=cv2.INTER_AREA))
for name,(x,y,w,h) in {'bust':(100,700,1000,500),'pillow':(1080,1150,560,500),'tray':(300,1700,1200,450)}.items():
    Image.fromarray(np.hstack([o[y:y+h,x:x+w],r[y:y+h,x:x+w]])).save(f'{d}/qc_{name}.png')
a=np.load(f'{d}/_alpha.npy')
print('max |diff| outside mask:', np.abs(o.astype(int)-r.astype(int))[a==0].max(), ' n outside:', int((a==0).sum()))
for name,(x,y) in {'bust_moire':(500,950),'bust_ring':(750,1000),'pillow':(1150,1300),'tray_wave':(800,1800)}.items():
    s=lambda L,c: (L[y:y+256,x:x+256,c]-cv2.GaussianBlur(L[y:y+256,x:x+256,c],(0,0),40)).std()
    lp=lambda L,c: cv2.GaussianBlur(L[y:y+256,x:x+256,c],(0,0),4).std()
    print(f'{name}: chroma osc. std a {lp(lo,1):.2f}->{lp(lr,1):.2f}  b {lp(lo,2):.2f}->{lp(lr,2):.2f} | L texture std {s(lo,0):.2f}->{s(lr,0):.2f} | mean ab {lo[y:y+256,x:x+256,1:].mean((0,1)).round(2)}->{lr[y:y+256,x:x+256,1:].mean((0,1)).round(2)}')
