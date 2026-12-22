"""Multi-view Hunyuan3D-2mv inference in a separate offline CUDA environment.
Requires optional Tencent model and source checkout described in docs/本机引擎.md.
No upload and no user files written outside the workbench.
"""
from pathlib import Path
import os,sys,time,hashlib,json,argparse
R=Path(__file__).resolve().parents[1];eng=Path(os.environ.get('DESKBOT_ENGINE_ROOT',R.parent/'DeskBot-Studio'/'.engine'))
sys.path[:0]=[str(eng/'source'),str(eng/'vendor')]
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HOME=str(R/'.cache/hf'),TORCH_HOME=str(R/'.cache/torch'),TOKENIZERS_PARALLELISM='false')
if sys.platform!='win32':os.environ.setdefault('PYTORCH_CUDA_ALLOC_CONF','expandable_segments:True')
import torch
from PIL import Image
import numpy as np

class AdaptiveDecoder:
    """Query the fine lattice only near the zero set. Never quantize the step to integer."""
    @torch.no_grad()
    def __call__(self,latents,geo_decoder,bounds=1.01,num_chunks=4000,mc_level=0.,octree_resolution=320,**kwargs):
        from torch.nn.functional import interpolate,max_pool3d
        if not 128<=octree_resolution<=448 or octree_resolution%4:
            raise ValueError('分辨率必须在 128 到 448 之间且为 4 的倍数')
        size=octree_resolution//4
        device=latents.device
        prev=None
        for n in (size,size*2,size*4):
            sh=(n+1,)*3
            if prev is None:
                vol=torch.empty(sh,device=device)
                idx=torch.ones(sh,dtype=torch.bool,device=device).nonzero()
            else:
                a=(prev-mc_level)[None,None]
                high=max_pool3d(a,3,1,1)
                low=-max_pool3d(-a,3,1,1)
                border=(high>=-.18)&(low<=.18)
                uv=interpolate(border.float(),size=sh,mode='trilinear',align_corners=True)[0,0]
                idx=(uv>.01).nonzero()
                vol=interpolate(prev[None,None],size=sh,mode='trilinear',align_corners=True)[0,0]
                del uv,high,low,border
            print('grid',n,len(idx),flush=True)
            if len(idx)==0:raise RuntimeError('模型没有可提取的闭合表面')
            for xyz in idx.split(num_chunks):
                pts=(xyz.float()*(2.*bounds/n)-bounds).to(latents.dtype)
                logits=geo_decoder(queries=pts[None],latents=latents).reshape(-1)
                vol[tuple(xyz.T)]=logits.float()
            if not torch.isfinite(vol).all():raise RuntimeError('模型出现非有限数字')
            prev=vol
            del idx
        return prev[None]

