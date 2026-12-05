"""
# main.py
# Entry point for the "Pick Me Up" Interactive Store Display on Raspberry Pi Pico 2 W
# Author: Joseph Londono
"""

import time
from Log import *
from Displays import LCDDisplay
from LightStrip import LightStrip
from Buzzer import PassiveBuzzer
from Product import Product
from LightSensor import LightSensor
from ProductSlot import ProductSlot
from EventLogger import EventLogger
from DisplayStand import DisplayStand

# --- Quick Toggles ---
ENABLE_WIFI = True       # Set True to enable the Manager Web Dashboard
USE_ACCESS_POINT = True  # True = Pico creates its own Wi-Fi (192.168.4.1); False = join router/hotspot
CALIBRATION_MODE = False # Set True to print live GP26/GP27/GP28 ADC values for threshold calibration

# --- Hardware Pin Configuration ---
LCD_SDA_PIN = 0
LCD_SCL_PIN = 1
NEOPIXEL_PIN = 2
NEOPIXEL_COUNT = 8
BUZZER_PIN = 16

SLOT1_SENSOR_PIN = 26    # ADC0 (Physical Pin 31)
SLOT2_SENSOR_PIN = 27    # ADC1 (Physical Pin 32)
SLOT3_SENSOR_PIN = 28    # ADC2 (Physical Pin 34)

SLOT1_PIXEL = 0          # NeoPixel index for Slot 1 (Laptop)
SLOT2_PIXEL = 3          # NeoPixel index for Slot 2 (TV)
SLOT3_PIXEL = 7          # NeoPixel index for Slot 3 (Phone)

# --- Sensor Calibration Settings ---
# Adjust these after running with CALIBRATION_MODE = True.
# Set SENSOR_LOW_ACTIVE = False if lifting a product makes the ADC value GO UP.
# Set SENSOR_LOW_ACTIVE = True  if lifting a product makes the ADC value GO DOWN.
SENSOR_LOW_ACTIVE = False
SLOT1_THRESHOLD = 18000
SLOT2_THRESHOLD = 22000
SLOT3_THRESHOLD = 26000

TIMEOUT_SECONDS = 30     # Seconds before an unreturned item is marked "Needs Refill"
DEBOUNCE_MS = 300        # Sensor must hold steady for 300 ms to register pickup/return
LOOP_DELAY_MS = 50       # Main loop interval (50 ms)


def run_calibration(sensors):
    """Print live raw ADC readings for all 3 slots to help pick thresholds."""
    Log.i("Calibration mode active - cover and uncover each sensor (Ctrl-C to stop)")
    while True:
        readings = [f"Slot {i+1} (GP{s.pin}): {s.read()}" for i, s in enumerate(sensors)]
        Log.i(" | ".join(readings))
        time.sleep(0.5)


def main():
    """Initialize hardware, load saved events, and run the 50 ms main loop."""
    Log.i("==================================================")
    Log.i("Starting Pick Me Up Interactive Store Display...")
    Log.i("==================================================")

    # 1. Sensors
    sensor1 = LightSensor(SLOT1_SENSOR_PIN, threshold=SLOT1_THRESHOLD, lowActive=SENSOR_LOW_ACTIVE, name="Slot 1 LDR")
    sensor2 = LightSensor(SLOT2_SENSOR_PIN, threshold=SLOT2_THRESHOLD, lowActive=SENSOR_LOW_ACTIVE, name="Slot 2 LDR")
    sensor3 = LightSensor(SLOT3_SENSOR_PIN, threshold=SLOT3_THRESHOLD, lowActive=SENSOR_LOW_ACTIVE, name="Slot 3 LDR")

    if CALIBRATION_MODE:
        run_calibration([sensor1, sensor2, sensor3])
        return

    # 2. Shared output hardware (LCD, NeoPixel strip, Passive Buzzer)
    lcd = LCDDisplay(sda=LCD_SDA_PIN, scl=LCD_SCL_PIN)
    strip = LightStrip(pin=NEOPIXEL_PIN, name="Stand Strip", numleds=NEOPIXEL_COUNT, brightness=0.4)
    strip.off()
    buzzer = PassiveBuzzer(pin=BUZZER_PIN, name="Stand Buzzer")

    # 3. Event logger (restores history from flash after restart)
    logger = EventLogger("events.json")
    logger.loadFromFile()

    # 4. Products & Slots
    laptop = Product(1, "Laptop", 499, "Electronics", "Buy this Laptop!")
    tv = Product(2, "TV", 799, "Electronics", "Big TV for the Family!", lcdPromo="Big TV for All!")
    phone = Product(3, "Phone", 699, "Electronics", "Phone for All!")

    stand = DisplayStand(standId=1, location="Main Aisle", screen=lcd, buzzer=buzzer, logger=logger)
    stand.addSlot(ProductSlot(1, laptop, sensor1, light=strip, pixelIndex=SLOT1_PIXEL, timeoutSeconds=TIMEOUT_SECONDS, debounceMs=DEBOUNCE_MS))
    stand.addSlot(ProductSlot(2, tv, sensor2, light=strip, pixelIndex=SLOT2_PIXEL, timeoutSeconds=TIMEOUT_SECONDS, debounceMs=DEBOUNCE_MS))
    stand.addSlot(ProductSlot(3, phone, sensor3, light=strip, pixelIndex=SLOT3_PIXEL, timeoutSeconds=TIMEOUT_SECONDS, debounceMs=DEBOUNCE_MS))
    stand.updateScreen()

    # 5. Optional Wi-Fi & Manager Web Dashboard
    dashboard = None
    if ENABLE_WIFI:
        try:
            import secrets
            from Net import Net
            from WebDashboard import WebDashboard

            net = Net()
            if USE_ACCESS_POINT:
                import network
                ap_ssid = "PickMeUp"
                ap_pass = secrets.WIFI_PASSWORD if len(secrets.WIFI_PASSWORD) >= 8 else "pickmeup123"
                ap = network.WLAN(network.AP_IF)
                ap.active(False)
                ap.config(ssid=ap_ssid, password=ap_pass)
                ap.active(True)
                time.sleep(0.5)
                net._ap = ap
                Log.i(f"Access Point ready: SSID='{ap_ssid}', IP={net.getLocalIp()}")
            else:
                net.connect(secrets.WIFI_SSID, secrets.WIFI_PASSWORD)
            dashboard = WebDashboard(net, stand, logger, password=secrets.DASHBOARD_PASSWORD)
            dashboard.start(port=80)
        except Exception as e:
            Log.e(f"Wi-Fi / Dashboard startup failed (continuing offline): {e}")
            dashboard = None

    # 6. Non-blocking 50 ms main loop
    Log.i("Display ready! Monitoring 3 slots...")
    try:
        while True:
            stand.checkSlots()
            if dashboard is not None:
                dashboard.poll()
            if hasattr(time, "sleep_ms"):
                time.sleep_ms(LOOP_DELAY_MS)
            else:
                time.sleep(LOOP_DELAY_MS / 1000.0)
    except KeyboardInterrupt:
        Log.i("Shutdown requested - cleaning up...")
    finally:
        if dashboard is not None:
            dashboard.stop()
        buzzer.stop()
        strip.off()
        lcd.clear()
        Log.i("Pick Me Up Display stopped cleanly.")


if __name__ == "__main__":
    main()
