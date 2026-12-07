def transform(start, dx, dy, handle='move', snap=True):
    x,y,w,h=start
    def s(v):
        if snap:
            for edge in (0.,.5,1.):
                if abs(v-edge)<.012: return edge
        return v
    if handle=='move':
        nx=s(x+dx); ny=s(y+dy)
        if snap and abs(nx+w-1)<.012: nx=1-w
        if snap and abs(ny+h-1)<.012: ny=1-h
        return max(0,min(1-w,nx)),max(0,min(1-h,ny)),w,h
    l,t,r,b=x,y,x+w,y+h
    if 'l' in handle:l=max(0,min(r-.02,s(l+dx)))
    if 'r' in handle:r=min(1,max(l+.02,s(r+dx)))
    if 't' in handle:t=max(0,min(b-.02,s(t+dy)))
    if 'b' in handle:b=min(1,max(t+.02,s(b+dy)))
    return l,t,r-l,b-t
