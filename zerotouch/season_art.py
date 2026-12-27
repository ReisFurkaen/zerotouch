"""Fit the steel faceplate and cloth hood without changing the camera frame."""
from functools import lru_cache
import math
from pathlib import Path

import numpy as np
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage

from .mfy.season_face import MASK_UV


@lru_cache(maxsize=2)
def _image(part):
    image = QImage(str(Path(__file__).with_name('assets')/f'doomsday-{part}.png'))
    if image.isNull() or not image.hasAlphaChannel():
        raise RuntimeError(f'Doomsday {part} is missing or invalid')
    return image.convertToFormat(QImage.Format_RGBA8888_Premultiplied)


@lru_cache(maxsize=1)
def companion_icon():
    return _image('mask').scaledToHeight(196,Qt.SmoothTransformation)


@lru_cache(maxsize=2)
def texture_levels(part):
    import cv2
    source = _image(part)
    level = np.frombuffer(source.constBits(),np.uint8).reshape(source.height(),source.width(),4)
    levels = [level]
    for _ in range(3):
        levels.append(cv2.resize(levels[-1],None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA))
    return levels


def _basis(points,anchors):
    # Thin plate spline radial kernel, with its continuous limit at r = 0.
    dx = points[:,0,None]-anchors[:,0]
    dy = points[:,1,None]-anchors[:,1]
    r2 = dx*dx+dy*dy
    return r2*np.log(np.maximum(r2,1e-12))


