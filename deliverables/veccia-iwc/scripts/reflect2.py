import cv2,numpy as np
m=cv2.imread('master_bgr.png'); P=np.load('protect.npy').astype(bool)
lab=cv2.cvtColor(m.astype(np.float32)/255,cv2.COLOR_BGR2Lab); L,a,b=lab[...,0],lab[...,1],lab[...,2]
t=cv2.cvtColor(np.array([[[100,132,166]]],np.float32)/255,cv2.COLOR_BGR2Lab)[0,0]
zone=cv2.dilate(P.astype(np.uint8),np.ones((7,7),np.uint8)).astype(bool)   # watch + its edge
w=np.clip((-a-3)/6,0,1); w[~zone]=0
ratio=np.clip(np.hypot(a,b)/33.66,0,1.6)
out=lab.copy(); out[...,1]=a*(1-w)+t[1]*ratio*w; out[...,2]=b*(1-w)+t[2]*ratio*w
r=np.clip(cv2.cvtColor(out,cv2.COLOR_Lab2BGR)*255,0,255).round().astype(np.uint8)
f=m.copy(); f[w>0]=r[w>0]; cv2.imwrite('master2_bgr.png',f)
lab2=cv2.cvtColor(f.astype(np.float32)/255,cv2.COLOR_BGR2Lab)
print('changed vs previous master',int((f!=m).any(2).sum()))
print('pixels still green (a*<-5) in whole image:',int((lab2[...,1]<-5).sum()),' a*<-3:',int((lab2[...,1]<-3).sum()))
print('max L dev',float(np.abs(lab2[...,0]-L)[(f!=m).any(2)].max()))
