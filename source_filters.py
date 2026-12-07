import cv2
import numpy as np

DEFAULTS=dict(crop_left=0,crop_right=0,crop_top=0,crop_bottom=0,rotation=0,flip_x=False,flip_y=False,opacity=100,brightness=0,contrast=100,saturation=100,chroma=False,chroma_threshold=45)

def apply(img,s,w,h):
    f={**DEFAULTS,**s}; ih,iw=img.shape[:2]
    l,r,t,b=[max(0,min(90,float(f[k])))/100 for k in ('crop_left','crop_right','crop_top','crop_bottom')]
    x=min(iw-1,int(iw*l)); y=min(ih-1,int(ih*t)); img=img[y:max(y+1,ih-int(ih*b)),x:max(x+1,iw-int(iw*r))]
    if img.ndim==2: img=cv2.cvtColor(img,cv2.COLOR_GRAY2BGRA)
    elif img.shape[2]==3: img=cv2.cvtColor(img,cv2.COLOR_BGR2BGRA)
    else: img=img.copy()
    if f['flip_x']: img=cv2.flip(img,1)
    if f['flip_y']: img=cv2.flip(img,0)
    rgb=img[:,:,:3]
    if f['chroma']:
        blue,green,red=cv2.split(rgb.astype(np.int16)); mask=(green-np.maximum(blue,red))>=f['chroma_threshold']; img[:,:,3][mask]=0
    if f['brightness'] or f['contrast']!=100 or f['saturation']!=100:
        rgb=np.clip((rgb.astype(np.float32)-128)*f['contrast']/100+128+f['brightness']*2.55,0,255).astype(np.uint8)
        hsv=cv2.cvtColor(rgb,cv2.COLOR_BGR2HSV); hsv[:,:,1]=np.clip(hsv[:,:,1].astype(np.float32)*f['saturation']/100,0,255).astype(np.uint8); img[:,:,:3]=cv2.cvtColor(hsv,cv2.COLOR_HSV2BGR)
    img[:,:,3]=(img[:,:,3].astype(np.float32)*f['opacity']/100).astype(np.uint8)
    img=cv2.resize(img,(w,h))
    if f['rotation']%360: img=cv2.warpAffine(img,cv2.getRotationMatrix2D(((w-1)/2,(h-1)/2),-f['rotation'],1),(w,h),borderMode=cv2.BORDER_CONSTANT,borderValue=(0,0,0,0))
    return img
