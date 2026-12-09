import cv2,numpy as np
im=cv2.imread('orig.png'); H,W=im.shape[:2]
rough=np.array([(490,700),(560,668),(645,660),(652,600),(705,588),(740,598),(748,655),(795,660),(805,625),(830,612),(880,615),(910,640),(912,700),(950,712),(990,700),(1045,705),(1068,745),(1060,800),(1120,850),(1200,925),(1205,985),(1120,990),(1090,980),(1085,1150),(1100,1260),(1090,1310),(950,1310),(800,1330),(650,1320),(560,1290),(480,1230),(430,1150),(410,1060),(415,980),(450,870),(480,780)],np.int32)
pf=np.zeros((H,W),np.uint8); cv2.fillPoly(pf,[rough],1)
gc=np.full((H,W),cv2.GC_BGD,np.uint8)
big=cv2.dilate(pf,np.ones((41,41),np.uint8))
gc[big==1]=cv2.GC_PR_BGD
gc[pf==1]=cv2.GC_PR_FGD
sm=cv2.erode(pf,np.ones((61,61),np.uint8)); gc[sm==1]=cv2.GC_FGD
x0,y0,x1,y1=350,520,1280,1400
sub=gc[y0:y1,x0:x1].copy(); bg=np.zeros((1,65),np.float64); fg=bg.copy()
cv2.grabCut(im[y0:y1,x0:x1],sub,None,bg,fg,6,cv2.GC_INIT_WITH_MASK)
m=np.zeros((H,W),np.uint8); m[y0:y1,x0:x1]=((sub==1)|(sub==3)).astype(np.uint8)
np.save('head_gc.npy',m)
ov=im.copy(); ov[m==0]=(ov[m==0]*0.35).astype(np.uint8)
cnts,_=cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); cv2.drawContours(ov,cnts,-1,(0,0,255),1)
cv2.polylines(ov,[rough],True,(255,0,0),1)
cv2.imwrite('ov_head.png',ov[560:1340,380:1230])
