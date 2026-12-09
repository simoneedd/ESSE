import cv2,numpy as np,hashlib,json,sys
from PIL import Image, ImageOps
OUT=sys.argv[1]
src=Image.open('/root/.claude/uploads/696760b1-e19c-5a32-ba96-cae7130f75dd/c4535257-image.jpg')
icc=src.info.get('icc_profile')
orig=np.array(ImageOps.exif_transpose(src).convert('RGB'))
fin=cv2.cvtColor(cv2.imread('final_bgr.png'),cv2.COLOR_BGR2RGB)
steel=np.load('steel_mask.npy').astype(bool); prot=np.load('prot.npy').astype(bool)
Image.fromarray(fin).save(f'{OUT}/IWC_STEEL_RETOUCH_FINAL.png',icc_profile=icc,optimize=True)
Image.fromarray(fin).save(f'{OUT}/IWC_STEEL_RETOUCH_FINAL.jpeg',quality=100,subsampling=0,icc_profile=icc)
# --- QC on the written PNG ---
png=np.array(Image.open(f'{OUT}/IWC_STEEL_RETOUCH_FINAL.png').convert('RGB'))
diff=(png.astype(int)-orig.astype(int)); ch=(diff!=0).any(2)
r={}
r['dimensioni_originale']=list(orig.shape[:2][::-1]); r['dimensioni_png']=list(png.shape[:2][::-1])
r['pixel_totali']=int(ch.size)
r['pixel_modificati_totali']=int(ch.sum())
r['pixel_maschera_acciaio']=int(steel.sum())
r['pixel_area_protetta_quadrante_vetro']=int(prot.sum())
r['pixel_modificati_in_area_protetta']=int((ch&prot).sum())
r['pixel_modificati_fuori_maschera_acciaio']=int((ch&~steel).sum())
r['sha256_area_protetta_originale']=hashlib.sha256(orig[prot].tobytes()).hexdigest()
r['sha256_area_protetta_finale']=hashlib.sha256(png[prot].tobytes()).hexdigest()
r['sha256_fuori_maschera_originale']=hashlib.sha256(orig[~steel].tobytes()).hexdigest()
r['sha256_fuori_maschera_finale']=hashlib.sha256(png[~steel].tobytes()).hexdigest()
d=np.abs(diff).max(2)[steel]
r['delta_medio_in_acciaio']=round(float(d.mean()),3); r['delta_max_in_acciaio']=int(d.max())
r['quota_acciaio_modificata_%']=round(100*float((ch&steel).sum())/steel.sum(),2)
jp=Image.open(f'{OUT}/IWC_STEEL_RETOUCH_FINAL.jpeg'); r['jpeg_size']=list(jp.size)
from PIL import JpegImagePlugin
r['jpeg_subsampling']={0:'4:4:4',1:'4:2:2',2:'4:2:0'}.get(JpegImagePlugin.get_sampling(jp))
print(json.dumps(r,indent=1,ensure_ascii=False)); json.dump(r,open(f'{OUT}/QC_report.json','w'),indent=1,ensure_ascii=False)
# diff map
dm=np.zeros_like(orig); amp=np.clip(np.abs(diff).max(2)*12,0,255).astype(np.uint8)
dm[...,0]=amp; dm[...,1]=amp//3
g=(cv2.cvtColor(orig,cv2.COLOR_RGB2GRAY)*0.25).astype(np.uint8)
base=np.dstack([g,g,g]); base[ch]=dm[ch]; 
cb=base.copy(); cnt,_=cv2.findContours(prot.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
cv2.drawContours(cb,cnt,-1,(0,160,255),2)
cnt2,_=cv2.findContours(steel.astype(np.uint8),cv2.RETR_LIST,cv2.CHAIN_APPROX_NONE); cv2.drawContours(cb,cnt2,-1,(0,255,0),1)
Image.fromarray(cb[540:1360,360:1240]).save(f'{OUT}/IWC_diff_map.png')
# before/after closeups
def pair(x0,y0,x1,y1,s):
    A=cv2.resize(orig[y0:y1,x0:x1],None,fx=s,fy=s,interpolation=cv2.INTER_CUBIC)
    B=cv2.resize(png[y0:y1,x0:x1],None,fx=s,fy=s,interpolation=cv2.INTER_CUBIC)
    return np.hstack([A,np.full((A.shape[0],8,3),255,np.uint8),B])
rows=[pair(860,680,1200,1000,2),pair(490,650,920,790,2)[:, :]]
w=max(x.shape[1] for x in rows)
rows=[np.pad(x,((0,8),(0,w-x.shape[1]),(0,0)),constant_values=255) for x in rows]
Image.fromarray(np.vstack(rows)).save(f'{OUT}/IWC_before_after_closeup.jpg',quality=95)
Image.fromarray(pair(420,950,720,1320,2)).save(f'{OUT}/IWC_before_after_closeup_left.jpg',quality=95)
