"""Render a pen score. PNG, ORA, optional chaptered-by-layer visual replay."""
import argparse,io,json,shutil,textwrap,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
from PIL import Image,ImageDraw,ImageChops
from pen_core import Page,make_events,PENS
from pen_runtime import replay_font as font
LABELS=dict(P='2B 铅笔',G='G 笔',M='丸笔',S='镝笔',H='排线笔',B='铺墨笔')
PENCIL='#666666'
def compile_stroke(scene,j,L,index,row):
    width=row.get('w',L.get('w',2.5))
    rough=row.get('rough',L.get('rough',1.7 if L['pen']=='P' else .74))
    seed=scene.get('seed',73)+j*100003+index
    ev=make_events(row['d'],width,row.get('kind',L.get('kind','arc')),row.get('p'),rough,row.get('tempo',1),seed)
    return ev,width

def layer_streams(scene,j,L):
    streams=[]
    index=0
    for row in L['strokes']:
        # Keep the removed stroke's seed slot so later lines don't move.
        if row.get('erased'):
            index+=1
            continue
        path=row['d']
        for d in path.split('|') if isinstance(path,str) else [path]:
            streams.append(compile_stroke(scene,j,L,index,dict(row,d=d)))
            index+=1
    return streams

def compile_score(scene):
    w,h=scene['size']
    z=scene.get('scale',3)
    if not all(type(v)==int and v>0 for v in (w,h,z)):raise ValueError('Bad size or scale')
    layers=[]
    for j,L in enumerate(scene['layers']):
        pen=L['pen']
        if pen not in PENS:raise ValueError('Unknown pen '+pen)
        streams=layer_streams(scene,j,L)
        if not streams:raise ValueError('Empty layer')
        layer=dict(L,pen=pen,name=L['name'],visible=L.get('visible',pen!='P'),
                   color=L.get('color',PENCIL if pen=='P' else 'black'))
        layers.append((layer,streams))
    if not any(L['visible'] for L,_ in layers):raise ValueError('Mark at least one layer visible, including for a pencil-only study')
    return (w,h,z),layers

def mask(pg,L):
    a=Image.fromarray(pg.image())
    if L['pen']=='P':return a.point(lambda v:round(255*(1-(v/255)**L.get('gain',3))))
    return a.point(lambda v:255 if v<L.get('threshold',154) else 0)

def run_layer(dims,L,streams,ticks=0,emit=None):
    pg=Page(*dims,L['pen'])
    try:
        if not ticks:
            for ev,w in streams:pg.segment(ev,w,True)
        else:
            schedule=[]
            t=0
            for ev,w in streams:
                ts=ev[:,5].copy()
                ts[0]=0
                ts=ts.cumsum()+t
                schedule.append(ts)
                t=ts[-1]+.055
            j=k=0
            for f in range(ticks):
                now=schedule[-1][-1]*(f+1)/ticks+1e-7
                head=None
                while j<len(streams):
                    ev,w=streams[j]
                    n=schedule[j].searchsorted(now,side='right')
                    if n<=k:break
                    pg.segment(ev[k:n],w,k==0)
                    head=ev[n-1,:3]
                    if n<len(ev):
                        k=n
                        break
                    j+=1
                    k=0
                emit(mask(pg,L),head,(f+1)/ticks)
            if j!=len(streams):raise RuntimeError('Truncated stroke stream')
        return mask(pg,L)
    finally:pg.close()

def composite(layers,masks,size,ghost=False):
    page=Image.new('RGB',size,'white')
    for (layer,_),a in zip(layers,masks):
        if not layer['visible']:
            if not ghost:continue
            a=a.point(lambda x:round(.21*x))
        page.paste(layer['color'],(0,0,*size),a)
    return page