def _mask_map(head,left,top,width,height,texture):
    """Inverse fit on a small grid. Regularization keeps adjacent plates rigid."""
    import cv2
    origin = np.array([left,top],np.float64)
    unit = 150.*head.scale
    anchors = (head.landmarks-origin)/unit
    n = len(anchors)
    affine = np.column_stack((np.ones(n),anchors))
    system = np.zeros((n+3,n+3),np.float64)
    system[:n,:n] = _basis(anchors,anchors)+np.eye(n)*.006
    system[:n,n:] = affine
    system[n:,:n] = affine.T
    ok,weights = cv2.solve(system,np.pad(MASK_UV,((0,3),(0,0))),flags=cv2.DECOMP_LU)
    if not ok:
        return None

    cols,rows = min(48,max(8,width//4)),min(48,max(8,height//4))
    x = ((np.arange(cols)+.5)*width/cols-.5)/unit
    y = ((np.arange(rows)+.5)*height/rows-.5)/unit
    grid = np.stack(np.meshgrid(x,y),axis=-1).reshape(-1,2)
    features = np.column_stack((_basis(grid,anchors),np.ones(len(grid)),grid))
    uv = cv2.gemm(features,weights,1.,None,0.).reshape(rows,cols,2)
    uv = (uv+.5)*(np.array(texture.shape[1::-1])/[1122.,1402.])-.5
    return cv2.resize(uv.astype(np.float32),(width,height),interpolation=cv2.INTER_LINEAR)


def _hood(head,bounds,frame_shape):
    """Anchor the opening to the temples and let the neck folds rest below the jaw."""
    import cv2
    h,w = frame_shape
    brow,chin,temple_l,temple_r,eye_l,eye_r = head.landmarks[[0,9,4,14,18,21]]
    roll = math.atan2(*(eye_r-eye_l)[::-1])
    c,s = math.cos(roll),math.sin(roll)
    axis = np.array([-s,c])
    center = (temple_l+temple_r)*.5
    center += axis*(axis@((eye_l+eye_r)*.5-center))
    face_h = max(146.*head.scale,float(axis@(chin-brow)))
    face_w = max(.77*face_h,math.dist(temple_l,temple_r))
    # Native cloth coordinates: 610 px between the temples, hairline at
    # row 310 and jaw at 1025. Keep the eye openings clear even when nodding.
    sx,sy = face_w/610.,face_h/715.
    eyes = np.clip(310.+axis@(center-brow)/sy,552.,660.)
    cx,cy = center
    half_w = 561.*sx
    above,below = eyes*sy,(1402.-eyes)*sy
    spread = half_w+abs(s)*max(above,below)
    x0,y0,x1,y1 = bounds
    left = max(0,min(x0,math.floor(cx-spread)))
    top = max(0,min(y0,math.floor(cy-above-abs(s)*half_w)))
    right = min(w,max(x1,math.ceil(cx+spread)))
    bottom = min(h,max(y1,math.ceil(cy+below+abs(s)*half_w)))
    width,height = right-left,bottom-top
    cols,rows = max(4,width//4),max(4,height//4)
    x = (np.arange(cols,dtype=np.float32)+.5)*(width/cols)+left-.5-float(cx)
    y = (np.arange(rows,dtype=np.float32)[:,None]+.5)*(height/rows)+top-.5-float(cy)
    u,v = c*x+s*y,c*y-s*x
    # Blend into a nearly upright wrap, pivoting just under the jaw.
    pivot = (970.-float(eyes))*sy
    neck = np.clip((v-pivot)/(330.*sy),0.,1.)
    neck = .82*neck*neck*(3.-2.*neck)
    u += neck*(x+s*pivot-u)
    v += neck*(y+(1.-c)*pivot-v)
    u,v = 555.+u/sx,float(eyes)+v/sy
    level = min(3,max(0,int(math.log2(1./max(sx,sy)))))
    texture = texture_levels('cowl')[level]
    coords = np.stack((u,v),axis=-1)
    coords = (coords+.5)*(np.array(texture.shape[1::-1])/[1122.,1402.])-.5
    coords = cv2.resize(coords.astype(np.float32),(width,height))
    cloth = cv2.remap(texture,coords,None,cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)

    # Keep the piping in front of the forehead and cast a soft shadow below it.
    edge = np.interp(np.abs(u-555.),[0,45,150,234,281,322,348],
                     [286,299,338,376,416,473,528])
    distance = v-edge
    alpha = np.clip(distance/12.,0.,1.)
    shade = alpha*(.55+.45*np.clip(distance/115.,0.,1.))
    gain = np.stack((shade,shade,shade,alpha),axis=-1)
    gain = cv2.resize(np.rint(gain*255).astype(np.uint8),(width,height))
    return cloth,gain,left,top


def _occlusion(hands,width,height,left,top,shape):
    """Keep the palm and articulated fingers in front of the mask."""
    import cv2
    mask = None
    for hand in hands:
        if len(hand)!=21:
            continue
        pts = np.array([(p.x*width-left,p.y*height-top) for p in hand],np.float32)
        if not np.isfinite(pts).all():
            continue
        length = float(np.linalg.norm(pts[0]-pts[9]))
        span = float(np.linalg.norm(pts[5]-pts[17]))
        size = min(max(length,span),.45*min(width,height))
        if size<4 or (pts.max(0)<-size*.22).any() or (pts.min(0)>np.array(shape[::-1])+size*.22).any():
            continue
        if mask is None:
            mask = np.zeros(shape,np.uint8)
        pts = np.rint(pts).astype(np.int32)
        hull = cv2.convexHull(pts[[0,1,2,5,9,13,17]])
        cv2.fillConvexPoly(mask,hull,255,cv2.LINE_AA)
        cv2.polylines(mask,[hull],True,255,max(2,round(size*.25)),cv2.LINE_AA)
        for start,weight in ((1,.23),(5,.19),(9,.19),(13,.17),(17,.15)):
            cv2.polylines(mask,[pts[start:start+4]],False,255,max(2,round(weight*size)),cv2.LINE_AA)
    return None if mask is None else cv2.GaussianBlur(mask,(5,5),1.1)


def _draw_layer(painter,layer,left,top,illumination,blocked):
    import cv2
    height,width = layer.shape[:2]
    if illumination < .99:
        cv2.multiply(layer,(illumination,illumination,illumination,1.),dst=layer)
    if blocked is not None:
        visible = 255-blocked
        cv2.multiply(layer,cv2.merge([visible]*4),dst=layer,scale=1./255.)
    image = QImage(layer.data,width,height,layer.strides[0],QImage.Format_RGBA8888_Premultiplied)
    painter.drawImage(QRect(left,top,width,height),image)


def draw_mask(painter,head,bgr,hands,illumination):
    import cv2
    h,w = bgr.shape[:2]
    pad = 17.*head.scale
    x0,y0 = head.landmarks.min(axis=0)-pad
    x1,y1 = head.landmarks.max(axis=0)+pad
    left,top = max(0,int(x0)),max(0,int(y0))
    width,height = min(w,math.ceil(x1))-left,min(h,math.ceil(y1))-top
    if min(width,height)<2:
        return
    level = min(3,max(0,int(math.log2(7.6/head.scale))))
    texture = texture_levels('mask')[level]
    coords = _mask_map(head,left,top,width,height,texture)
    if coords is None:
        return
    mask = cv2.remap(texture,coords,None,cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
    cloth,gain,x,y = _hood(head,(left,top,left+width,top+height),(h,w))
    face = np.s_[top-y:top-y+height,left-x:left-x+width]
    cv2.multiply(mask,gain[face],dst=mask,scale=1./255.)
    # Cut the opaque lining only behind the visor in the fitted mask's UV space.
    th,tw = texture.shape[:2]
    eyes = cv2.inRange(coords,(.15*tw,.37*th),(.85*tw,.49*th))
    visible = 255-cv2.max(mask[:,:,3],eyes)
    lining = cloth[face]
    cv2.multiply(lining,cv2.merge([visible]*4),dst=lining,scale=1./255.)
    cv2.add(lining,mask,dst=lining)
    blocked = _occlusion(hands,w,h,x,y,cloth.shape[:2]) if hands else None
    _draw_layer(painter,cloth,x,y,illumination,blocked)
