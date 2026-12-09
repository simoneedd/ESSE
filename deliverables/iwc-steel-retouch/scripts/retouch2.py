import cv2,numpy as np
from scipy import ndimage as ndi
o=cv2.imread('orig.png'); H,W=o.shape[:2]
steel=np.load('steel_mask.npy').astype(np.uint8)
# --- part masks ---
cp=np.zeros((H,W),np.uint8)
cv2.rectangle(cp,(640,580),(752,668),1,-1)                       # pusher 2h
cv2.rectangle(cp,(792,600),(918,704),1,-1)                       # crown
cv2.fillPoly(cp,[np.array([(952,735),(995,698),(1052,698),(1075,745),(1062,802),(1025,815),(972,792)],np.int32)],1) # pusher 4h
cp&=steel; body=steel&(1-cp)
np.save('mask_crown_pushers.npy',cp); np.save('mask_body.npy',body)
y0,y1,x0,x1=560,1340,380,1230
def run(img,m,T,K,sig):
    L=cv2.cvtColor(img.astype(np.uint8),cv2.COLOR_BGR2GRAY).astype(np.float32)
    Ls=cv2.GaussianBlur(L,(0,0),1.2)
    gx=cv2.Sobel(Ls,cv2.CV_32F,1,0,3); gy=cv2.Sobel(Ls,cv2.CV_32F,0,1,3); wm=m.astype(np.float32)
    sm=lambda a: cv2.GaussianBlur(a*wm,(0,0),sig)/(cv2.GaussianBlur(wm,(0,0),sig)+1e-6)
    Jxx,Jyy,Jxy=sm(gx*gx),sm(gy*gy),sm(gx*gy)
    th=0.5*np.arctan2(2*Jxy,Jxx-Jyy)+np.pi/2
    coh=np.sqrt((Jxx-Jyy)**2+4*Jxy**2)/(Jxx+Jyy+1e-6)
    yy,xx=np.mgrid[0:img.shape[0],0:img.shape[1]].astype(np.float32)
    c,s=np.cos(th).astype(np.float32),np.sin(th).astype(np.float32)
    med_o=np.median(np.stack([cv2.remap(img,xx+t*c,yy+t*s,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT) for t in range(-K,K+1)]),0)
    med_i=np.dstack([cv2.medianBlur(img[...,k].astype(np.uint8),5).astype(np.float32) for k in range(3)])
    wo=np.clip((coh-0.12)/0.3,0,1)[...,None]           # brushed -> oriented, isotropic otherwise
    med=med_o*wo+med_i*(1-wo)
    r=img-med; rl=r.mean(2,keepdims=True)
    res=img-(rl-np.clip(rl,-T,T))
    w=np.clip((np.abs(rl)-T)/(2*T),0,1); res=res-(r-rl)*w
    return res
img=o[y0:y1,x0:x1].astype(np.float32); m=body[y0:y1,x0:x1]
import os; P=int(os.environ.get('P','2'))
a=run(img,m,4,10,25); a=run(a,m,5,8,25)
if P>=3: a=run(a,m,4,12,30)
mm=cv2.erode(m,np.ones((5,5),np.uint8)).astype(np.float32); al=(cv2.GaussianBlur(mm,(0,0),1.0)*mm)[...,None]
res=img*(1-al)+a*al
full=o.copy(); full[y0:y1,x0:x1]=np.clip(np.round(res),0,255).astype(np.uint8)
# --- crown & pushers: isolated spot healing only ---
L=cv2.cvtColor(o,cv2.COLOR_BGR2GRAY).astype(np.float32)
md=cv2.medianBlur(L.astype(np.uint8),7).astype(np.float32)
rr=L-md; inner=cv2.erode(cp,np.ones((5,5),np.uint8))
cand=((np.abs(rr)>22)&(inner==1)).astype(np.uint8)
lab,n=ndi.label(cand,np.ones((3,3)))
sz=ndi.sum(cand,lab,range(1,n+1)); 
spots=np.isin(lab,1+np.nonzero(sz<=10)[0]).astype(np.uint8)
spots=cv2.dilate(spots,np.ones((3,3),np.uint8))&inner
heal=cv2.inpaint(o,spots,3,cv2.INPAINT_TELEA)
full[spots==1]=heal[spots==1]
print('spots crown/pushers:',int(spots.sum()))
full[body+spots==0]=o[body+spots==0]   # strict: only body or healed spots
cv2.imwrite('ret_v2.png',full)
