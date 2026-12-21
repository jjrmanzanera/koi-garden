import OpenEXR,numpy as np
def R(f):
    ch=OpenEXR.File(f).channels(); 
    if 'RGBA' in ch: return ch['RGBA'].pixels.astype(np.float32)
    if 'RGB' in ch: a=ch['RGB'].pixels.astype(np.float32); return np.dstack([a,np.ones(a.shape[:2],np.float32)])
    raise Exception(list(ch))
