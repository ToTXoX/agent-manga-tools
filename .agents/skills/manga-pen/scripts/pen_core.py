"""MyPaint native brush bridge and sampled pen motion. All coordinates in page units."""
import os, math, random, re, ctypes as c
from pathlib import Path
from dataclasses import dataclass
import numpy as np
from PIL import Image

BRUSHES = Path(__file__).resolve().parent.parent/'assets'/'brushes'
PENS = dict(P='MP_deevad_2B_pencil',G='01_G-pen',M='02_Maru',S='03_Saji',H='04_Hatching',B='05_Ink')
def locate():
 if os.environ.get('MANGA_PEN_DLL'):
  return Path(os.environ['MANGA_PEN_DLL']).resolve(strict=True)
 for root in (Path(os.environ['LOCALAPPDATA'])/'Programs',Path(os.environ['ProgramFiles'])):
  for p in sorted(root.glob('krita*/bin/libmypaint.dll'),reverse=True):
   return p
 raise FileNotFoundError('Set MANGA_PEN_DLL to the full path of Krita libmypaint.dll')
lib=locate()
with os.add_dll_directory(str(lib.parent)): dll=c.CDLL(str(lib))

def bind(name,ret,*args):
 f=getattr(dll,'mypaint_'+name);f.argtypes=args;f.restype=ret;return f
ptr,F,I,S=c.c_void_p,c.c_float,c.c_int,c.c_char_p
load=bind('brush_from_string',I,ptr,S)
setting=bind('brush_setting_from_cname',I,S)
put=bind('brush_set_base_value',None,ptr,I,F)
reset=bind('brush_reset',None,ptr)
stroke=bind('brush_stroke_to',I,ptr,ptr,F,F,F,F,F,c.c_double)
radius=setting(b'radius_logarithmic')
# Native linear, premultiplied 16-bit MyPaint tile store.
class Request(c.Structure):
 _fields_=[('tx',I),('ty',I),('readonly',I),('buffer',c.POINTER(c.c_uint16)),('context',ptr),('thread_id',I),('mipmap_level',I)]