def ora(path,layers,masks,final):
    root=ET.Element('image',w=str(final.width),h=str(final.height),version='0.0.3',xres='300',yres='300')
    stack=ET.SubElement(root,'stack')
    with zipfile.ZipFile(path,'w') as z:
        z.writestr('mimetype','image/openraster')
        def add(file,im):
            buf=io.BytesIO()
            im.save(buf,'PNG')
            z.writestr(file,buf.getvalue())
        add('mergedimage.png',final)
        thumb=final.copy()
        thumb.thumbnail((256,256))
        add('Thumbnails/thumbnail.png',thumb)
        for i in range(len(layers)-1,-2,-1):
            L=layers[i][0] if i>=0 else dict(name='白纸',visible=True,color='white')
            a=Image.new('RGBA',final.size,L['color'])
            if i>=0:a.putalpha(masks[i])
            name=f'data/{i+1}.png'
            add(name,a)
            ET.SubElement(stack,'layer',name=L['name'],src=name,x='0',y='0',opacity='1',
                          visibility='visible' if L['visible'] else 'hidden',**{'composite-op':'svg:src-over'})
        z.writestr('stack.xml',ET.tostring(root,encoding='UTF-8',xml_declaration=True))
    with zipfile.ZipFile(path) as z:
        flat=Image.new('RGBA',final.size)
        for l in reversed(ET.fromstring(z.read('stack.xml')).findall('stack/layer')):
            if l.get('visibility')=='visible':flat.alpha_composite(Image.open(io.BytesIO(z.read(l.get('src')))))
        if ImageChops.difference(flat.convert('RGB'),final).getbbox():raise RuntimeError('ORA mismatch')

def movie(path,dims,layers,masks,final):
    import imageio_ffmpeg as ff
    # Resolve both weights before opening the encoder.
    font(32)
    font(34,True)
    writer=ff.write_frames(str(path),(1920,1080),fps=30,codec='libx264',pix_fmt_in='rgb24',pix_fmt_out='yuv420p',
       quality=None,macro_block_size=1,output_params=['-crf','16','-preset','veryfast','-movflags','+faststart'])
    writer.send(None)
    z=dims[2]
    factor=min(1060/final.width,978/final.height)
    sz=tuple(max(1,round(v*factor)) for v in final.size)
    x,y=(1150-sz[0])//2,(1080-sz[1])//2
    def panel(i,L,done=False):
        a=Image.new('RGB',(1920,1080),'white')
        p=ImageDraw.Draw(a)
        p.line((1150,74,1150,1006),'#ccd8dd',2)
        def label(pos,s,n,c='#182831',b=False):
            p.text(pos,s,font=font(n,b),fill=c,spacing=16)
        label((1210,126),'漫画绘制   /   逐笔回放',32,'#4c6977')
        label((1210,253),'完成' if done else f'{i+1:02}    /    {len(layers):02}',34,'#ac452b',True)
        label((1210,337),'定稿' if done else textwrap.fill(L['name'],11),52,b=True)
        if not done:
            label((1210,487),LABELS[L['pen']],35,'#ac452b',True)
            label((1210,560),textwrap.fill(L.get('note',''),18),32)
            if L.get('focus'):
                p.rectangle((1209,674,1810,855),outline='#d9e0e2',width=1)
        else:label((1210,542),f'{sum(len(s) for _,s in layers)} 笔',35,'#ac452b',True)
        label((1210,948),'MyPaint    /    模拟压感',25,'#4c6977')
        return a
    frames=0
    def send(frame,n=1):
        nonlocal frames
        data=frame.tobytes()
        for _ in range(n):writer.send(data)
        frames+=n
    replays=[]
    try:
        for i,(L,streams) in enumerate(layers):
            background=panel(i,L)
            under=composite(layers,masks[:i],final.size,True)
            base=under.resize(sz,Image.Resampling.BILINEAR)
            box=None
            if L.get('focus'):
                cx,cy,w=L['focus']
                if not (0<w<=dims[0] and .3*w<=dims[1]):raise ValueError('Invalid focus width')
                w=round(w*z)
                h=round(w*.3)
                l=max(0,min(final.width-w,round(cx*z-w/2)))
                top=max(0,min(final.height-h,round(cy*z-h/2)))
                box=(l,top,l+w,top+h)
            def inset(im,a,head):
                if not box:return
                region=under.crop(box)
                region.paste(L['color'],(0,0,w,h),a.crop(box))
                im.paste(region.resize((600,180),Image.Resampling.LANCZOS),(1210,675))
                if head is not None:
                    x0=1210+(head[0]*z-l)*600/w
                    y0=675+(head[1]*z-top)*180/h
                    if 1220<x0<1800 and 685<y0<845:
                        ImageDraw.Draw(im).ellipse((x0-7,y0-7,x0+7,y0+7),outline='#bf4526',width=2)
            def emit(a,head,u):
                tile=base.copy()
                tile.paste(L['color'],(0,0,*sz),a.resize(sz,Image.Resampling.BILINEAR))
                im=background.copy()
                im.paste(tile,(x,y))
                inset(im,a,head)
                d=ImageDraw.Draw(im)
                if head is not None:
                    px,py=x+head[0]*z*factor,y+head[1]*z*factor
                    if x<=px<x+sz[0] and y<=py<y+sz[1]:
                        d.ellipse((px-6,py-6,px+6,py+6),outline='#bf4526',width=2)
                    d.line((1500,967,1500+head[2]*308,967),'#bf4526',6)
                d.line((1210,889,1810,889),'#d9e0e2',5)
                d.line((1210,889,1210+600*(i+u)/len(layers),889),'#bf4526',5)
                send(im)
            ticks=max(1,round(30*L.get('seconds',max(3,len(streams)*.25))))
            m=run_layer(dims,L,streams,ticks,emit)
            if L['visible'] and ImageChops.difference(masks[i],m).getbbox():
                raise RuntimeError('Replay mismatch: '+L['name'])
            replays.append(m)
            still=background.copy()
            settled=under.copy()
            settled.paste(L['color'],(0,0,*final.size),m)
            still.paste(settled.resize(sz,Image.Resampling.BILINEAR),(x,y))
            inset(still,m,None)
            d=ImageDraw.Draw(still)
            d.line((1210,889,1810,889),'#d9e0e2',5)
            d.line((1210,889,1210+600*(i+1)/len(layers),889),'#bf4526',5)
            send(still,17)
        result=composite(layers,replays,final.size)
        if ImageChops.difference(result,final).getbbox():raise RuntimeError('Replay final mismatch')
        last=panel(0,{},True)
        last.paste(result.resize(sz,Image.Resampling.LANCZOS),(x,y))
        send(last,75)
    finally:writer.close()
    print('Replay matched before encoding.',frames,'frames at 30 fps')

