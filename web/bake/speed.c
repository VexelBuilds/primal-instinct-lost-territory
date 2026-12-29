/* Freestanding numerical kernels for the browser. No libc, mutable globals,
   host calls or stack objects. The host provides each array and its length. */
#define EXPORT(name) __attribute__((export_name(name)))
#define INLINE static inline __attribute__((always_inline))
typedef unsigned int U32;
typedef struct {float x,y,z,r,near,far;} Sphere;
typedef struct {float x,y,z,r; U32 start,count;} Page;
typedef struct {float distance; int id;} Hit;

INLINE float distance2(float x,float y,float z,const float *eye) {
    x-=eye[0]; y-=eye[1]; z-=eye[2];
    return (x*x+y*y)+z*z;
}
INLINE int outside(float x,float y,float z,float r,const float *vp) {
    for(int j=0;j<4;j++,vp+=4)
        if (((x*vp[0]+y*vp[1])+z*vp[2])+vp[3]<-r) return 1;
    return 0;
}
/* The near/far tests are intentionally different for the two plant datasets.
   The outer groves use squared distance and whole-cell rejection. */
EXPORT("visible") U32 visible(const Sphere *points, U32 total, const Page *pages,
  U32 blocks, const float *eye, const float *planes, float reach, float far,
  float near, Hit *out) {
    U32 written=0;
    for(U32 i=0;i<(blocks?blocks:1);i++){
        U32 first=0,last=total;
        if(blocks){
            const Page *p=pages+i;
            float range=p->r+reach;
            if(distance2(p->x,p->y,p->z,eye)>=range*range ||
               outside(p->x,p->y,p->z,p->r,planes))continue;
            first=p->start; last=first+p->count;
            if(last>total)continue;
        }
        for(U32 k=first;k<last;k++){
            const Sphere *p=points+k;
            float dd=distance2(p->x,p->y,p->z,eye);
            if(blocks && dd>=p->far*far*far)continue;
            if(outside(p->x,p->y,p->z,p->r,planes))continue;
            float d=blocks?dd:__builtin_sqrtf(dd);
            int close=d<p->near*near;
            if(!blocks && !close && d>=p->far*far)continue;
            out[written].distance=d;
            out[written++].id=close?(int)k:~(int)k;
        }
    }
    return written;
}

/* Local rotations about bind-pose pivots. Use double throughout so the
   shader receives the same float32 palette after interpolation. */
INLINE void pivot(double *out,const double *parent,const float *p,
   double xx,double xy,double xz,double yx,double yy,double yz,double zx,double zy,double zz){
    double dx = ((-xx*p[0]-xy*p[1])-xz*p[2])+p[0];
    double dy = ((-yx*p[0]-yy*p[1])-yz*p[2])+p[1];
    double dz = ((-zx*p[0]-zy*p[1])-zz*p[2])+p[2];
    for(int j=0;j<16;j+=4){
        double x=parent[j],y=parent[j+1],z=parent[j+2],t=parent[j+3];
        out[j]=x*xx+y*yx+z*zx;
        out[j+1]=x*xy+y*yy+z*zy;
        out[j+2]=x*xz+y*yz+z*zz;
        out[j+3]=x*dx+y*dy+z*dz+t;
    }
}
EXPORT("chains") void chains(double *bones, const float *joints, const double *ops, U32 count){
    for(U32 n=0; n<count; n++,ops+=7){
        int i=(int)ops[0],parent=(int)ops[1],kind=(int)ops[2];
        if((U32)i>=32 || (U32)parent>=32)continue;
        double *out=bones+16*i;
        const double *src=bones+16*parent;
        const float *p=joints+i*3;
        double a=ops[3],b=ops[4],c=ops[5],d=ops[6];
        if(kind==0) pivot(out,src,p,a,b*d,b*c, 0,c,-d, -b,a*d,a*c); // Y X
        if(kind==1) pivot(out,src,p,c,-d,0, a*d,a*c,-b, b*d,b*c,a); // X Z
        if(kind==2) pivot(out,src,p,a,0,b, 0,c,0, -b,0,a); // Y scale
    }
}
