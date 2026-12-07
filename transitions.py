import time
import cv2
import numpy as np

def blend(old,new,progress,kind):
    p=max(0.,min(1.,progress))
    if kind=='Cut' or p>=1: return new
    if kind=='Fade': return cv2.addWeighted(old,1-p,new,p,0)
    n=int(new.shape[1]*p)
    return np.concatenate((old[:,n:],new[:,:n]),axis=1)
