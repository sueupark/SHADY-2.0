#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <Wire.h>
#include <Adafruit_VEML7700.h>
#include <Adafruit_BME280.h>
#include <mbedtls/md.h>
#include <driver/gpio.h>
#include <esp_timer.h>
#include "interlocks.h"
#if __has_include("local.h")
#include "local.h"
#else
#include "settings.h"
#endif

Adafruit_BME280 weather;
Adafruit_VEML7700 light;
HardwareSerial serialRadar(1);
Radar radar;
Trigger trigger;
bool configured=false, outputs=false;
esp_timer_handle_t cutoff=nullptr;
volatile uint32_t changes=0;
void IRAM_ATTR changed(){ ++changes; }
const int inputs[]={PERMIT, HOME_NC, HOME_NO, FAR_NC, AUTO_BUTTON, OUT_BUTTON, BACK_BUTTON};
const int motors[]={R_EN,L_EN,RPWM,LPWM};
const char* names[]={"stop","auto","extend","retract"};

bool pinsOK(){
    int pins[]={SDA_PIN,SCL_PIN,RADAR_RX,RADAR_TX,PERMIT,HOME_NC,HOME_NO,FAR_NC,
                AUTO_BUTTON,OUT_BUTTON,BACK_BUTTON,R_EN,L_EN,RPWM,LPWM};
    for(int i=0;i<(VERIFIED?15:4);++i){
        int p=pins[i];
        if(p<0 || p>48 || !GPIO_IS_VALID_OUTPUT_GPIO(p)) return false;
        for(int j=0;j<i;j++) if(pins[j]==p) return false;
    }
    return true;
}
void off(){
    if(outputs) for(int pin:motors) digitalWrite(pin,LOW);
}
bool closed(int pin){ return digitalRead(pin)==LOW; }
Controls controls(){
    if(!outputs) return {};
    return {closed(PERMIT),closed(HOME_NC),closed(HOME_NO),closed(FAR_NC),
            closed(AUTO_BUTTON),closed(OUT_BUTTON),closed(BACK_BUTTON)};
}
void drain(){
    while(serialRadar.available()) radar.push(serialRadar.read(),millis());
}
bool ack(uint8_t addr){
    Wire.beginTransmission(addr);
    return Wire.endTransmission()==0;
}
String hexBytes(const uint8_t *buf,int count){
    String result;
    const char *digits="0123456789abcdef";
    for(int i=0;i<count;i++){result+=digits[buf[i]>>4];result+=digits[buf[i]&15];}
    return result;
}
String signText(const String &text){
    uint8_t digest[32];
    if(mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256),
        (const unsigned char*)KEY,strlen(KEY),(const unsigned char*)text.c_str(),
        text.length(),digest)!=0) return "";
    return hexBytes(digest,32);
}
bool exchange(const String &body,Request wanted){
    HTTPClient http;
    http.setConnectTimeout(180);
    http.setTimeout(180);
    if(!http.begin(SERVER)) return false;
    String sig=signText("sample:"+body);
    if(sig.length()!=64){http.end();return false;}
    http.addHeader("Content-Type","application/json");
    http.addHeader("X-Signature",sig);
    int code=http.POST(body);
    String response;
    if(code==200 && http.getSize()>0 && http.getSize()<80) response=http.getString();
    http.end();
    String command=wanted==BACK?"retract":"extend";
    String mac=signText("reply:"+sig+":"+command);
    return wanted!=STOP && mac.length()==64 && response==command+":"+mac;
}

