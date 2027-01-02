"""The thumbnail of the trailer: the ball and the player in the middle, the player's face and Father's fading in from the sides.
FFMPEG=path python film/thumb.py folder    writes thumb.png and thumb.jpg there, from the takes of `film/shoot.py run thumb`"""
import os,sys; FF=os.environ['FFMPEG']; sys.path.insert(0,'film')
import subprocess, numpy as np, cv2, edit; from PIL import Image, ImageFilter, ImageEnhance
S=sys.argv[1].rstrip('/')+'/'; W,H=1920,1080
def g(n,t): subprocess.run([FF,'-v','error','-y','-ss',str(t),'-i',f'build/film/takes/{n}.mkv','-frames:v','1',S+'x.png']); return Image.open(S+'x.png').convert('RGB')
def cut(im,rect,sure):
    a=np.asarray(im)[:,:,::-1].copy(); sm=cv2.resize(a,None,fx=.5,fy=.5); m=np.full(sm.shape[:2],cv2.GC_BGD,np.uint8); x0,y0,x1,y1=[int(v) for v in (rect[0]*sm.shape[1],rect[1]*sm.shape[0],rect[2]*sm.shape[1],rect[3]*sm.shape[0])]; m[y0:y1,x0:x1]=cv2.GC_PR_FGD
    for r in sure: m[int(r[1]*sm.shape[0]):int(r[3]*sm.shape[0]),int(r[0]*sm.shape[1]):int(r[2]*sm.shape[1])]=cv2.GC_FGD
    cv2.grabCut(sm,m,None,np.zeros((1,65)),np.zeros((1,65)),7,cv2.GC_INIT_WITH_MASK); k=((m==1)|(m==3)).astype(np.uint8)
    n,lab,st,_=cv2.connectedComponentsWithStats(k); k=(lab==1+np.argmax(st[1:,4])).astype(np.uint8); k=cv2.morphologyEx(k,cv2.MORPH_CLOSE,np.ones((15,15))); k=cv2.erode(k,np.ones((3,3)))
    k=cv2.GaussianBlur(cv2.resize(k*255,(im.width,im.height),interpolation=cv2.INTER_CUBIC),(0,0),2); return Image.fromarray(np.dstack([np.asarray(im),k]))
face=cut(g('thumb-face',5.1),(.05,0,.9,1),[(.2,.12,.75,.6),(.33,.75,.6,1)]).transpose(Image.FLIP_LEFT_RIGHT)
dad=cut(g('thumb-father',8.45),(.12,0,.85,1),[(.22,.15,.74,.6),(.37,.72,.6,1),(.31,.55,.35,.68)])
t=3.55; base=ImageEnhance.Color(g('thumb-roll',t)).enhance(1.15); k=.9; cx=.48           # cx: middle of the ball and the player in the frame
b=base.resize((round(1920*k),round(1060*k)),Image.LANCZOS); bg=base.resize((W*1,1060)).crop((0,0,1920,1060)).resize((W,H)).filter(ImageFilter.GaussianBlur(26)); out=ImageEnhance.Brightness(bg).enhance(.92)
x=round(W/2-cx*b.width); y=H-b.height+6; w,h=b.size; X=np.linspace(0,1,w)[None]; Y=np.linspace(0,1,h)[:,None]; m=np.clip(np.minimum(X,1-X)/.13,0,1)*np.clip(Y/.16,0,1); m=m*m*(3-2*m); out.paste(b,(x,y),Image.fromarray((m*255).astype(np.uint8)))
def head(im,scale,fx,at,left):
    q=im.resize((round(im.width*scale),round(im.height*scale)),Image.LANCZOS); px,py=round(at[0]-fx[0]*q.width),round(at[1]-fx[1]*q.height); lay=Image.new('RGBA',(W,H)); lay.paste(q,(px,py)); a=np.asarray(lay).copy(); xx=np.arange(W)[None]/W; d=xx if left else 1-xx
    f=np.clip((.335-d)/.13,0,1); f=f*f*(3-2*f)*.86; a[...,3]=(a[...,3]*f).astype(np.uint8); return Image.fromarray(a)
out=out.convert('RGBA'); out.alpha_composite(head(face,1.06,(.535,.43),(258,481),True)); out.alpha_composite(head(dad,1.03,(.49,.33),(W-262,359),False))
l=edit.letters('SCRAP ROLL',edit.YELLOW,1.45); out.alpha_composite(l,((W-l.width)//2,-8)); out=out.convert('RGB'); out.save(S+'thumb.png')
out.resize((1280,720),Image.LANCZOS).save(S+'thumb.jpg',quality=92)