class TensorReader:
    """Stream the pinned fp16 safetensors file without a private 3.8 GB Windows mapping."""
    def __init__(self,filename):
        import struct
        self.file=filename.open('rb')
        length=struct.unpack('<Q',self.file.read(8))[0]
        if length>4*1024**2:raise ValueError('模型索引超出范围')
        self.table=json.loads(self.file.read(length))
        self.table.pop('__metadata__',None)
        self.offset=length+8
        self.limit=filename.stat().st_size-self.offset
    def __enter__(self):return self
    def __exit__(self,*args):self.file.close()
    def keys(self):return self.table.keys()
    def get_tensor(self,k):
        info=self.table[k];lo,hi=info['data_offsets']
        import math
        if not (info['dtype']=='F16' and 0<=lo<=hi<=self.limit and hi-lo==2*math.prod(info['shape'])<=250000000):
            raise ValueError('无效的预训练权重 '+k)
        self.file.seek(self.offset+lo)
        return torch.from_numpy(np.fromfile(self.file,dtype='<f2',count=(hi-lo)//2).reshape(info['shape']))

def run(opt):
    from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
    t=time.monotonic()
    fn=Path(opt.input);dest=Path(opt.output)
    dest.parent.mkdir(parents=True,exist_ok=True)
    assert torch.cuda.is_available(),'本机 CUDA 不可用'
    print('GPU',torch.cuda.get_device_name(),'free',torch.cuda.mem_get_info()[0]>>20,'MiB',flush=True)
    z=np.load(fn)
    image={k:Image.fromarray(z[k]) for k in ('front','left','back','right') if k in z.files}
    assert 'front' in image and all(a.mode=='RGBA' for a in image.values())
    print('view keys',list(image),flush=True)
    chosen=R/'models'/'Hunyuan3D-2mv'/'hunyuan3d-dit-v2-mv'
    weight=chosen/'model.fp16.safetensors'
    assert weight.stat().st_size==4928151562
    with weight.open('rb') as source:assert hashlib.file_digest(source,'sha256').hexdigest()=='d36f5881bcdc56726b73e517cd444c13c60732431622da7268145355c8d38e9c'
    assert hashlib.sha256((chosen/'config.yaml').read_bytes()).hexdigest()=='315fd5bf601d1d103130b9fda202f1bd28eda495e68ed1621bc823d5519c5e5b'
    # Only safe tensors from the official release, never execute input model files.
    # One component at a time. Avoid a second 7.6 GB fp32 allocation on laptops.
    import yaml, safetensors, gc
    from accelerate import init_empty_weights
    from hy3dgen.shapegen.pipelines import instantiate_from_config as instantiate
    conf=yaml.safe_load((chosen/'config.yaml').read_text(encoding='utf8'))
    def load(key):
        torch.cuda.synchronize()
        gc.collect()
        torch.cuda.empty_cache()
        with TensorReader(weight) as reader:
            with init_empty_weights(include_buffers=False):
                module=instantiate(conf[key])
            params={k[len(key)+1:]:reader.get_tensor(k).to('cuda',dtype=torch.float16) for k in reader.keys() if k.startswith(key+'.')}
            miss,extra=module.load_state_dict(params,strict=False,assign=True)
            print(key,'missing',len(miss),miss[:2],'extra',len(extra),flush=True)
            if miss:
                if key!='vae' or any(not k.startswith(('encoder.','pre_kl.')) for k in miss):
                    raise RuntimeError('权重缺失 '+str(miss[:4]))
                module.encoder=module.pre_kl=None
            module=module.eval().to('cuda',dtype=torch.float16)
            del params
            gc.collect()
            return module
    # Release the encoder before diffusion and the DiT before the VAE.
    # The actual model, scheduler, CFG, and latent sampling stay in Tencent's implementation.
    class Unloaded:
        latent_shape=(conf['vae']['params']['num_latents'],conf['vae']['params']['embed_dim'])
        def to(self,*args,**kwargs):return self
    class StreamPipeline(Hunyuan3DDiTFlowMatchingPipeline):
        def encode_cond(self,*args,**kwargs):
            self.conditioner=load('conditioner')
            c=super().encode_cond(*args,**kwargs)
            self.conditioner=None
            self.model=load('model')
            return c
        def _export(self,*args,**kwargs):
            self.model=None
            self.vae=load('vae')
            self.vae.volume_decoder=AdaptiveDecoder()
            return super()._export(*args,**kwargs)
    pipeline=StreamPipeline(vae=Unloaded(),model=Unloaded(),conditioner=Unloaded(),image_processor=instantiate(conf['image_processor']),
        scheduler=instantiate(conf['scheduler']),device='cuda',dtype=torch.float16)
    print('ready',round(time.monotonic()-t,2),flush=True)
    torch.manual_seed(opt.seed)
    mesh=pipeline(image=image,num_inference_steps=opt.steps,octree_resolution=opt.resolution,
        num_chunks=opt.chunks,guidance_scale=opt.scale,generator=torch.Generator(device='cuda').manual_seed(opt.seed),
        enable_pbar=opt.pbar,callback_steps=8,callback=lambda step,*args:print('step',step,flush=True))[0]
    if mesh is None or len(mesh.vertices)<40:raise RuntimeError('模型为空')
    mesh.export(dest,file_type='glb')
    report=dict(model='Tencent Hunyuan3D-2mv',view_names=list(image.keys()),revision='3a761b539b29fe4ff64714813aa9560fd66f5de0',
        model_sha256='d36f5881bcdc56726b73e517cd444c13c60732431622da7268145355c8d38e9c',
        image_input=hashlib.sha256(fn.read_bytes()).hexdigest(),seed=opt.seed,steps=opt.steps,
        resolution=opt.resolution,guidance=opt.scale,local=True,
        gpu=torch.cuda.get_device_name(),peak_mib=round(torch.cuda.max_memory_allocated()/2**20),
        seconds=round(time.monotonic()-t,2),vertices=len(mesh.vertices),faces=len(mesh.faces),
        bounds=mesh.bounds.tolist(),glb_sha256=hashlib.sha256(dest.read_bytes()).hexdigest())
    print(report,flush=True)
    dest.with_suffix('.inference.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('input');parser.add_argument('output')
    parser.add_argument('--steps',type=int,default=35);parser.add_argument('--resolution',type=int,default=320)
    parser.add_argument('--scale',type=float,default=5.0);parser.add_argument('--seed',type=int,default=17)
    parser.add_argument('--chunks',type=int,default=4000);parser.add_argument('--offload',action='store_true')
    parser.add_argument('--pbar',action='store_true')
    run(parser.parse_args())

