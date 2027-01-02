# Free clock on two arms. Nothing but fixed hooks, lips, walls, catches, rubber and friction holds it. Inputs in mm, N.
import math,numpy as np,mujoco,sys
m=math.tan(math.radians(5)); a=-56-80*m; un=a+.7; P=lambda y:un+y*m; F=lambda y:P(y)-1; lock=math.tan(math.radians(10)); nz=a+8.5
def prism(name,x0,x1,poly,kind):
    v=' '.join(f"{x/1e3:.6f} {y/1e3:.6f} {z/1e3:.6f}" for x in(x0,x1) for y,z in poly)
    return f'<mesh name="{name}" vertex="{v}"/>', f'<geom name="{name}" type="mesh" mesh="{name}" class="{kind}"/>'
def band(y0,y1,lo,hi): return [(y0,P(y0)+lo),(y1,P(y1)+lo),(y1,P(y1)+hi),(y0,P(y0)+hi)]
def foot(i,c):
    o=[]; A=lambda n,x0,x1,p:o.append(prism(f"f{i}{n}",c+x0,c+x1,p,"foot"))
    A("nose",-12,12,[(-20,P(-20)),(-14,P(-14)),(-14,nz),(-17,nz),(-20+7.5*lock,P(-20)+7.5)])
    A("bridge",-12,12,[(-14,P(-14)+3.5),(-7.9,P(-14)+3.5),(-7.9,nz),(-14,nz)])
    A("front",-12,12,[(-7.9,P(-7.9)),(16.3,P(16.3)),(16.3,nz),(-7.9,nz)])
    A("fronttop",-12,12,[(.5,nz),(16.3,nz),(16.3,-47),(4,-47)])
    A("mid",-7,7,[(16.3,P(16.3)),(45.6,P(45.6)),(45.6,-47),(16.3,-47)])
    for k,(x0,x1) in enumerate(((-12,-7),(7,12))): A(f"ledge{k}",x0,x1,band(16.3,28.5,0,4.6))
    A("rear",-12,12,[(45.6,P(45.6)),(95,P(95)),(95,-47),(45.6,-47)]); A("heelup",-12,12,[(60.5,-47),(95,-47),(95,-38),(60.5,-38)])
    A("heel",-12,12,band(95,105,0,7.5)); return o
def arm(i,c,s,catch,hg):   # s=1 right arm, its wall towards the middle
    o=[]
    def A(n,x0,x1,p):
        x0,x1=sorted((s*x0,s*x1)); o.append(prism(f"a{i}{n}",c+x0,c+x1,p,"arm"))
    A("floor",-20,13,band(10,111.3,-9,-1)); A("wall",-20,-13,[(14,P(14)-1),(60,P(60)-1),(56,-48.5),(23,-48.5),(17,P(10)+9)])
    A("lip",-13.5,-7.5,band(17,32.7,4.6+hg,10.1)); A("stop",-20,13,band(105.3,111.3,-1,12.5)); A("hook",-20,13,band(96,105.3,7.5+hg,12.5))
    if catch: A("catch",-4,20,[(-21.6,F(-20.3)),(-20.3,F(-20.3)),(-20.3+2.6*lock,P(-20.3)+2.6),(-21.6,P(-20.3)+2.6)])
    return o
