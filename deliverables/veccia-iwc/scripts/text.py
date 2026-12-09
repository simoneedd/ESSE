import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
F='/tmp/claude-0/s/288066885725/scratchpad/fonts/'
base=Image.open('/home/user/ESSE/deliverables/veccia-iwc/VECCIA_IWC_STORY.png').convert('RGB'); W,H=base.size
def font(path,size,wght):
    f=ImageFont.truetype(F+path,size)
    try: f.set_variation_by_axes([wght])
    except Exception: pass
    return f
def fit(path,text,width,wght):
    s=200
    while font(path,s,wght).getlength(text)>width: s-=1
    return font(path,s,wght)
lines=[ # text, font, target width or size, baseline y, tracking
 ('VECCIA',font('a.ttf',118,500),None,330,0.06),
 ('IWC Pilot Chronograph',fit('a.ttf','IWC Pilot Chronograph',860,420),None,1545,0),
 ('Oltre ciò che il tempo mostra.',fit('b.ttf','Oltre ciò che il tempo mostra.',860,400),None,1650,0),
 ('Revisione completa presso il nostro laboratorio.',fit('a.ttf','Revisione completa presso il nostro laboratorio.',740,400),None,1745,0),
]
txt=Image.new('L',(W,H),0); d=ImageDraw.Draw(txt)
for t,f,_,y,tr in lines:
    if tr:
        sp=f.size*tr; tot=sum(f.getlength(c) for c in t)+sp*(len(t)-1); x=(W-tot)/2
        for c in t: d.text((x,y),c,font=f,fill=255,anchor='ls'); x+=f.getlength(c)+sp
    else:
        d.text((W/2,y),t,font=f,fill=255,anchor='ms')
    print(t,f.size)
cream=np.array([244,237,225],np.float32)
a=np.array(txt,np.float32)/255
sh=np.array(txt.filter(ImageFilter.GaussianBlur(3)).transform((W,H),Image.AFFINE,(1,0,-2,0,1,-3)),np.float32)/255*0.35
img=np.array(base,np.float32)
img=img*(1-sh[...,None])+np.array([60,45,30])*sh[...,None]
img=img*(1-a[...,None])+cream*a[...,None]
out=Image.fromarray(np.clip(img.round(),0,255).astype(np.uint8))
D='/home/user/ESSE/deliverables/veccia-iwc/'
out.save(D+'VECCIA_IWC_STORY_TEXT.png',optimize=True); out.save(D+'VECCIA_IWC_STORY_TEXT.jpeg',quality=100,subsampling=0)
# check: watch region untouched vs clean story
b=np.array(base); o=np.array(out); diff=(b!=o).any(2)
ys=np.nonzero(diff.any(1))[0]; print('rows with text:',[ (int(ys[0]),int(ys[np.argmax(np.diff(ys)>1)])), (int(ys[np.argmax(np.diff(ys)>1)+1]),int(ys[-1]))])
print('changed px in watch band 575-1400:',int(diff[575:1400].sum()))
out.resize((405,720),Image.LANCZOS).save('/tmp/claude-0/s/288066885725/scratchpad/v/txt_prev.jpg')
