"""Register the supplied oblique photographs against the frontal carved surface."""
from pathlib import Path
import numpy as np
from PIL import Image
import cv2
from scipy.spatial import cKDTree
from scipy.interpolate import RBFInterpolator
from scipy.ndimage import map_coordinates,maximum_filter

def registered_colors(root,stamp,verts,normals,front_image,front_mask,front_depth,xs,ys,scale):
    image=np.asarray(Image.open(next((root/'reference').glob('*'+stamp+'.png'))).convert('RGB'),dtype='f4')/255
    gray1=cv2.cvtColor(np.rint(front_image*255).astype('u1'),cv2.COLOR_RGB2GRAY)
    gray2=cv2.cvtColor(np.rint(image*255).astype('u1'),cv2.COLOR_RGB2GRAY)
    detector=cv2.SIFT_create(nfeatures=8000,contrastThreshold=.025)
    kp1,desc1=detector.detectAndCompute(gray1,front_mask.astype('u1')*255)
    mask=np.zeros(gray2.shape,'u1');mask[230:900,440:940]=255
    kp2,desc2=detector.detectAndCompute(gray2,mask)
    pairs=cv2.BFMatcher().knnMatch(desc1,desc2,k=2)
    pairs=[a for a,b in pairs if a.distance<.74*b.distance]
    uv1=np.array([kp1[m.queryIdx].pt for m in pairs],dtype='f4');uv2=np.array([kp2[m.trainIdx].pt for m in pairs],dtype='f4')
    xx=(uv1[:,0]-197)*scale;yy=(568-uv1[:,1])*scale
    zz=map_coordinates(front_depth,[(xx-xs[0])/(xs[1]-xs[0]),(yy-ys[0])/(ys[1]-ys[0])],order=1,mode='nearest')
    world=np.c_[xx,yy,zz].astype('f4');design=np.c_[world,np.ones(len(world))]
    random=np.random.default_rng(27);best=np.zeros(len(world),bool);best_error=np.inf
    for _ in range(3000):
        selected=random.choice(len(world),5,replace=False)
        if np.linalg.matrix_rank(design[selected])<4:continue
        matrix=np.linalg.lstsq(design[selected],uv2[selected],rcond=None)[0]
        err=np.linalg.norm(design@matrix-uv2,axis=1);inliers=err<8.0
        if inliers.sum()>best.sum() or (inliers.sum()==best.sum() and np.median(err[inliers])<best_error):
            best=inliers;best_error=float(np.median(err[inliers]))
    if best.sum()<9:raise ValueError('Not enough reliable feature matches')
    matrix=np.linalg.lstsq(design[best],uv2[best],rcond=None)[0]
    projected=np.c_[verts,np.ones(len(verts))]@matrix
    # Correct the remaining small registration errors with a smooth local warp.
    residual=uv2[best]-design[best]@matrix
    source_xy=uv1[best].astype('f8');xy=np.c_[197+verts[:,0]/scale,568-verts[:,1]/scale]
    correction=RBFInterpolator(source_xy,residual,smoothing=25,kernel='thin_plate_spline',neighbors=min(16,len(source_xy)))
    projected+=np.clip(correction(xy),-16,16)
    distance=cKDTree(source_xy).query(xy)[0];confidence=np.clip((110-distance)/90,0,1)
    colors=np.stack([map_coordinates(image[:,:,j],[projected[:,1],projected[:,0]],order=1,mode='nearest') for j in range(3)],axis=1)
    direction=np.cross(matrix[:3,0],-matrix[:3,1]);direction=direction/np.linalg.norm(direction)
    if direction[2]<0:direction=-direction
    depth=verts@direction;h,w=image.shape[:2];ui=np.clip(np.rint(projected[:,0]).astype(int),0,w-1);vi=np.clip(np.rint(projected[:,1]).astype(int),0,h-1)
    zbuf=np.full((h,w),-1e6,dtype='f4');np.maximum.at(zbuf,(vi,ui),depth);zbuf=maximum_filter(zbuf,3)
    visibility=np.exp(-np.maximum(zbuf[vi,ui]-depth-.035,0)/.075)
    confidence*=visibility
    print('Registered',stamp,'matches',len(pairs),'inliers',int(best.sum()),'median pixel error',round(best_error,2),flush=True)
    return colors,confidence,direction