def build(catches,start,mu,hg):
    G=[];B=[]
    for i,(c,s) in enumerate(((100,1),(-100,-1))): G+=arm(i,c,s,catches[i],hg); B+=foot(i,c)
    d=-start/1e3
    return f'''<mujoco><option timestep="0.00025" integrator="implicitfast" cone="elliptic" impratio="5"/>
<default><default class="foot"><geom friction="{mu}" solref="0.002 1" solimp="0.95 0.99 0.00005" contype="1" conaffinity="2"/></default>
<default class="arm"><geom friction="{mu}" solref="0.002 1" solimp="0.95 0.99 0.00005" contype="2" conaffinity="1"/></default></default>
<asset>{''.join(g[0] for g in G+B)}</asset><worldbody>{''.join(g[1] for g in G)}
<body name="clock" pos="0 {d} {d*m}"><freejoint/><inertial pos="0 0.028 0.002" mass="0.95" diaginertia="0.0095 0.0091 0.0010"/>{''.join(g[1] for g in B)}</body></worldbody></mujoco>'''
def rubber(d,E=5.,D0=3.,L=24.): return 1.25*E*D0*L*(d/D0)**1.5 if d>0 else 0.   # N, a round cord pressed flat by d mm
def run(title,f,at,dur=.3,ramp=None,T=2.5,catches=(1,1),start=0,mu=.3,sq=.3,hg=.2,mr=.7,quiet=False):
    M=mujoco.MjModel.from_xml_string(build(catches,start,mu,hg)); D=mujoco.MjData(M); b=M.body('clock').id; dt=M.opt.timestep
    n=np.array([0,-math.sin(math.radians(5)),math.cos(math.radians(5))]); J=np.zeros((3,6))
    def world(p): return D.xpos[b]+D.xmat[b].reshape(3,3)@(np.array(p)/1e3)
    def cords():
        tot=0
        for c in(100,-100):
            # front cord lies in the arm at y=14; rear cord lies in the foot at y=97
            for rear in(0,1):
                if rear: p=world([c,97,P(97)]); inside=p[1]*1e3<101
                else:
                    R=D.xmat[b].reshape(3,3); p=world([c,14-D.xpos[b][1]*1e3,P(14-D.xpos[b][1]*1e3)]); inside=True
                h=(p[2]*1e3-P(p[1]*1e3))*n[2]; d=sq-h; N=rubber(min(d,1.5))
                if rear and p[1]*1e3<92: N=0   # the heel has left its raised pad
                if N<=0: continue
                tot+=N; mujoco.mj_jac(M,D,J,None,p,b); v=J@D.qvel; N=max(0,N-30*(v@n)); vt=v-(v@n)*n; s=np.linalg.norm(vt)
                mujoco.mj_applyFT(M,D,N*n-mr*N*vt/max(s,2e-3),np.zeros(3),p,b,D.qfrc_applied)
        return tot
    def step(fv=None):
        D.qfrc_applied[:]=0; mujoco.mj_kinematics(M,D); mujoco.mj_comPos(M,D); tot=cords()
        if fv is not None: mujoco.mj_applyFT(M,D,fv,np.zeros(3),world(at),b,D.qfrc_applied)
        mujoco.mj_step(M,D); return tot
    for _ in range(int(.4/dt)): r0=step()
    q0=D.qpos.copy(); f=np.array(f,float); tl=my=0; gone=slip=None
    for k in range(int(T/dt)):
        t=k*dt; s=(1 if t<dur else 0) if ramp is None else min(t/ramp,1)
        step(f*s); R=D.xmat[b].reshape(3,3); tilt=math.degrees(math.acos(min(1,R[2,2]))); tl=max(tl,tilt); dy=(D.qpos[1]-q0[1])*1e3; my=min(my,dy)
        if slip is None and abs(dy)>1.5: slip=s*np.linalg.norm(f)
        if gone is None and (tilt>20 or np.linalg.norm(D.qpos[:3]-q0[:3])*1e3>40): gone=s*np.linalg.norm(f); break
    R=D.xmat[b].reshape(3,3); yaw=math.degrees(math.atan2(R[1,0],R[0,0]))
    if not quiet: print(f"{title:46s} {'OFF at %.1f N'%gone if gone else 'stays'}; slides from {'%.1f N'%slip if slip else '-'}; tilt up to {tl:.2f} deg, forward {-my:.1f} mm, end {dy:.1f} mm, yaw {yaw:.2f}; rubber {r0:.0f} N",flush=True)
    return gone,slip
def suite(names=None,**kw):
    top=47
    for nm,k in (("BOTH CATCHES",{}),("RIGHT CATCH MISSING",dict(catches=(0,1))),("NO CATCH, pushed back",dict(catches=(0,0))),("ONLY SET DOWN, not pushed back",dict(start=12))):
        if names and nm[:4] not in names: continue
        k={**k,**kw}; print("==",nm,kw)
        run("rest 2.5 s",[0,0,0],[0,0,0],**k)
        run("bump forward 30 N at top, 0.3 s",[0,-30,0],[0,28,top],**k)
        run("bump back 30 N at top, 0.3 s",[0,30,0],[0,28,top],**k)
        run("pull forward at top, rising to 60 N over 2 s",[0,-60,0],[0,28,top],ramp=2,**k)
        run("pull forward at right end, rising to 60 N",[0,-60,0],[165,28,0],ramp=2,**k)
        run("lift at the front, rising to 60 N",[0,0,60],[0,0,0],ramp=2,**k)
        run("press knob 30 N",[0,0,-30],[108,28,top],dur=1,**k)
if __name__=="__main__":
    suite(); print("LOOSE PRINT, SLIPPERY PLASTIC"); suite(hg=.4,mu=.2)
