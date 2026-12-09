import cv2,numpy as np
o=cv2.imread('orig.png'); r=cv2.imread('ret_v2.png').astype(np.float32)
m=np.load('mask_body.npy')
mm=cv2.erode(m,np.ones((5,5),np.uint8)).astype(np.float32); a=cv2.GaussianBlur(mm,(0,0),1.5)*mm
lab=cv2.cvtColor(r.astype(np.uint8),cv2.COLOR_BGR2Lab).astype(np.float32)
L=lab[...,0]; Lb=cv2.GaussianBlur(L,(0,0),10)
L2=L+0.12*(L-Lb)                      # gentle clarity -> reflections pop
lab[...,0]=L*(1-a)+np.clip(L2,0,255)*a
f=cv2.cvtColor(np.clip(np.round(lab),0,255).astype(np.uint8),cv2.COLOR_Lab2BGR)
f[a<=0]=r.astype(np.uint8)[a<=0]; f[m==0]=o[m==0]
cv2.imwrite('final_bgr.png',f); print('changed',int((f!=o).any(2).sum()))
