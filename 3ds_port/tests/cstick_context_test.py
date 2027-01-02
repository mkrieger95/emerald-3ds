#!/usr/bin/env python3
"""Exercise actual bottom routing and the storage gate with synthetic states."""
from pathlib import Path
import subprocess
import tempfile
ROOT=Path(__file__).resolve().parents[2]
source=(ROOT/"3ds_port/src/3ds_bottom_ui.c").read_text()
patch=(ROOT/"patches/pokeemerald/0112-cstick-storage-browsing.patch").read_text()
storage="\n".join(line[1:] for line in patch.splitlines() if line.startswith("+") and not line.startswith("+++"))
def block(s, name):
    a=s.index(name+"(")
    a=s.rfind("\n",0,a)+1
    i=s.index("{",a)
    depth=0
    for j in range(i,len(s)):
        if s[j]=="{":depth+=1
        if s[j]=="}":
            depth-=1
            if depth==0:return s[a:j+1]
    raise AssertionError(name)
fixture=r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include "3ds_input.h"
typedef uint8_t u8;typedef uint16_t u16;
enum { SCR_MAP, SCR_BAG, MODE_FIELD=10, MODE_BAG_MENU, MODE_POKEDEX, MODE_STORAGE,
       FOCUS_NONE=0, INSIDE_NONE=0, PLAN_NONE=0, CTR_BAG_VIEW_NONE=0, CTR_BAG_VIEW_LIST,
       CTR_DEX_VIEW_NONE=0, CTR_DEX_VIEW_LIST, HIT_BAG_PREV=1,HIT_BAG_NEXT=2,
       CTR_BAG_ROWS=8,POCKETS_COUNT=5,SE_SELECT=0,
       MSTATE_HANDLE_INPUT=0,MSTATE_MOVE_CURSOR,MSTATE_SCROLL_BOX,MSTATE_SCROLL_BOX_ITEM,
       MOVE_MODE_NORMAL=0,ITEM_NONE=0 };
