import numpy as np, cv2, hashlib, json, sys
from PIL import Image, ImageDraw, ImageFont, JpegImagePlugin
F='/tmp/claude-0/s/288066885725/scratchpad/fonts/'
OUT=sys.argv[1]
orig=np.array(Image.open('orig.png').convert('RGB')); H0,W0=orig.shape[:2]
M=np.zeros((H0,W0),np.uint8)
cv2.ellipse(M,(778,985),(300,305),0,0,360,1,-1)
cv2.fillPoly(M,[np.array([(440,820),(520,700),(1040,700),(1115,800),(1115,1170),(1040,1290),(520,1290),(440,1160)],np.int32)],1)
cv2.fillPoly(M,[np.array([(530,555),(850,555),(860,720),(540,720)],np.int32)],1)
cv2.fillPoly(M,[np.array([(640,1230),(990,1230),(990,1535),(680,1535)],np.int32)],1)
M=cv2.dilate(M,np.ones((21,21),np.uint8)).astype(bool)
x0,cw=215,1125
crop=orig[:,x0:x0+cw].copy(); Mc=M[:,x0:x0+cw]
def font(p,size,w):
    f=ImageFont.truetype(F+p,size)
    try: f.set_variation_by_axes([w])
    except Exception: pass
    return f
def text_alpha(Wt,Ht,SS=4):
    k=Ht/1920*SS   # layout defined in 1080x1920 units
    def fit(p,t,width,w,maxs):
        s=maxs
        while font(p,s,w).getlength(t)>width: s-=1
        return font(p,s,w)
    L=[('VECCIA',font('a.ttf',round(118*k),500),330,0.06),
       ('OMEGA Seamaster Diver 300',fit('a.ttf','OMEGA Seamaster Diver 300',900*k,420,round(84*k)),1598,0),
       ('First Light',font('a.ttf',round(62*k),420),1678,0),
       ('Quando la precisione incontra l’avventura.',fit('b.ttf','Quando la precisione incontra l’avventura.',820*k,400,round(52*k)),1768,0)]
    W2,H2=Wt*SS,Ht*SS
    t=Image.new('L',(W2,H2),0); d=ImageDraw.Draw(t)
    for s,f,yb,tr in L:
        y=yb*k
        if tr:
            sp=f.size*tr; tot=sum(f.getlength(c) for c in s)+sp*(len(s)-1); x=(W2-tot)/2
            for c in s: d.text((x,y),c,font=f,fill=255,anchor='ls'); x+=f.getlength(c)+sp
        else: d.text((W2/2,y),s,font=f,fill=255,anchor='ms')
    return np.array(t.resize((Wt,Ht),Image.BOX),np.float32)/255   # 4x supersampled antialiasing
def comp(base,a):
    sc=base.shape[0]/1920
    g=cv2.GaussianBlur(cv2.dilate(a,np.ones((3,3),np.uint8)),(0,0),7*sc)
    g=np.clip(g*1.6,0,1)*0.62                                   # soft ivory halo behind the letters
    img=base.astype(np.float32)
    img=img*(1-g[...,None])+np.array([245,239,230],np.float32)*g[...,None]
    img=img*(1-a[...,None])                                      # black text
    return np.clip(img.round(),0,255).astype(np.uint8)
r={'foto_madre_sha256':hashlib.sha256(orig.tobytes()).hexdigest()}
# A) full resolution 1125x2000: photo pixels only cropped
aN=text_alpha(cw,H0); N=comp(crop,aN)
ch=(N!=crop).any(2)
r['HQ_1125x2000']={'area_protetta_px':int(Mc.sum()),'pixel_alterati_area_protetta':int((ch&Mc).sum()),
 'sha256_area_protetta_madre':hashlib.sha256(crop[Mc].tobytes()).hexdigest(),'sha256_area_protetta_finale':hashlib.sha256(N[Mc].tobytes()).hexdigest(),
 'pixel_alterati_fuori_dai_testi_e_alone':int((ch&~(cv2.GaussianBlur(aN,(0,0),7*H0/1920)>0)).sum()),
 'distanza_min_testo_orologio_px':float(cv2.distanceTransform((~Mc).astype(np.uint8),cv2.DIST_L2,5)[ch].min())}
# B) 1080x1920: one LANCZOS resize of the clean photo, text drawn natively at this size
clean=np.array(Image.fromarray(crop).resize((1080,1920),Image.LANCZOS))
aS=text_alpha(1080,1920); S=comp(clean,aS)
Mo=cv2.resize(Mc.astype(np.uint8),(1080,1920),interpolation=cv2.INTER_NEAREST).astype(bool)
ch2=(S!=clean).any(2)
r['STORY_1080x1920']={'pixel_alterati_area_orologio_vs_foto_ridotta':int((ch2&Mo).sum()),'pixel_alterati_lontano_dai_testi':int((ch2&~(cv2.GaussianBlur(aS,(0,0),7)>0)).sum())}
for name,arr in [('VECCIA_OMEGA_FIRST_LIGHT',S),('VECCIA_OMEGA_FIRST_LIGHT_HQ_1125x2000',N)]:
    im=Image.fromarray(arr); im.save(f'{OUT}/{name}.png',optimize=True); im.save(f'{OUT}/{name}.jpeg',quality=100,subsampling=0,optimize=True)
    j=Image.open(f'{OUT}/{name}.jpeg'); r[name+'.jpeg']=[list(j.size),{0:'4:4:4',1:'4:2:2',2:'4:2:0'}[JpegImagePlugin.get_sampling(j)]]
    p=np.array(Image.open(f'{OUT}/{name}.png').convert('RGB')); r[name+'.png_identico_al_render']=bool((p==arr).all())
print(json.dumps(r,indent=1,ensure_ascii=False)); json.dump(r,open(f'{OUT}/QC_report.json','w'),indent=1,ensure_ascii=False)
Image.fromarray(S).crop((60,1480,1020,1820)).save('bottom_zoom.png'); Image.fromarray(S).crop((250,220,830,360)).resize((1160,280),Image.LANCZOS).save('top_zoom.png')
