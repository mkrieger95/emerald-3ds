#include <assert.h>
#include <limits.h>
#include <stdio.h>
#include "3ds_input.h"

int main(void)
{
    CtrInput state = {0};
    CtrInputSample sample = {.cstickAvailable=true,.cstickX=128,.cstickY=-94};
    CtrInput_Update(&state,&sample);
    assert(state.cstickAvailable && state.cstickX==128 && state.cstickY==-94);
    assert(!state.held && !state.down && !state.physicalHeld);
    sample.buttons=CTR_KEY_RIGHT;
    CtrInput_Update(&state,&sample);
    assert(state.held==CTR_KEY_RIGHT && state.physicalHeld==CTR_KEY_RIGHT);
    sample.cstickAvailable=false;
    CtrInput_Update(&state,&sample);
    assert(!state.cstickAvailable && !state.cstickX && !state.cstickY);

    CtrCstickState s={0};
    assert(!CtrCstick_Update(&s,CTR_CSTICK_LOOK,128,0,false,true));
    assert(!s.lookX); /* entering tilted requires release */
    assert(!CtrCstick_Update(&s,CTR_CSTICK_LOOK,0,0,false,true));
    for (int i=-10;i<=10;++i) {
        assert(!CtrCstick_Update(&s,CTR_CSTICK_LOOK,i,-i,false,true));
        assert(!s.lookX && !s.lookY);
    }
    assert(!CtrCstick_Update(&s,CTR_CSTICK_LOOK,98,128,true,true));
    assert(s.lookX>0 && s.lookX<1 && s.lookY==1); /* move independently */
    assert(!CtrCstick_Update(&s,CTR_CSTICK_LOOK,INT_MIN,INT_MAX,false,true));
    assert(s.lookX==-1 && s.lookY==1);
    assert(!CtrCstick_Update(&s,CTR_CSTICK_LOOK,0,0,false,true));
    assert(!s.lookX && !s.lookY);

    static const CtrCstickContext contexts[]={CTR_CSTICK_LIVE_BAG,CTR_CSTICK_BAG,CTR_CSTICK_DEX,CTR_CSTICK_PC};
    for(unsigned c=0;c<sizeof(contexts)/sizeof(contexts[0]);++c) {
        CtrCstickContext context=contexts[c];
        CtrCstick_Update(&s,CTR_CSTICK_LOOK,0,0,false,true);
        CtrCstick_Update(&s,CTR_CSTICK_LOOK,128,0,false,true);
        assert(!CtrCstick_Update(&s,context,128,0,false,true));
        assert(!s.lookX && !s.lookY);
        assert(!CtrCstick_Update(&s,context,128,0,false,true));
        CtrCstick_Update(&s,context,0,0,false,true);
        assert(CtrCstick_Update(&s,context,0,-128,false,true)==CTR_KEY_DOWN);
        unsigned pulses=1;
        for(unsigned i=1;i<=100;++i){
            uint16_t k=CtrCstick_Update(&s,context,0,-128,false,true);
            assert(k==0 || k==CTR_KEY_DOWN);
            if(k) ++pulses;
            assert(!s.lookX && !s.lookY);
        }
        assert(pulses>18 && pulses<30);
        assert(CtrCstick_Update(&s,context,128,0,false,true)==CTR_KEY_RIGHT);
        for(unsigned i=0;i<30;++i)assert(!CtrCstick_Update(&s,context,128,0,false,false));
        assert(!CtrCstick_Update(&s,context,128,0,true,true));
        assert(!CtrCstick_Update(&s,context,128,0,false,true));
        CtrCstick_Update(&s,context,0,0,false,true);
        assert(CtrCstick_Update(&s,context,-128,0,false,true)==CTR_KEY_LEFT);
        assert(!CtrCstick_Update(&s,CTR_CSTICK_NONE,-128,0,false,true));
        assert(!CtrCstick_Update(&s,CTR_CSTICK_LOOK,-128,0,false,true));
        assert(!s.lookX);
    }
    CtrCstick_Reset(&s);
    assert(!s.lookX && !s.lookY && !s.direction && !s.armed);
    printf("C-stick: isolated input, deadzone, context transitions, camera-only movement, safe accelerated menu pulses passed\n");
    return 0;
}
