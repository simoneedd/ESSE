import cv2,numpy as np,hashlib,json,sys
from PIL import Image, ImageOps, JpegImagePlugin
OUT=sys.argv[1]
src=Image.open('/root/.claude/uploads/696760b1-e19c-5a32-ba96-cae7130f75dd/3bef8b64-image.jpg')
orig=np.array(ImageOps.exif_transpose(src).convert('RGB'))
m=cv2.cvtColor(cv2.imread('master2_bgr.png'),cv2.COLOR_BGR2RGB)
core=np.load('core.npy'); ring=np.load('ring.npy'); P=np.load('protect.npy').astype(bool)
cp=np.zeros(core.shape,np.uint8)
Image.fromarray(m).save(f'{OUT}/VECCIA_IWC_MASTER.png',optimize=True)
M=np.array(Image.open(f'{OUT}/VECCIA_IWC_MASTER.png').convert('RGB'))
d=(M.astype(int)-orig.astype(int)); ch=(d!=0).any(2)
lab=cv2.cvtColor(orig.astype(np.float32)/255,cv2.COLOR_RGB2Lab)
r={'dimensioni':[int(M.shape[1]),int(M.shape[0])],
 'pixel_totali':int(ch.size),'pixel_modificati':int(ch.sum()),
 'area_protetta_orologio_px':int(core.sum()),
 'pixel_modificati_area_protetta':int((ch&core).sum()),
 'sha256_area_protetta_orig':hashlib.sha256(orig[core].tobytes()).hexdigest(),
 'sha256_area_protetta_master':hashlib.sha256(M[core].tobytes()).hexdigest(),
 'fascia_di_transizione_px':int(ring.sum()),
 'fascia_transizione_ricolorati':int((ch&ring).sum()),
 'ricolorati_in_fascia_con_tinta_non_verde':int((ch&ring&~(lab[...,1]<-2)).sum()),
 'luminanza_L_max_scarto_su_tappetino':0.0}
labM=cv2.cvtColor(M.astype(np.float32)/255,cv2.COLOR_RGB2Lab)
r['luminanza_L_max_scarto_su_tappetino']=round(float(np.abs(labM[...,0]-lab[...,0])[ch].max()),3)
r['luminanza_L_scarto_medio']=round(float(np.abs(labM[...,0]-lab[...,0])[ch].mean()),4)
# 400% crops of dial text (identity check)
regions={'40_sotto_8':(585,1338,650,1385),'IWC_SCHAFFHAUSEN':(740,780,920,900),'data_VEN_19':(780,880,980,960),'SWISS_MADE':(860,1200,1010,1330),'AUTOMATIC':(860,920,990,990)}
chc=ch&core
r['orologio_pixel_ricolorati_riflessi']=int(chc.sum())
r['orologio_riflessi_scarto_L_max']=round(float(np.abs(labM[...,0]-lab[...,0])[chc].max()),3) if chc.any() else 0
r['orologio_pixel_modificati_non_verdi_in_origine']=int((chc&~(lab[...,1]<-3)).sum())
r['pixel_verdi_residui_a<-5']=int((labM[...,1]<-5).sum())
lock=np.load('dial_lock.npy')
r['quadrante_bloccato_px']=int(lock.sum())
r['quadrante_bloccato_pixel_modificati']=int((ch&lock).sum())
r['sha256_quadrante_orig']=hashlib.sha256(orig[lock].tobytes()).hexdigest()
r['sha256_quadrante_master']=hashlib.sha256(M[lock].tobytes()).hexdigest()
r['crop_identici']={k:bool((M[y0:y1,x0:x1]==orig[y0:y1,x0:x1]).all()) for k,(x0,y0,x1,y1) in regions.items()}
# story 9:16
H,W=M.shape[:2]; cw=round(H*9/16); ys,xs=np.nonzero(core); cx=(xs.min()+xs.max())//2
x0=int(np.clip(cx-cw//2,0,W-cw)); r['story_crop_x']=[x0,x0+cw]; r['orologio_bbox_x']=[int(xs.min()),int(xs.max())]
assert xs.min()>x0 and xs.max()<x0+cw
st=Image.fromarray(M[:,x0:x0+cw]).resize((1080,1920),Image.LANCZOS)
st.save(f'{OUT}/VECCIA_IWC_STORY.png',optimize=True); st.save(f'{OUT}/VECCIA_IWC_STORY.jpeg',quality=100,subsampling=0)
j=Image.open(f'{OUT}/VECCIA_IWC_STORY.jpeg'); r['story_jpeg']=[j.size,{0:'4:4:4',1:'4:2:2',2:'4:2:0'}[JpegImagePlugin.get_sampling(j)]]
r['story_png']=list(Image.open(f'{OUT}/VECCIA_IWC_STORY.png').size)
# difference map
amp=np.abs(d).max(2); g=(cv2.cvtColor(orig,cv2.COLOR_RGB2GRAY)*0.3).astype(np.uint8)
dm=np.dstack([g,g,g]); dm[ch]=np.stack([np.clip(80+amp[ch]*2,0,255),np.clip(amp[ch],0,160),np.zeros(ch.sum())],1).astype(np.uint8)
cs,_=cv2.findContours(core.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); cv2.drawContours(dm,cs,-1,(0,200,255),2)
Image.fromarray(dm).save(f'{OUT}/VECCIA_DIFFERENCE_MAP.png',optimize=True)
# 400% dial check sheet
tiles=[]
for k,(x0_,y0_,x1_,y1_) in regions.items():
    a=cv2.resize(orig[y0_:y1_,x0_:x1_],None,fx=4,fy=4,interpolation=cv2.INTER_NEAREST); b=cv2.resize(M[y0_:y1_,x0_:x1_],None,fx=4,fy=4,interpolation=cv2.INTER_NEAREST)
    t=np.hstack([a,np.full((a.shape[0],8,3),255,np.uint8),b]); tiles.append(t)
wmax=max(t.shape[1] for t in tiles); tiles=[np.pad(t,((0,10),(0,wmax-t.shape[1]),(0,0)),constant_values=255) for t in tiles]
Image.fromarray(np.vstack(tiles)).save(f'{OUT}/VECCIA_CHECK_400.png',optimize=True)
print(json.dumps(r,indent=1,ensure_ascii=False,default=str)); json.dump(r,open(f'{OUT}/QC_report.json','w'),indent=1,ensure_ascii=False,default=str)
