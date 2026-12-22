#pragma once
#include <stdint.h>

enum Request { STOP, AUTO, OUT, BACK };
constexpr uint32_t REPLY_MS = 350, JOG_MS = 80;
inline bool withinLease(uint32_t now, uint32_t start) {
    return now-start < REPLY_MS;
}
inline bool withinJog(uint32_t now, uint32_t start, uint32_t began) {
    return withinLease(now,start) && now-began < JOG_MS;
}
struct Controls {
    bool permit, homeNC, homeNO, farNC;
    bool automatic, forward, reverse;
    bool valid() const { return permit && homeNC != homeNO && !(homeNO && !farNC); }
    int buttons() const { return automatic + forward + reverse; }
    Request pressed() const {
        if (!valid() || buttons()!=1) return STOP;
        return automatic ? AUTO : (forward ? OUT : BACK);
    }
    bool allows(Request r, bool starting) const {
        if (r == STOP || pressed()!=r) return false;
        if (r==BACK) return homeNC;
        return farNC && (!starting || homeNO);
    }
};

struct Trigger {
    bool ready=false;
    Request take(Controls c, bool healthy) {
        bool armed=ready;
        ready=healthy && c.valid() && !c.buttons();
        if (!healthy || !armed) return STOP;
        Request r=c.pressed();
        return c.allows(r,true) ? r : STOP;
    }
};

// LD2410C normal-mode UART frames. Reject stale or malformed traffic.
struct Radar {
    uint8_t frame[23]={};
    uint32_t received=0;
    bool clear=false, valid=false;
    void push(uint8_t b,uint32_t now) {
        for(int i=0;i<22;i++) frame[i]=frame[i+1];
        frame[22]=b;
        if(frame[0]!=0xf4 || frame[1]!=0xf3 || frame[2]!=0xf2 || frame[3]!=0xf1) return;
        valid=frame[4]==13 && frame[5]==0 && frame[6]==2 && frame[7]==0xaa &&
              frame[8]<=3 && frame[17]==0x55 && frame[18]==0 &&
              frame[19]==0xf8 && frame[20]==0xf7 && frame[21]==0xf6 && frame[22]==0xf5;
        clear=valid && frame[8]==0;
        received=now;
    }
    bool safe(uint32_t now) const { return clear && now-received<250; }
};
