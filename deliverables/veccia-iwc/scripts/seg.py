import cv2,numpy as np
from scipy import ndimage as ndi
im=cv2.imread('orig.png'); H,W=im.shape[:2]
lab=cv2.cvtColor(im.astype(np.float32)/255,cv2.COLOR_BGR2Lab)
a,b=lab[...,1],lab[...,2]
green=(a<-10)&(b>-5)&(b<30)
g=cv2.morphologyEx(green.astype(np.uint8),cv2.MORPH_OPEN,np.ones((3,3),np.uint8))
notmat=(1-g)
lab_,n=ndi.label(notmat); comp=lab_==lab_[1000,720]
comp=ndi.binary_fill_holes(comp)
ys,xs=np.nonzero(comp); print('color comp bbox',xs.min(),xs.max(),ys.min(),ys.max(),comp.sum())
np.save('colorwatch.npy',comp)
ov=im.copy(); ov[~comp]=(ov[~comp]*0.3).astype(np.uint8)
cv2.imwrite('ov_comp.png',cv2.resize(ov[550:1550,230:1300],None,fx=0.8,fy=0.8))
