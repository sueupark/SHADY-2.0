#include <cassert>
#include "interlocks.h"
int main(){
    Controls c={true,false,true,true,true,false,false};
    Trigger trigger;
    assert(trigger.take(c,true)==STOP); // held at boot
    c.automatic=false;
    assert(trigger.take(c,true)==STOP);
    c.automatic=true;
    assert(trigger.take(c,true)==AUTO);
    assert(trigger.take(c,true)==STOP); // no repeats while held
    c.reverse=true;
    assert(c.pressed()==STOP);
    c.automatic=false;
    assert(!c.allows(BACK,true));
    c.homeNO=false;
    assert(!c.valid()); // broken home circuit
    c.homeNC=true;
    assert(c.allows(BACK,true));
    c.permit=false;
    assert(!c.allows(BACK,false));
    c.permit=true; c.reverse=false; c.forward=true;
    assert(!c.allows(OUT,true)); // cannot start midstroke
    assert(c.allows(OUT,false));
    c.farNC=false;
    assert(!c.allows(OUT,false));
    assert(!withinLease(350,0));
    assert(!withinJog(351,0,300));
    assert(!withinJog(100,0,20));
    assert(withinJog(5,UINT32_MAX-20,UINT32_MAX-10));
    Radar radar;
    assert(!radar.safe(1));
    uint8_t bytes[]={244,243,242,241,13,0,2,170,0,0,0,0,0,0,0,0,0,85,0,248,247,246,245};
    for(auto b:bytes) radar.push(b,10);
    assert(radar.safe(11));
    assert(!radar.safe(260));
    bytes[8]=1;
    for(auto b:bytes) radar.push(b,270);
    assert(!radar.safe(271));
    bytes[8]=0;bytes[22]=0;
    for(auto b:bytes) radar.push(b,280);
    assert(!radar.safe(281));
}
