# Pick Me Up - Interactive Store Display

Group 4: Shelf Aware - ISM 6106 System Analysis and Design

IoT display stand built on the Raspberry Pi Pico 2 W. When a customer lifts a
product, a light sensor detects it, the slot lights up, the buzzer beeps and the LCD
shows product info. Each pickup is logged, and a password-protected web
dashboard shows managers pickup counts, hold times, items not returned, and lets them refill an empty slot.

## Repository layout
- `src/` - our project code (MicroPython)
  - `main.py` - entry point: hardware pins, sensor thresholds, Wi-Fi toggle, 50 ms main loop
  - `DisplayStand.py` - coordinates the 3 product slots, shared LCD, buzzer and event logger
  - `ProductSlot.py` - slot state machine (Ready, Lifted, Needs Refill, Refilling), 300 ms debounce, 30 s timeout
  - `Product.py` - product info and 16x2 LCD formatting
  - `LightSensor.py` - non-blocking light sensor reader (GP26, GP27, GP28)
  - `PickupEvent.py` - one shopper pickup: hold time, classification, JSON
  - `EventLogger.py` - saves events to flash (`events.json`) and computes product stats
  - `WebDashboard.py` - manager dashboard, subclass of `Net.WebServer`: login, `/api/stats`, refill
  - `secrets.example.py` - credential template (copy to `secrets.py`, never commit it)
- `lib/` - course PicoLibrary files used by the project: `Log.py`, `Displays.py`, `pico_i2c_lcd.py`, `lcd_api.py`, `Lights.py`, `LightStrip.py`, `Buzzer.py`, `Net.py`
- `docs/` - UML class diagram, slot state diagram and software design notes
- `archive/early-prototype/` - first version of the classes, kept for reference

## Running
1. Copy `src/secrets.example.py` to `secrets.py` and fill in your Wi-Fi and dashboard passwords.
2. With Thonny, copy every file in `src/` and `lib/` (plus your `secrets.py`) to the root of the Pico.
3. Run `main.py`. Set `ENABLE_WIFI` and `USE_ACCESS_POINT` at the top of `main.py` to choose how the dashboard connects.

Never commit Wi-Fi passwords: `secrets.py` is listed in `.gitignore`.
