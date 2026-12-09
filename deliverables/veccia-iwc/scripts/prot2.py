import cv2,numpy as np
from scipy import ndimage as ndi
im=cv2.imread('orig.png'); H,W=im.shape[:2]
lab=cv2.cvtColor(im.astype(np.float32)/255,cv2.COLOR_BGR2Lab); L,a,b=lab[...,0],lab[...,1],lab[...,2]
ratio=b/np.maximum(-a,1e-3)
mat=(a<-8)&(ratio<0.78)&(b>-5)&(L>3)
mat=cv2.morphologyEx(mat.astype(np.uint8),cv2.MORPH_OPEN,np.ones((3,3),np.uint8))
lab_,n=ndi.label(1-mat); comp=ndi.binary_fill_holes(lab_==lab_[1000,720]).astype(np.uint8)
# geometric dial core: ellipse fitted to the upper rim only, shrunk
cnts,_=cv2.findContours(comp,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); cnt=max(cnts,key=cv2.contourArea)[:,0]
up=cnt[(cnt[:,1]<1050)&(cnt[:,0]<1040)]
e=cv2.fitEllipse(up.reshape(-1,1,2).astype(np.float32)); print('rim ellipse',e)
geo=np.zeros((H,W),np.uint8); (cx,cy),(w,h),ang=e
cv2.ellipse(geo,((cx,cy),(w-12,h-12),ang),1,-1)
crown=np.array([(1097,673),(1107,657),(1120,627),(1160,615),(1193,628),(1235,665),(1252,703),(1252,735),(1228,762),(1207,769),(1177,762),(1160,755),(1130,768),(1100,788),(1062,815),(1050,808),(1063,795),(1087,779),(1097,747)],np.int32)
cv2.fillPoly(geo,[crown],1)
outside_geo=int((geo&(1-comp)).sum()); print('geo px not in colour comp:',outside_geo)
P=cv2.dilate(((comp|geo)>0).astype(np.uint8),np.ones((3,3),np.uint8))
np.save('protect.npy',P); np.save('geo.npy',geo); print('protected',int(P.sum()))
ov=im.copy(); cs,_=cv2.findContours(P,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); cv2.drawContours(ov,cs,-1,(0,0,255),1)
cs,_=cv2.findContours(geo,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); cv2.drawContours(ov,cs,-1,(255,0,0),1)
cv2.imwrite('ov2_bot.png',cv2.resize(ov[1300:1520,300:1150],None,fx=1.5,fy=1.5,interpolation=cv2.INTER_NEAREST))
cv2.imwrite('ov2_top.png',cv2.resize(ov[590:720,450:1100],None,fx=2,fy=2,interpolation=cv2.INTER_NEAREST))
cv2.imwrite('ov2_cr.png',cv2.resize(ov[590:830,1030:1280],None,fx=3,fy=3,interpolation=cv2.INTER_NEAREST))
