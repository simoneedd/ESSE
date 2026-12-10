import numpy as np, cv2, hashlib, json, sys
from PIL import Image, ImageDraw, ImageFont, JpegImagePlugin
F='/tmp/claude-0/s/288066885725/scratchpad/fonts/'
OUT,VARIANT=sys.argv[1],sys.argv[2]
orig=np.array(Image.open('orig.png').convert('RGB')); H0,W0=orig.shape[:2]
M=np.zeros((H0,W0),np.uint8)
cv2.ellipse(M,(778,985),(300,305),0,0,360,1,-1)
cv2.fillPoly(M,[np.array([(440,820),(520,700),(1040,700),(1115,800),(1115,1170),(1040,1290),(520,1290),(440,1160)],np.int32)],1)
cv2.fillPoly(M,[np.array([(530,555),(850,555),(860,720),(540,720)],np.int32)],1)
cv2.fillPoly(M,[np.array([(640,1230),(990,1230),(990,1535),(680,1535)],np.int32)],1)
M=cv2.dilate(M,np.ones((21,21),np.uint8)).astype(bool)
x0,cw=215,1125; crop=orig[:,x0:x0+cw].copy(); Mc=M[:,x0:x0+cw]
IV=(245,239,230); BK=(0,0,0)
top=BK if VARIANT=='A' else IV
def font(p,size,w):
    f=ImageFont.truetype(F+p,size); f.set_variation_by_axes([w]); return f
def layers(Wt,Ht,SS=4):
    k=Ht/1920*SS
    def fit(p,t,width,w,maxs):
        s=maxs
        while font(p,s,w).getlength(t)>width: s-=1
        return font(p,s,w)
    L=[('VECCIA',font('a.ttf',round(118*k),700),330,0.06,top),
       ('OMEGA Seamaster Diver 300',fit('a.ttf','OMEGA Seamaster Diver 300',920*k,700,round(86*k)),1598,0,IV),
       ('First Light',font('a.ttf',round(64*k),600),1680,0,IV),
       ('Quando la precisione incontra l’avventura.',fit('b.ttf','Quando la precisione incontra l’avventura.',860*k,600,round(54*k)),1770,0,IV)]
    out={}
    for s,f,yb,tr,col in L:
        W2,H2=Wt*SS,Ht*SS; t=Image.new('L',(W2,H2),0); d=ImageDraw.Draw(t); y=yb*k
        if tr:
            sp=f.size*tr; tot=sum(f.getlength(c) for c in s)+sp*(len(s)-1); x=(W2-tot)/2
            for c in s: d.text((x,y),c,font=f,fill=255,anchor='ls'); x+=f.getlength(c)+sp
        else: d.text((W2/2,y),s,font=f,fill=255,anchor='ms')
        a=np.array(t.resize((Wt,Ht),Image.BOX),np.float32)/255
        out.setdefault(col,np.zeros((Ht,Wt),np.float32)); out[col]=np.maximum(out[col],a)
    return out
def comp(base,lay):
    sc=base.shape[0]/1920; img=base.astype(np.float32); allA=np.zeros(base.shape[:2],np.float32)
    for col,a in lay.items():
        dark=col==BK
        halo_col=np.array(IV if dark else (18,22,16),np.float32)        # black text: ivory halo; ivory text: dark soft shadow
        g=cv2.GaussianBlur(cv2.dilate(a,np.ones((3,3),np.uint8)),(0,0),(7 if dark else 6)*sc)
        if not dark: g=cv2.warpAffine(g,np.float32([[1,0,2*sc],[0,1,3*sc]]),(a.shape[1],a.shape[0]))
        g=np.clip(g*1.6,0,1)*(0.62 if dark else 0.7)
        img=img*(1-g[...,None])+halo_col*g[...,None]
        img=img*(1-a[...,None])+np.array(col,np.float32)*a[...,None]
        allA=np.maximum(allA,g); allA=np.maximum(allA,a)
    return np.clip(img.round(),0,255).astype(np.uint8),allA
r={}
lN=layers(cw,H0); N,eN=comp(crop,lN); ch=(N!=crop).any(2)
r['HQ']={'pixel_alterati_area_protetta':int((ch&Mc).sum()),'sha256_identico':hashlib.sha256(crop[Mc].tobytes()).hexdigest()==hashlib.sha256(N[Mc].tobytes()).hexdigest(),
 'pixel_alterati_fuori_testi_e_aloni':int((ch&~(eN>0)).sum()),'distanza_min_testo_orologio_px':float(cv2.distanceTransform((~Mc).astype(np.uint8),cv2.DIST_L2,5)[ch].min())}
clean=np.array(Image.fromarray(crop).resize((1080,1920),Image.LANCZOS)); S,eS=comp(clean,layers(1080,1920))
Mo=cv2.resize(Mc.astype(np.uint8),(1080,1920),interpolation=cv2.INTER_NEAREST).astype(bool); ch2=(S!=clean).any(2)
r['STORY']={'pixel_alterati_area_orologio':int((ch2&Mo).sum()),'pixel_alterati_fuori_testi_e_aloni':int((ch2&~(eS>0)).sum())}
suf='' if VARIANT=='A' else '_ALT_AVORIO'
for name,arr in [(f'VECCIA_OMEGA_FIRST_LIGHT{suf}',S),(f'VECCIA_OMEGA_FIRST_LIGHT{suf}_HQ_1125x2000',N)]:
    im=Image.fromarray(arr); im.save(f'{OUT}/{name}.png',optimize=True); im.save(f'{OUT}/{name}.jpeg',quality=100,subsampling=0,optimize=True)
    j=Image.open(f'{OUT}/{name}.jpeg'); r[name]=[list(j.size),{0:'4:4:4',1:'4:2:2',2:'4:2:0'}[JpegImagePlugin.get_sampling(j)],bool((np.array(Image.open(f'{OUT}/{name}.png').convert('RGB'))==arr).all())]
print(VARIANT,json.dumps(r,ensure_ascii=False)); json.dump(r,open(f'{OUT}/QC_report{suf}.json','w'),indent=1,ensure_ascii=False)