def main():
    p=argparse.ArgumentParser()
    p.add_argument('score',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--video',action='store_true')
    p.add_argument('--events',action='store_true')
    p.add_argument('--history',type=Path,help='Shared checkpoint directory for one drawing')
    p.add_argument('--note',default='',help='Short description of this revision')
    p.add_argument('--focus',nargs=4,type=int,metavar=('LEFT','TOP','RIGHT','BOTTOM'),
                   help='Compare this box in logical score coordinates')
    args=p.parse_args()
    if not args.history and (args.note or args.focus):p.error('--note and --focus require --history')
    scene=json.loads(args.score.read_text(encoding='utf-8-sig'))
    dims,layers=compile_score(scene)
    if args.history:
        from pen_history import check_revision, record
        check_revision(args.history,scene,args.focus)
    directory=args.output
    if directory.exists() and any(directory.iterdir()):p.error('Use a new or empty output directory')
    directory.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(args.score,directory/'score.json')
    masks=[run_layer(dims,L,s) for L,s in layers]
    if any(not m.getbbox() for m in masks):raise ValueError('Empty layer, check position, pen and pressure')
    final=composite(layers,masks,masks[0].size)
    if not ImageChops.invert(final).getbbox():raise ValueError('Blank final')
    final.save(directory/'drawing.png',dpi=(300,300))
    ora(directory/'drawing.ora',layers,masks,final)
    preview=final.copy()
    preview.thumbnail((1000,1100),Image.Resampling.LANCZOS)
    preview.save(directory/'preview.png')
    print('ORA matched.',final.size,sum(len(s) for L,s in layers),'strokes')
    if args.events:
        data=[dict(layer=L['name'],brush=PENS[L['pen']],strokes=[dict(width=w,events=a.tolist()) for a,w in s]) for L,s in layers]
        (directory/'events.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf8')
    if args.video:movie(directory/'replay.mp4',dims,layers,masks,final)
    if args.history:
        print('Checkpoint:',record(args.history,scene,args.note,args.focus))
if __name__=='__main__':main()
