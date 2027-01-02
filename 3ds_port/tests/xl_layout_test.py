#!/usr/bin/env python3
"""Compile the real XL compositor helpers against synthetic draw traces."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
src = ROOT / "3ds_port/src/video"

def block(path, name):
    source = path.read_text()
    start = source.index("static bool " + name + "(")
    left = source.index("{", start)
    depth = 0
    for i in range(left, len(source)):
        if source[i] == "{": depth += 1
        elif source[i] == "}":
            depth -= 1
            if depth == 0: return source[start:i+1]
    raise AssertionError("unclosed block")

fixture = r'''
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "ctr_xl_layout.h"
#define CTR_GAME_WIDTH 400
#define CTR_GAME_HEIGHT 240
#define CTR_CENTRED_STARTER 5
typedef uint16_t u16;
static bool sFieldUi=true,sFieldVoxel,sFieldBanner,sStage,sBattle,sCentred,
            sTransitionCompose,sScissored,sXlModel=true,sMapNamePopup=true,sStageZoomed;
static unsigned sCentredScreen;
static int sClipX0,sClipY0,sClipX1=400,sClipY1=240,CTR_VIEW_X,CTR_VIEW_Y;
static float sZoom=1,sOffX,sOffY,sLayerShift=76;
static unsigned regs[0x50];
static unsigned Reg(unsigned addr){return regs[addr];}
typedef struct {int x0,x1,y0,y1;float zoom,offx,offy;} Span;
static Span spans[3]; static int span_count,rests;
static void DrawTextSpan(unsigned bg,int x0,int x1,int y0,int y1){
    assert(bg==0 && span_count<3);
    spans[span_count++]=(Span){x0,x1,y0,y1,sZoom,sOffX,sOffY};
}
static void ViewBase(void){++rests;}
typedef struct {int filter;} C3D_Tex;
typedef struct {u16 width,height;float left,top,right,bottom;} Tex3DS_SubTexture;
typedef struct {C3D_Tex *tex;const Tex3DS_SubTexture *sub;} C2D_Image;
enum {GPU_NEAREST,GPU_LINEAR};
static int draws, flushes, rayquaza=-1;
static float drawx,drawy,drawsx,drawsy;
static Tex3DS_SubTexture drawn;
static void C2D_Flush(void){++flushes;}
static void C3D_TexSetFilter(C3D_Tex *t,int min,int mag){assert(min==mag);t->filter=min;}
static void C3D_TexBind(int unit,C3D_Tex *t){assert(unit==0 && t);}
static void C2D_DrawImageAt(C2D_Image image,float x,float y,float z,void *tint,float sx,float sy){
    assert(image.tex->filter==GPU_LINEAR && z==0 && tint==NULL);
    drawn=*image.sub;drawx=x;drawy=y;drawsx=sx;drawsy=sy;++draws;
}
static int CtrTitleScreen_RayquazaBg(void){return rayquaza;}
'''
fixture += block(src/"compose.inc","DrawXlMapNameBg") + "\n"
fixture += block(src/"bottom.inc","XlPictureBlit") + "\n"
fixture += r'''
static bool near(float a,float b){return fabsf(a-b)<0.001f;}
int main(void){
    for(unsigned m=0;m<256;++m)
        assert(CtrXl_IsLargeModel(m)==(m==1||m==4||m==5));
    for(int xl=0;xl<2;++xl)for(int mode=0;mode<3;++mode){
        CtrXlCrop c=CtrXl_PictureCrop(xl,mode==1,mode==2);
        assert(c.width*240==c.height*400);
        assert(c.x<=80 && c.y<=40 && c.x+c.width>=320 && c.y+c.height>=200);
        assert(c.width==(!xl||!mode?400:mode==1?320:280));
    }
    assert(CtrXl_MapNameWindow(0,1,1,10,3,14));
    assert(!CtrXl_MapNameWindow(0,2,15,27,4,15));
    assert(!CtrXl_MapNameWindow(1,1,1,10,3,14));
    assert(CtrXl_MapNameOverlap(0,2,1,10,3));
    assert(!CtrXl_MapNameOverlap(0,2,15,27,4));
    assert(!CtrXl_MapNameOverlap(0,21,1,5,10));
    assert(!CtrXl_MapNameOverlap(1,1,1,10,3));
    /* All slide positions, both 2D and voxel text paths, various parallax. */
    for(int voxel=0;voxel<2;++voxel){
        sFieldUi=!voxel;sFieldVoxel=voxel;
        for(int shift=68;shift<=84;shift+=8){
            sLayerShift=shift;
            for(unsigned y=0;y<=40;++y){
                regs[0x12]=y;span_count=0;
                bool drew=DrawXlMapNameBg(0);
                assert(drew==(y<40));
                if(!drew){assert(!span_count);continue;}
                assert(span_count==3);
                assert(spans[0].x0==96 && spans[0].x1==256 && spans[0].zoom==1);
                assert(spans[1].y0==40-(int)y && spans[1].x1==96 && spans[1].zoom==1);
                assert(spans[2].x0==0 && spans[2].x1==96 && spans[2].y0==-(int)y && spans[2].y1==40-(int)y);
                assert(near(spans[2].zoom,1.5f));
                assert(near(shift*spans[2].zoom+spans[2].offx,shift));
                assert(near(96*spans[2].zoom,144));
                assert(near(sZoom,1.0f)&&near(sOffX,0)&&near(sOffY,0));
            }
        }
    }
    regs[0x12]=0;span_count=0;sXlModel=false;assert(!DrawXlMapNameBg(0));
    sXlModel=true;assert(!DrawXlMapNameBg(1));
    sMapNamePopup=false;assert(!DrawXlMapNameBg(0));sMapNamePopup=true;
    sFieldBanner=true;assert(!DrawXlMapNameBg(0));sFieldBanner=false;
    sScissored=true;assert(!DrawXlMapNameBg(0));sScissored=false;
    sCentred=true;assert(!DrawXlMapNameBg(0));sCentred=false;
    regs[0x10]=1;assert(!DrawXlMapNameBg(0));regs[0x10]=0;
    regs[0]=0x2000;assert(!DrawXlMapNameBg(0));regs[0]=0;
    assert(!span_count);
    /* Actual texture-blit helper: preserve stereo displacement, restore
       filter, and keep standard/unknown hardware untouched. */
    C3D_Tex tex={GPU_NEAREST};
    assert(!XlPictureBlit(&tex,0));
    sStage=true;rayquaza=2;
    for(int dx=-8;dx<=8;dx+=8){
        assert(XlPictureBlit(&tex,dx));assert(near(drawx,dx)&&near(drawy,0));
        assert(drawn.width==320 && drawn.height==192 && near(drawsx,1.25f)&&near(drawsy,drawsx));
        assert(tex.filter==GPU_NEAREST);
        assert(near(drawn.left,40.0f/512)&&near(drawn.top,1-24.0f/256));
    }
    sStageZoomed=true;assert(!XlPictureBlit(&tex,0));sStageZoomed=false;
    sStage=false; sCentred=true;sCentredScreen=CTR_CENTRED_STARTER;
    assert(XlPictureBlit(&tex,0));
    assert(drawn.width==280 && drawn.height==168 && near(drawsx,10.0f/7)&&near(drawsy,drawsx));
    sXlModel=false;assert(!XlPictureBlit(&tex,0));
    sXlModel=true;sCentredScreen=1;assert(!XlPictureBlit(&tex,0));
    assert(draws==4 && flushes==8);
    return 0;
}
'''
with tempfile.TemporaryDirectory(prefix="xl-layout-") as d:
    c=Path(d)/"test.c";c.write_text(fixture)
    exe=Path(d)/"test"
    subprocess.run(["cc","-std=c99","-Wall","-Wextra","-Werror","-I",str(ROOT/"3ds_port/include"),str(c),"-lm","-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
assert "XlPictureBlit(&sSurface, 0.0f)" in (src/"bottom.inc").read_text()
bands=(src/"bands.inc").read_text()
assert "XlPictureBlit(&sBandTex[count - 1], 0.0f)" in bands and "XlPictureBlit(&sBandTex[band], dx)" in bands
print("XL layout: all models, safe crops, stereo offsets, texture filter restoration, 246 slide traces and fallbacks passed")