#define TRUE true
struct CtrBagView{u8 state,pocket;bool pocketSwitch;u16 total;};
struct CtrDexView{u8 state;};
static struct {u8 mode,screen;bool liveBag;struct CtrBagView bv;struct CtrDexView dx;} sShown;
static u8 sScreen=SCR_MAP,sLiveBagPocket,sLiveBagCursor[5],sLiveBagScroll[5];
static bool sLiveBagPending,sMapFly,sSwallow,sForceRedraw;
static unsigned sFocus,sInside;static u16 sInjected;
static struct{bool active;}sSession;
static struct{int kind;}sPlan;
static struct {bool active;}gPaletteFade;
static int CB2_Overworld,CB2_PokeStorage,Task_PokeStorageMain;
static struct {bool inBattle;int *callback2;}gMain={false,&CB2_Overworld};
static bool locked,script,busy,voxel=true,scenario,pc_task=true,mon_moved;
static bool ArePlayerFieldControlsLocked(void){return locked;}
static bool ScriptContext_IsEnabled(void){return script;}
static bool CtrStartMenu_Busy(void){return busy;}
static bool CtrSettings_Voxel(void){return voxel;}
static bool CtrScenario_Active(void){return scenario;}
static CtrInput input={.cstickAvailable=true};
const CtrInput *CtrInput_Get(void){return &input;}
static struct CtrBagView bag={.state=CTR_BAG_VIEW_LIST,.total=20};
static struct CtrDexView dex={.state=CTR_DEX_VIEW_LIST};
static bool CtrBag_GetView(struct CtrBagView *v){*v=bag;return true;}
static bool CtrPokedex_GetView(struct CtrDexView *v){*v=dex;return true;}
static bool CtrStorage_IsOpen(void){return gMain.callback2==&CB2_PokeStorage;}
static void LiveBagTap(u8 id){sLiveBagPocket=(sLiveBagPocket+(id==HIT_BAG_PREV?4:1))%5;}
static void PlaySE(int sound){(void)sound;}
static CtrCstickState sCstick;
static struct {int state,inBoxMovingMode;} storageData,*sStorage=&storageData;
static unsigned sMovingItemId;
static bool FuncIsActiveTask(int task){assert(task==Task_PokeStorageMain);return pc_task;}
static bool IsMonBeingMoved(void){return mon_moved;}
'''
# Task callback names are represented as C functions to match the real gate.
fixture=fixture.replace("static int CB2_Overworld,CB2_PokeStorage,Task_PokeStorageMain;",
"static int CB2_Overworld,CB2_PokeStorage; static void Task_PokeStorageMain(void){}")
fixture=fixture.replace("gMain.callback2 != CB2_PokeStorage","gMain.callback2 != &CB2_PokeStorage")
fixture=fixture.replace("static bool FuncIsActiveTask(int task){assert(task==Task_PokeStorageMain);return pc_task;}",
"static bool FuncIsActiveTask(void (*task)(void)){assert(task==Task_PokeStorageMain);return pc_task;}")
actual=block(storage,"u8 CtrStorage_CstickBrowse").replace("gMain.callback2 != CB2_PokeStorage","gMain.callback2 != &CB2_PokeStorage")
fixture+=actual+"\n"
fixture+=block(source,"static bool CstickField").replace("gMain.callback2 == CB2_Overworld","gMain.callback2 == &CB2_Overworld")+"\n"
fixture+=block(source,"void CtrBottom_CstickLook")+"\n"
fixture+=block(source,"static void CstickFrame").replace("gMain.callback2 == CB2_Overworld","gMain.callback2 == &CB2_Overworld")+"\n"
fixture+=r'''
static void step(u8 mode,int x,int y){input.cstickX=x;input.cstickY=y;sInjected=0;CstickFrame(mode);}
int main(void){
    float x,y;
    step(MODE_FIELD,0,0);input.held=CTR_KEY_RIGHT;step(MODE_FIELD,128,0);
    CtrBottom_CstickLook(&x,&y);assert(x==1 && y==0 && !sInjected);
    input.held=0;locked=true;CtrBottom_CstickLook(&x,&y);assert(!x&&!y);
    locked=false;sScreen=SCR_BAG;sShown.mode=MODE_FIELD;sShown.screen=SCR_BAG;
    sShown.liveBag=true;sShown.bv.total=20;
    step(MODE_FIELD,0,-128);assert(!sInjected && sLiveBagCursor[0]==0);
    step(MODE_FIELD,0,0);step(MODE_FIELD,0,-128);
    assert(!sInjected && sLiveBagCursor[0]==1);CtrBottom_CstickLook(&x,&y);assert(!x&&!y);
    /* Classic menu snapshot can be empty: actual list state is sufficient. */
    gMain.callback2=NULL;sShown.mode=MODE_BAG_MENU;step(MODE_BAG_MENU,0,0);
    step(MODE_BAG_MENU,0,-128);assert(sInjected==CTR_KEY_DOWN);
    bag.state=CTR_BAG_VIEW_NONE;step(MODE_BAG_MENU,128,0);assert(!sInjected);
    bag.state=CTR_BAG_VIEW_LIST;step(MODE_BAG_MENU,128,0);assert(!sInjected);
    step(MODE_BAG_MENU,0,0);step(MODE_BAG_MENU,128,0);assert(sInjected==CTR_KEY_RIGHT);
    sShown.mode=MODE_POKEDEX;step(MODE_POKEDEX,0,0);step(MODE_POKEDEX,128,0);assert(sInjected==CTR_KEY_RIGHT);
    dex.state=CTR_DEX_VIEW_NONE;step(MODE_POKEDEX,0,128);assert(!sInjected);
    gMain.callback2=&CB2_PokeStorage;step(MODE_STORAGE,0,0);step(MODE_STORAGE,128,0);assert(sInjected==CTR_KEY_RIGHT);
    storageData.state=MSTATE_MOVE_CURSOR;assert(CtrStorage_CstickBrowse()==2);
    for(int i=0;i<25;++i){step(MODE_STORAGE,128,0);assert(!sInjected);}
    storageData.state=MSTATE_HANDLE_INPUT;mon_moved=true;assert(!CtrStorage_CstickBrowse());
    step(MODE_STORAGE,0,-128);assert(!sInjected);
    mon_moved=false;step(MODE_STORAGE,0,-128);assert(!sInjected);
    step(MODE_STORAGE,0,0);step(MODE_STORAGE,0,-128);assert(sInjected==CTR_KEY_DOWN);
    sMovingItemId=10;assert(!CtrStorage_CstickBrowse());step(MODE_STORAGE,128,0);assert(!sInjected);
    sMovingItemId=0;pc_task=false;assert(!CtrStorage_CstickBrowse());pc_task=true;
    gMain.inBattle=true;step(MODE_STORAGE,128,0);assert(!sInjected);
    gMain.inBattle=false;input.cstickAvailable=false;step(MODE_STORAGE,128,0);assert(!sInjected);
    return 0;
}
'''
with tempfile.TemporaryDirectory() as d:
    c=Path(d)/"context.c";c.write_text(fixture);exe=Path(d)/"test"
    subprocess.run(["cc","-std=c99","-Wall","-Wextra","-Werror","-I",str(ROOT/"3ds_port/include"),
                    str(c),str(ROOT/"3ds_port/src/3ds_input_decode.c"),"-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
print("C-stick: actual context routing, live/classic bag, Dex page, PC browse/animation, blocked actions and old hardware passed")
