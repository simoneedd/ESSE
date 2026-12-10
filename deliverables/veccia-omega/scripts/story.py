import numpy as np, cv2, hashlib, json, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter
F='/tmp/claude-0/s/288066885725/scratchpad/fonts/'
orig=np.array(Image.open('orig.png').convert('RGB')); H0,W0=orig.shape[:2]
# --- watch protection mask (geometric): case+bezel+crown/pushers and the whole NATO strap
M=np.zeros((H0,W0),np.uint8)
cv2.ellipse(M,(778,985),(300,305),0,0,360,1,-1)                       # bezel/case
cv2.fillPoly(M,[np.array([(440,820),(520,700),(1040,700),(1115,800),(1115,1170),(1040,1290),(520,1290),(440,1160)],np.int32)],1)  # case, lugs, crown, pushers
cv2.fillPoly(M,[np.array([(530,555),(850,555),(860,720),(540,720)],np.int32)],1)   # upper strap
cv2.fillPoly(M,[np.array([(640,1230),(990,1230),(990,1535),(680,1535)],np.int32)],1) # lower strap
M=cv2.dilate(M,np.ones((21,21),np.uint8)).astype(bool)
ys,xs=np.nonzero(M); print('mask bbox',xs.min(),xs.max(),ys.min(),ys.max(),'px',int(M.sum()))
# --- 9:16 crop window, native resolution
cw=round(H0*9/16); cx=(xs.min()+xs.max())//2; x0=int(np.clip(cx-cw//2,0,W0-cw))
assert xs.min()>=x0 and xs.max()<x0+cw; print('crop x',x0,x0+cw)
crop=orig[:,x0:x0+cw].copy(); Mc=M[:,x0:x0+cw]
S=1920/H0  # output scale
def font(p,size,w):
    f=ImageFont.truetype(F+p,size)
    try: f.set_variation_by_axes([w])
    except Exception: pass
    return f
def fit(p,t,width,w,maxs):
    s=maxs
    while font(p,s,w).getlength(t)>width: s-=1
    return font(p,s,w)
k=1/S  # native px per output px
L=[('VECCIA',font('a.ttf',round(118*k),500),330,0.06),
   ('OMEGA Seamaster Diver 300',fit('a.ttf','OMEGA Seamaster Diver 300',900*k,420,round(84*k)),1598,0),
   ('First Light',font('a.ttf',round(62*k),420),1678,0),
   ('Quando la precisione incontra l’avventura.',fit('b.ttf','Quando la precisione incontra l’avventura.',820*k,400,round(52*k)),1768,0)]
txt=Image.new('L',(cw,H0),0); d=ImageDraw.Draw(txt)
for t,f,yb,tr in L:
    y=yb*k
    if tr:
        sp=f.size*tr; tot=sum(f.getlength(c) for c in t)+sp*(len(t)-1); x=(cw-tot)/2
        for c in t: d.text((x,y),c,font=f,fill=255,anchor='ls'); x+=f.getlength(c)+sp
    else: d.text((cw/2,y),t,font=f,fill=255,anchor='ms')
    print(t,'size(out px)',round(f.size*S))
a=np.array(txt,np.float32)/255
sh=np.array(txt.filter(ImageFilter.GaussianBlur(4)).transform((cw,H0),Image.AFFINE,(1,0,-2,0,1,-3)),np.float32)/255*0.5
ivory=np.array([0xF5,0xEF,0xE6],np.float32)
img=crop.astype(np.float32)
img=img*(1-sh[...,None])+np.array([25,22,18])*sh[...,None]
img=img*(1-a[...,None])+ivory*a[...,None]
comp=np.clip(img.round(),0,255).astype(np.uint8)
# --- verification at native resolution (before 9:16 scaling)
r={}
r['foto_madre_sha256']=hashlib.sha256(orig.tobytes()).hexdigest()
r['ritaglio_identico_alla_madre']=bool((crop==orig[:,x0:x0+cw]).all())
ch=(comp!=crop).any(2)
r['area_protetta_px']=int(Mc.sum()); r['area_protetta_pixel_alterati']=int((ch&Mc).sum())
r['sha256_area_protetta_madre']=hashlib.sha256(orig[:,x0:x0+cw][Mc].tobytes()).hexdigest()
r['sha256_area_protetta_finale']=hashlib.sha256(comp[Mc].tobytes()).hexdigest()
textzone=cv2.dilate((a>0).astype(np.uint8)|(sh>0).astype(np.uint8),np.ones((3,3),np.uint8)).astype(bool)
r['pixel_alterati_fuori_dai_testi']=int((ch&~textzone).sum())
r['distanza_min_testo_orologio_px']=float(cv2.distanceTransform((~Mc).astype(np.uint8),cv2.DIST_L2,5)[textzone].min())
# --- 9:16 output
out=Image.fromarray(comp).resize((1080,1920),Image.LANCZOS)
clean=Image.fromarray(crop).resize((1080,1920),Image.LANCZOS)
Mo=cv2.resize(Mc.astype(np.uint8),(1080,1920),interpolation=cv2.INTER_NEAREST).astype(bool)
o,cl=np.array(out),np.array(clean)
r['dopo_ridimensionamento_area_orologio_identica_a_foto_ridimensionata']=bool((o[Mo]==cl[Mo]).all())
OUT=sys.argv[1]
out.save(OUT+'/VECCIA_OMEGA_FIRST_LIGHT.png',optimize=True)
out.save(OUT+'/VECCIA_OMEGA_FIRST_LIGHT.jpeg',quality=100,subsampling=0)
from PIL import JpegImagePlugin
j=Image.open(OUT+'/VECCIA_OMEGA_FIRST_LIGHT.jpeg'); r['jpeg']=[list(j.size),{0:'4:4:4',1:'4:2:2',2:'4:2:0'}[JpegImagePlugin.get_sampling(j)]]
r['png']=list(Image.open(OUT+'/VECCIA_OMEGA_FIRST_LIGHT.png').size); r['ritaglio_x']=[x0,x0+cw]; r['scala']=round(S,4)
print(json.dumps(r,indent=1,ensure_ascii=False)); json.dump(r,open(OUT+'/QC_report.json','w'),indent=1,ensure_ascii=False)
ov=orig.copy(); cs,_=cv2.findContours(M.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); cv2.drawContours(ov,cs,-1,(255,0,0),3)
Image.fromarray(ov).resize((750,1000)).save('mask_ov.jpg')
