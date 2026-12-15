"""MyPaint fineliner articulation on sampled events. No path or pose data."""
from pathlib import Path
from functools import lru_cache
import numpy as np
import pen_core as pc

@lru_cache(maxsize=3)
def preset(style):
    base=Path(__file__).resolve().parent
    if not (base/'fineliners').exists():base=base.parent/'assets'
    return (base/'fineliners'/{'even':'Technical-PN.myb','soft':'B-Elastic.myb','accent':'C-Accent.myb'}[style]).read_bytes()

def select(pg,style):
    if getattr(pg,'line_style',None)==style:return
    if not pc.load(pg.b,preset(style)):raise RuntimeError(style)
    pg.line_style=style

def weight_ends(events,level='light',balance=.5):
    """Set pressure and dwell in-place. Hold balance stable for recurring strokes."""
    if level not in ('light','strong'):raise ValueError(level)
    distance=np.r_[0,np.cumsum(np.hypot(*np.diff(events[:,:2],axis=0).T))]
    length=distance[-1]
    if length<.01:raise ValueError('Empty stroke')
    u=distance/length
    span=min(.30,.125+9/max(length,1))
    lead=np.exp(-((u-.032)/(span*(.97+.14*balance)))**2)
    tail=np.exp(-((1-u-.026)/(span*(.70+.22*balance)))**2)
    mid,start,stop=(.383,.59,.568) if level=='light' else (.30,.696,.658)
    pressure=mid+(start-mid)*lead+(stop-mid)*tail+.11*(events[:,2]-.43)
    if length<12:pressure=.65*pressure+.35*events[:,2]
    events[:,2]=pressure*np.minimum(1,np.minimum(distance,length-distance)/min(.42,length*.06))
    events[1:,5]*=.82+.48*lead[1:]+.64*tail[1:]
    return events

