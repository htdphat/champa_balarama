import numpy as np

def smooth_vertex_occlusion(colors,base,indices,steps=14):
    factors=np.clip(np.sum(colors*base,axis=1)/np.maximum(np.sum(base*base,axis=1),1e-8),.15,1.05)
    counts=np.bincount(indices,minlength=len(factors));counts=np.maximum(counts,1)
    for _ in range(steps):
        tri=factors[indices].reshape(-1,3).mean(1)
        avg=np.bincount(indices,weights=np.repeat(tri,3),minlength=len(factors))/counts
        factors=(factors*.18+avg*.82).astype('f4')
    return base*(.50+.50*factors[:,None])

if __name__=='__main__':
    import json,base64,gzip,struct
    from pathlib import Path
    root=Path('output/champa-high-detail')
    bases={
      'tower':[(.245,.255,.23),(.29,.30,.275),(.095,.105,.09)],
      'balarama':[(.36,.28,.19),(.40,.315,.22),(.11,.077,.047)],
      'shiva':[(.255,.205,.15),(.29,.235,.177),(.085,.061,.039)]}
    for key,options in bases.items():
        src=np.load(root/(key+'-mesh.npz'));arrays={k:src[k].copy() for k in src.files};c=arrays['c'];unit=c/np.maximum(np.linalg.norm(c,axis=1)[:,None],1e-9)
        opts=np.array(options,dtype='f4');optsunit=opts/np.linalg.norm(opts,axis=1)[:,None];which=np.argmax(unit@optsunit.T,axis=1);base=opts[which]
        arrays['c']=smooth_vertex_occlusion(c,base,arrays['i']);np.savez_compressed(root/(key+'-mesh.npz'),**arrays)
        path=root/(key+'.glb');raw=bytearray(path.read_bytes());jlen=struct.unpack('<I',raw[12:16])[0];doc=json.loads(raw[20:20+jlen]);offset=28+jlen+doc['bufferViews'][2]['byteOffset'];cb=arrays['c'].astype('<f4').tobytes();raw[offset:offset+len(cb)]=cb;path.write_bytes(raw)
        path=root/(key+'.js');text=path.read_text();meta=json.loads(text[len('window.registerModel('):-2]);raw=bytearray(gzip.decompress(base64.b64decode(meta['payload'])));v=meta['vertices'];raw[v*12:v*15]=np.rint(np.clip(arrays['c'],0,1)*255).astype('u1').tobytes();meta['payload']=base64.b64encode(gzip.compress(raw,compresslevel=7)).decode();path.write_text('window.registerModel('+json.dumps(meta,separators=(',',':'))+');')
        print(key,'ambient surface smoothed',flush=True)
