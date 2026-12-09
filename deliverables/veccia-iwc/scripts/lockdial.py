import cv2,numpy as np
o=cv2.imread('orig.png'); f=cv2.imread('master2_pre.png'); geo=np.load('geo.npy').astype(bool)
H,W=o.shape[:2]
face=cv2.erode(geo.astype(np.uint8),np.ones((9,9),np.uint8)).astype(bool)   # dial face, rim excluded
hands=np.zeros((H,W),np.uint8)
cv2.fillPoly(hands,[np.array([(458,965),(700,965),(735,985),(705,1042),(458,1042)],np.int32)],1)       # hour hand
cv2.fillPoly(hands,[np.array([(720,972),(1105,1060),(1100,1090),(720,1025)],np.int32)],1)               # minute hand
cv2.circle(hands,(718,990),38,1,-1)                                                                     # centre/cannon
cv2.line(hands,(458,718),(735,988),1,13); cv2.line(hands,(735,988),(795,1068),1,19)                      # chrono seconds hand + tail
hands=hands.astype(bool)
lock=face&~hands; lock[580:830,1040:1290]=False   # crown not part of the dial
ch=(o!=f).any(2)
print('changes on dial face outside hands before lock:',int((ch&lock).sum()),'| on hands:',int((ch&hands).sum()))
f[lock]=o[lock]; cv2.imwrite('master2_bgr.png',f); np.save('dial_lock.npy',lock); np.save('hands.npy',hands)
ov=o.copy(); cs,_=cv2.findContours(hands.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); cv2.drawContours(ov,cs,-1,(0,0,255),1)
cv2.imwrite('hands_ov.png',cv2.resize(ov[700:1110,430:1120],None,fx=1,fy=1))
