import cv2,numpy as np
o=cv2.imread('orig.png'); P=np.load('protect.npy').astype(bool)
f=o.astype(np.float32)/255; lab=cv2.cvtColor(f,cv2.COLOR_BGR2Lab)
L,a,b=lab[...,0],lab[...,1],lab[...,2]
import os
t=np.array([float(os.environ.get('TL','57.6')),float(os.environ.get('TA','8.45')),float(os.environ.get('TB','22.4'))],np.float32)
K=float(os.environ.get('LK','1')); print('target Lab',t)
far=~cv2.dilate(P.astype(np.uint8),np.ones((61,61),np.uint8)).astype(bool)
ma,mb=np.median(a[far]),np.median(b[far]); C=np.hypot(a,b); Cm=np.median(C[far]); print('mat median L a b C',np.median(L[far]),ma,mb,Cm)
ratio=np.clip(C/Cm,0,1.6)
# chroma: target hue, saturation variations of the mat preserved via chroma ratio
na=t[1]*ratio; nb=t[2]*ratio
# mat-likelihood: green hue (handles anti-aliased edge pixels softly)
hue_d=np.abs(np.angle((a+1j*b)/(ma+1j*mb)))
rt=b/np.maximum(-a,1e-3)
w=np.clip((-a-2)/6,0,1)*np.clip((0.95-rt)/0.2,0,1)
geo=np.load('geo.npy').astype(bool)
crown=np.array([(1097,673),(1107,657),(1120,627),(1160,615),(1193,628),(1235,665),(1252,703),(1252,735),(1228,762),(1207,769),(1177,762),(1160,755),(1130,768),(1100,788),(1062,815),(1050,808),(1063,795),(1087,779),(1097,747)],np.int32)
cp=np.zeros(P.shape,np.uint8); cv2.fillPoly(cp,[crown],1)
geo=geo&~cv2.dilate(cp,np.ones((5,5),np.uint8)).astype(bool)   # dial ellipse only
zone=np.zeros(P.shape,bool); zone[580:830,1045:1290]=True; zone&=~cv2.dilate(geo.astype(np.uint8),np.ones((15,15),np.uint8)).astype(bool)
# dial/movement: hard core = protection eroded 4px, plus geometric dial ellipse
core=cv2.erode(P.astype(np.uint8),np.ones((9,9),np.uint8)).astype(bool)|geo
# crown: hard core = polygon eroded 7px (metal body); outer 7px band = transition
core[zone]=cv2.erode(cp,np.ones((15,15),np.uint8)).astype(bool)[zone]
ring=P&~core
tube=np.zeros(P.shape,np.uint8); cv2.fillPoly(tube,[np.array([(1085,660),(1112,640),(1135,660),(1130,760),(1095,770),(1085,740)],np.int32)],1); tube=tube.astype(bool)
lw=np.where(zone&tube,np.clip((L-40)/8,0,1),np.clip((L-12)/10,0,1))   # tube metal (dark teal reflection) kept   # crown band: only bright mat (tube metal is L<40)
w_ring=w*lw
w=np.where(ring,w_ring,w); w[core]=0
np.save('core.npy',core); np.save('ring.npy',ring)
out=lab.copy()
Lm=np.median(L[far]); Ln=np.clip(t[0]+K*(L-Lm),0,100) if os.environ.get('TL') else L
out[...,0]=L*(1-w)+Ln*w
out[...,1]=a*(1-w)+na*w; out[...,2]=b*(1-w)+nb*w   # L untouched
r=np.clip(cv2.cvtColor(out,cv2.COLOR_Lab2BGR)*255,0,255).round().astype(np.uint8)
r[core]=o[core]; r[w==0]=o[w==0]
cv2.imwrite('master_bgr.png',r); np.save('w.npy',w)
print('changed',int((r!=o).any(2).sum()),'of',P.size,'| in core',int(((r!=o).any(2)&core).sum()),'| ring recoloured',int(((r!=o).any(2)&ring).sum()),'of',int(ring.sum()))