new_surface=bind('fixed_tiled_surface_new',ptr,I,I)
interface=bind('fixed_tiled_surface_interface',ptr,ptr)
begin=bind('surface_begin_atomic',None,ptr)
end=bind('surface_end_atomic',None,ptr,ptr)
release=bind('surface_unref',None,ptr)
init_req=bind('tile_request_init',None,ptr,I,I,I,I)
request_tile=bind('tiled_surface_tile_request_start',None,ptr,ptr)
return_tile=bind('tiled_surface_tile_request_end',None,ptr,ptr)
new_brush=bind('brush_new',ptr)
free_brush=bind('brush_unref',None,ptr)
new_stroke=bind('brush_new_stroke',None,ptr)
class Page:
 def __init__(self,w,h,z,pen):
  self.z=z
  self.w=w*z;self.h=h*z
  self.s=new_surface(self.w,self.h);self.face=interface(self.s)
  self.b=new_brush()
  # The stock fixed test surface starts at 0xffff. Explicit opaque white.
  for _,_,ar in self.tiles(): ar[:]=32768
  self.pen=pen
  self.setup()

 def setup(self):
  if not load(self.b,(BRUSHES/(PENS[self.pen]+'.myb')).read_bytes()):
   self.close()
   raise RuntimeError('Brush load failed: '+self.pen)
  put(self.b,setting(b'color_v'),0)
  if self.pen=='P':
   put(self.b,setting(b'anti_aliasing'),.65)
   put(self.b,setting(b'slow_tracking_per_dab'),.18)
 def tiles(self):
  for y in range(0,self.h,64):
   for x in range(0,self.w,64):
    req=Request();init_req(c.byref(req),0,x//64,y//64,0)
    request_tile(self.s,c.byref(req))
    assert req.buffer
    try:yield x,y,np.ctypeslib.as_array(req.buffer,shape=(64,64,4))
    finally:return_tile(self.s,c.byref(req))

 def segment(self,events,width,first):
  if first:
   put(self.b,radius,math.log(width*self.z*.5))
   reset(self.b)
   new_stroke(self.b)
  begin(self.face)
  for x,y,pressure,tx,ty,dt in events:
   stroke(self.b,self.face,x*self.z,y*self.z,pressure,tx,ty,dt)
  end(self.face,(I*4)())
 def image(self):
  a=np.full((self.h,self.w),32768,np.uint16)
  for x,y,arr in self.tiles():
   aa=a[y:y+64,x:x+64]
   aa[:]=arr[:aa.shape[0],:aa.shape[1],0]
  return np.rint(a*(255/32768)).clip(0,255).astype('uint8')
 def close(self):
  release(self.face);free_brush(self.b)
def points(d):
 if not isinstance(d,str): return np.array(d,dtype=float)
 data=iter(re.findall(r'[A-Z]|-?[.\d]+',d))
 def point(x=None):return np.array([float(next(data) if x is None else x),float(next(data))])
 a=point(next(data)); out=[a]
 for c in data:
  if c=='Z':out.append(out[0]);break
  if c in ('C','Q'):
   b=point(); e=point(); f=point() if c=='C' else e
   n=max(6,int((math.dist(a,b)+math.dist(b,e)+math.dist(e,f))/3))
   t=np.linspace(0,1,n+1)[1:,None];u=1-t
   out.extend(u**3*a+3*u*u*t*b+3*u*t*t*e+t**3*f if c=='C' else u*u*a+2*u*t*b+t*t*e)
   a=f
  else:
   a=point() if c=='L' else point(c);out.append(a)
 return np.array(out)
@dataclass
class Line:
 d: object
 w: float
 p: list
 kind: str
 rough: float
def ease(y,u):
 # cubic interpolation with flat tangents at pressure peaks
 y=np.array(y);x=np.linspace(0,1,len(y))
 delta=np.diff(y)
 m=np.r_[delta[0],np.zeros(len(y)-2),delta[-1]]
 for i in range(1,len(y)-1):
  a,b=delta[i-1:i+1]
  if a*b>0:m[i]=2*a*b/(a+b)
 k=np.minimum(np.floor(u*(len(y)-1)).astype(int),len(y)-2)
 r=u*(len(y)-1)-k
 return (1-r)**2*((1+2*r)*y[k]+r*m[k])+r*r*((3-2*r)*y[k+1]+(r-1)*m[k+1])
def motion(q,seed):
 rng=random.Random(seed)
 a=points(q.d)
 dist=np.r_[0,np.cumsum(np.linalg.norm(np.diff(a,axis=0),axis=1))]
 L=dist[-1]
 count=max(12,int(L/.62)+1)
 T=np.linspace(0,1,count)
 # Accelerate through flicks, settle in a held turn.
 v={'flick':1.62,'shade':1.24,'load':1,'slow':1.07,'arc':1.15}[q.kind]
 u=T**v if q.kind in ('flick','shade') else T-np.sin(2*np.pi*T)*.095
 xy=np.column_stack([np.interp(u*L,dist,col) for col in a.T])
 tang=np.gradient(xy,axis=0)
 norm=np.column_stack((-tang[:,1],tang[:,0]))/np.maximum(.00001,np.linalg.norm(tang,axis=1))[:,None]
 # Low frequency wrist motion only, not frame-wise noise.
 knots=[0]+[rng.uniform(-1,1) for i in range(1+int(L/54))]+[0]
 deviation=ease(knots,u)*min(1,L/50)*.52*q.rough
 xy+=norm*deviation[:,None]
 pressure=ease(q.p,u)
 if q.kind=='flick':pressure*=1-.57*u**4
 pressure*=np.clip(np.minimum(u/.036,(1-u)/.055),0,1)**.57
 pressure*=1+.023*np.sin(10*u+rng.random()*6)
 angle=rng.uniform(.18,.34)
 duration=(.043+(L/780)**.86)*{'flick':.66,'shade':.65,'load':.94,'slow':1.2,'arc':1}[q.kind]
 times=duration/(count-1)
 out=[(*xy[0],0,0,0,.7)]
 out+=list(zip(xy[:,0],xy[:,1],np.clip(pressure,0,1),angle+.09*np.sin(u*2),.38-.12*u,np.full(count,times)))
 return out
profiles={'arc':[.16,.43,.59,.63,.56,.43,.14],'slow':[.11,.44,.53,.51,.41,.18],'flick':[.31,.64,.64,.55,.39,.26,.14,.045],'shade':[.23,.47,.6,.5,.3,.09],'load':[.14,.47,.74,.84,.75,.46,.12]}

def make_events(path,width,kind,press,rough,tempo,seed):
 if isinstance(path,str):
  if re.sub(r'[LQCZ]|-?(?:[0-9]+(?:[.][0-9]*)?|[.][0-9]+)|[ ,]+','',path):
   raise ValueError('Use absolute coordinates and L, Q, C, Z only: '+path)
  if 'Z' in path[:-1]:raise ValueError('A closed path must end with Z')
 try: a=points(path)
 except (IndexError,StopIteration,ValueError) as e: raise ValueError('Bad path: '+str(path)) from e
 if a.ndim!=2 or a.shape[1]!=2 or len(a)<2 or not np.isfinite(a).all():
  raise ValueError('Need at least two finite 2D points')
 if np.linalg.norm(np.diff(a,axis=0),axis=1).sum()<.01:
  raise ValueError('Use a short nonzero stroke for a dot')
 if kind not in profiles:raise ValueError('Invalid rhythm '+kind)
 p=profiles[kind] if press is None else press
 if len(p)<2 or not all(0<=v<=1 for v in p): raise ValueError('Invalid pressure curve')
 if not (0<width<=500 and 0<tempo<=20 and 0<=rough<=8):raise ValueError('Check width, tempo and rough')
 ev=np.asarray(motion(Line(a,width,p,kind,rough),seed))
 ev[1:,5]/=tempo
 return ev
