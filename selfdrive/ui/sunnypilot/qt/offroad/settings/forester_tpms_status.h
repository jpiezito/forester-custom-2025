#pragma once
#include <cstdint>

// Subaru TSB 05-78-20, pages 2-3. Input is an already validated SSM status byte,
// not an arbitrary CAN payload. Missing/stale data must be handled by the caller.
namespace forester_tpms {
struct Status {
  bool low_battery, sensor_fault, lf_response, position_flag, rolling;
  unsigned mode;
};
constexpr Status decode(uint8_t b) {
  return {bool(b & 0x80), bool(b & 0x40), bool(b & 0x20),
          bool(b & 0x10), bool(b & 0x08), unsigned(b & 7)};
}
static_assert(decode(0x86).low_battery && !decode(0x86).sensor_fault && decode(0x86).mode == 6, "battery");
static_assert(decode(0x46).sensor_fault && !decode(0x46).low_battery, "fault");
static_assert(decode(0xc6).low_battery && decode(0xc6).sensor_fault, "combined");
static_assert(decode(0x1c).position_flag && decode(0x1c).rolling && decode(0x1c).mode == 4, "position");
static_assert(!decode(0x0e).position_flag && decode(0x0e).mode == 6, "normal");
}
