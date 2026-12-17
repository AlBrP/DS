"""Measure RGB at the front, back and profile of the supplied turnaround.
Only needed to regenerate the vertex palette from the source JPEG.
"""
import sys,cv2,numpy as np
from scipy.ndimage import distance_transform_edt,gaussian_filter
from pathlib import Path
im=cv2.imread(sys.argv[1])[:,:,::-1].astype(float)
assert im.shape[:2]==(1057,2365)
def sample(x):
    rgb=im[550:1017,x-112:x+113]
    r,g,b=rgb.transpose(2,0,1)
    y,u=np.mgrid[550:1017,-112:113]
    keep=(r>33)&(r<86)&(g>r+2)&(b>r+14)&(b<r+45)
    if x==958:keep&=(y>=625)|((y>=570)&(u<-20))
    else:keep&=y>=(568 if x==402 else 556)
    if x==402:keep&=y<=982+np.clip((np.abs(u)-72)*.65,0,14)
    if x==1504:keep&=y<1009
    if x==958:keep&=y<=985+np.clip((u+28)*.37,0,28)
    rgb=rgb[tuple(distance_transform_edt(~keep,return_distances=False,return_indices=True))]
    return gaussian_filter(rgb,(.62,.62,0)).round().astype('uint8')
np.savez_compressed(Path(__file__).with_name('denim.npz'),front=sample(402),back=sample(1504),profile=sample(958))
