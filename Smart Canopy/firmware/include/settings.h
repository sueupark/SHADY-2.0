#pragma once
// Copy to local.h and edit only that ignored file after checking the exact board.
constexpr char SSID_NAME[] = "";
constexpr char PASSWORD[] = "";
constexpr char SERVER[] = "";  // http://<private LAN IP>:8766/v1/poll
constexpr char KEY[] = "";     // 64 lowercase hex characters, used as ASCII
constexpr int SDA_PIN=-1, SCL_PIN=-1, RADAR_RX=-1, RADAR_TX=-1;
constexpr int BME_ADDRESS=0x76;
constexpr bool VERIFIED=false;
constexpr int PERMIT=-1, HOME_NC=-1, HOME_NO=-1, FAR_NC=-1;
constexpr int AUTO_BUTTON=-1, OUT_BUTTON=-1, BACK_BUTTON=-1;
constexpr int R_EN=-1, L_EN=-1, RPWM=-1, LPWM=-1;
