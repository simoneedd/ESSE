import sys, numpy as np
from PIL import Image, ImageDraw
d=sys.argv[1]; out=sys.argv[2]
o=Image.open(f'{d}/_orig_upright.png').convert('RGB'); r=Image.open(f'{d}/IMG_1351_demoire_master.png').convert('RGB')
spots={'busto_onde':(740,1010),'busto_bordo_collana':(560,760),'cuscino':(1180,1300),'vassoio_onde':(640,1830)}
rows=[]
for name,(cx,cy) in spots.items():
    tiles=[]
    for z in (1,2,4):
        w=h=400//z
        box=(cx-w//2,cy-h//2,cx+w//2,cy+h//2)
        for im in (o,r): tiles.append(im.crop(box).resize((400,400),Image.NEAREST))
    row=Image.new('RGB',(6*400+50,430),'white'); dr=ImageDraw.Draw(row)
    for i,t in enumerate(tiles): row.paste(t,(i*400+(i//2)*25,30))
    dr.text((5,5),f'{name}   100% prima | 100% dopo   ||   200% prima | 200% dopo   ||   400% prima | 400% dopo',fill='black')
    rows.append(row)
sheet=Image.new('RGB',(rows[0].width,430*len(rows)),'white')
for i,rw in enumerate(rows): sheet.paste(rw,(0,i*430))
sheet.save(out)