void setup(){
    Serial.begin(115200);
    if(!pinsOK() || strlen(KEY)!=64 || !strlen(SSID_NAME) || !strlen(SERVER)){
        Serial.println("Disabled: check local.h and GPIO assignments"); return;
    }
    if(VERIFIED){
        for(int pin:motors){digitalWrite(pin,LOW);pinMode(pin,OUTPUT);digitalWrite(pin,LOW);}
        outputs=true;
        esp_timer_create_args_t args={};
        args.callback=[](void*){off();};
        args.name="jog-off";
        if(esp_timer_create(&args,&cutoff)!=ESP_OK) return;
        for(int pin:inputs){pinMode(pin,INPUT_PULLUP);attachInterrupt(pin,changed,CHANGE);}
    }
    serialRadar.begin(256000,SERIAL_8N1,RADAR_RX,RADAR_TX);
    if(!Wire.begin(SDA_PIN,SCL_PIN) || !light.begin() || !weather.begin(BME_ADDRESS)){
        Serial.println("Sensor initialization failed; reset after repair");return;
    }
    light.setGain(VEML7700_GAIN_1_8);
    light.setIntegrationTime(VEML7700_IT_25MS);
    WiFi.mode(WIFI_STA);
    WiFi.setAutoReconnect(true);
    WiFi.begin(SSID_NAME,PASSWORD);
    configured=true;
}
const char *flag(bool v){return v?"true":"false";}

void loop(){
    off();
    if(!configured || WiFi.status()!=WL_CONNECTED){
        trigger.ready=false;delay(100);return;
    }
    // Discard queued radar bytes after blocking network I/O. Require a new frame.
    while(serialRadar.available()) serialRadar.read();
    radar=Radar{};
    uint32_t wait=millis();
    while(millis()-wait<150){drain();delay(1);}
    float lux=light.readLux(VEML_LUX_CORRECTED_NOWAIT);
    float temp=weather.readTemperature(), humidity=weather.readHumidity();
    bool healthy=ack(0x10) && ack(BME_ADDRESS) && light.readALS()<65535 &&
        isfinite(lux) && lux>=0 && lux<=120000 && isfinite(temp) && temp>=-10 &&
        temp<=45 && isfinite(humidity) && humidity>=0 && humidity<=100;
    if(!healthy){trigger.ready=false; Serial.println("Sensor fault");delay(150);return;}
    drain();
    uint32_t start=millis(), edge=changes;
    Controls c=controls();
    bool clear=radar.safe(start);
    Request r=trigger.take(c,clear);
    uint8_t random[16];esp_fill_random(random,sizeof(random));
    char buf[420];
    snprintf(buf,sizeof(buf),
        R"({"nonce":"%s","lux":%.3f,"temperature":%.3f,"humidity":%.3f,"healthy":%s,"presence":%s,"home":%s,"end":%s,"permitted":%s,"request":"%s"})",
        hexBytes(random,16).c_str(),lux,temp,humidity,flag(radar.valid),flag(!clear),flag(c.homeNO),
        flag(outputs && !c.farNC),flag(c.valid()),names[r]);
    bool approved=exchange(String(buf),r);
    Serial.println(buf);
    // Never wait for HTTP with a motor energized. Require a fresh post-reply scan.
    if(!approved || !outputs || changes!=edge || !withinLease(millis(),start)) return;
    while(serialRadar.available()) serialRadar.read();
    radar=Radar{};
    while(withinLease(millis(),start) && !radar.received){drain();delay(1);}
    if(changes!=edge || !controls().allows(r,true) || !radar.safe(millis()) ||
       WiFi.status()!=WL_CONNECTED || !withinLease(millis(),start)) return;
    uint32_t began=millis();
    uint32_t remaining=REPLY_MS-(began-start);
    if(remaining<JOG_MS || esp_timer_start_once(cutoff,JOG_MS*1000ULL)!=ESP_OK) return;
    digitalWrite(r==BACK?LPWM:RPWM,HIGH);
    digitalWrite(R_EN,HIGH);digitalWrite(L_EN,HIGH);
    while(withinJog(millis(),start,began) && WiFi.status()==WL_CONNECTED){
        drain();
        if(!radar.safe(millis()) || !controls().allows(r,false)) break;
        delay(1);
    }
    off();
    esp_timer_stop(cutoff);
    Serial.println("Jog ended; release all buttons");
}
