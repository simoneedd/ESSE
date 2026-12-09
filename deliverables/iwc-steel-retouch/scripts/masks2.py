import cv2,numpy as np
from scipy import ndimage as ndi
im=cv2.imread('orig.png'); H,W=im.shape[:2]
gc=np.load('head_gc.npy')
E=((739.19,999.05),(481.20,530.86),163.334)
prot=np.zeros((H,W),np.uint8)
cv2.ellipse(prot,((E[0]),(E[1][0]+24,E[1][1]+24),E[2]),1,-1)   # +12px radial margin
L=cv2.GaussianBlur(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY),(9,9),0)
cand=(gc==1)&(prot==0)&(L>42)
cand=cv2.morphologyEx(cand.astype(np.uint8),cv2.MORPH_OPEN,np.ones((5,5),np.uint8))
lab,n=ndi.label(cand); sz=ndi.sum(cand,lab,range(1,n+1))
keep=np.isin(lab,1+np.nonzero(sz>800)[0])
np.save('cand.npy',keep); np.save('prot.npy',prot)
ov=im.copy(); ov[~keep]=(ov[~keep]*0.3).astype(np.uint8)
cnts,_=cv2.findContours(keep.astype(np.uint8),cv2.RETR_LIST,cv2.CHAIN_APPROX_NONE); cv2.drawContours(ov,cnts,-1,(0,0,255),1)
cv2.imwrite('ov_cand.png',ov[560:1340,380:1230])
