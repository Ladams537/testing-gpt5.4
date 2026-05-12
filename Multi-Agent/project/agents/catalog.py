from __future__ import annotations

from statistics import median


FAB_CLASS_RULES = {
    "standard_4mil": {
        "min_trace_width_mm": 0.100,
        "min_spacing_mm": 0.100,
        "min_drill_mm": 0.200,
        "min_annular_ring_mm": 0.100,
        "max_density_components_per_cm2": 9,
        "standard_panel_mm": {"x": 100.0, "y": 100.0},
    }
}


PRICE_DATABASE = {
    "BUCK5V-1A": {
        "category": "regulator",
        "unit_price_usd": 2.45,
        "sources": 3,
        "lifecycle": "ACTIVE",
        "intro_year": 2021,
        "alternatives": [],
        "max_current_a": 1.0,
        "theta_ja_c_per_w": 32.0,
    },
    "REG-3V3-HOT": {
        "category": "regulator",
        "unit_price_usd": 3.40,
        "sources": 2,
        "lifecycle": "ACTIVE",
        "intro_year": 2013,
        "alternatives": ["LDO33-500", "LDO33-1A"],
        "max_current_a": 0.6,
        "theta_ja_c_per_w": 52.0,
    },
    "LDO33-500": {
        "category": "regulator",
        "unit_price_usd": 1.90,
        "sources": 3,
        "lifecycle": "ACTIVE",
        "intro_year": 2022,
        "alternatives": [],
        "max_current_a": 0.5,
        "theta_ja_c_per_w": 58.0,
    },
    "LDO33-1A": {
        "category": "regulator",
        "unit_price_usd": 2.65,
        "sources": 4,
        "lifecycle": "ACTIVE",
        "intro_year": 2021,
        "alternatives": [],
        "max_current_a": 1.0,
        "theta_ja_c_per_w": 40.0,
    },
    "REG-1V8-LDO": {
        "category": "regulator",
        "unit_price_usd": 1.10,
        "sources": 3,
        "lifecycle": "ACTIVE",
        "intro_year": 2019,
        "alternatives": ["REG-1V8-500MA"],
        "max_current_a": 0.15,
        "theta_ja_c_per_w": 60.0,
    },
    "REG-1V8-500MA": {
        "category": "regulator",
        "unit_price_usd": 1.55,
        "sources": 4,
        "lifecycle": "ACTIVE",
        "intro_year": 2023,
        "alternatives": [],
        "max_current_a": 0.5,
        "theta_ja_c_per_w": 42.0,
    },
    "STM32F405RGT6": {
        "category": "microcontroller",
        "unit_price_usd": 8.20,
        "sources": 4,
        "lifecycle": "ACTIVE",
        "intro_year": 2016,
        "alternatives": [],
    },
    "ESP32-WROOM-32E": {
        "category": "wireless_module",
        "unit_price_usd": 4.80,
        "sources": 4,
        "lifecycle": "ACTIVE",
        "intro_year": 2020,
        "alternatives": [],
    },
    "ADC16-PREC": {
        "category": "adc",
        "unit_price_usd": 11.20,
        "sources": 2,
        "lifecycle": "ACTIVE",
        "intro_year": 2017,
        "alternatives": ["ADC16-LC"],
    },
    "ADC16-LC": {
        "category": "adc",
        "unit_price_usd": 6.75,
        "sources": 4,
        "lifecycle": "ACTIVE",
        "intro_year": 2024,
        "alternatives": [],
    },
    "CAN-LEGACY-5V": {
        "category": "transceiver",
        "unit_price_usd": 2.80,
        "sources": 1,
        "lifecycle": "NRND",
        "intro_year": 2006,
        "alternatives": ["CAN-FD-MODERN"],
    },
    "CAN-FD-MODERN": {
        "category": "transceiver",
        "unit_price_usd": 1.65,
        "sources": 4,
        "lifecycle": "ACTIVE",
        "intro_year": 2023,
        "alternatives": [],
    },
    "RS485-TRANSCEIVER": {
        "category": "transceiver",
        "unit_price_usd": 1.35,
        "sources": 4,
        "lifecycle": "ACTIVE",
        "intro_year": 2018,
        "alternatives": ["RS485-TRANSCEIVER-LC"],
    },
    "RS485-TRANSCEIVER-LC": {
        "category": "transceiver",
        "unit_price_usd": 1.05,
        "sources": 5,
        "lifecycle": "ACTIVE",
        "intro_year": 2024,
        "alternatives": [],
    },
    "SPI-FLASH-16M": {
        "category": "memory",
        "unit_price_usd": 0.72,
        "sources": 5,
        "lifecycle": "ACTIVE",
        "intro_year": 2020,
        "alternatives": [],
    },
    "OSC-24MHZ": {
        "category": "clock",
        "unit_price_usd": 0.48,
        "sources": 4,
        "lifecycle": "ACTIVE",
        "intro_year": 2021,
        "alternatives": [],
    },
    "TEMP-SENSOR-I2C": {
        "category": "sensor",
        "unit_price_usd": 0.92,
        "sources": 4,
        "lifecycle": "ACTIVE",
        "intro_year": 2021,
        "alternatives": [],
    },
    "LEVEL-SHIFTER-8CH": {
        "category": "logic",
        "unit_price_usd": 0.62,
        "sources": 4,
        "lifecycle": "ACTIVE",
        "intro_year": 2022,
        "alternatives": [],
    },
    "OPAMP-LOWNOISE": {
        "category": "analog",
        "unit_price_usd": 1.40,
        "sources": 3,
        "lifecycle": "ACTIVE",
        "intro_year": 2019,
        "alternatives": [],
    },
    "CONN-USB-C-16P": {
        "category": "connector",
        "unit_price_usd": 0.68,
        "sources": 4,
        "lifecycle": "ACTIVE",
        "intro_year": 2022,
        "alternatives": [],
    },
    "CONN-CAN-4P": {
        "category": "connector",
        "unit_price_usd": 0.54,
        "sources": 3,
        "lifecycle": "ACTIVE",
        "intro_year": 2020,
        "alternatives": [],
    },
    "CONN-RS485-4P": {
        "category": "connector",
        "unit_price_usd": 0.54,
        "sources": 3,
        "lifecycle": "ACTIVE",
        "intro_year": 2020,
        "alternatives": [],
    },
}


HEURISTIC_CATEGORY_PRICES = {
    "capacitor": 0.015,
    "resistor": 0.010,
    "inductor": 0.080,
    "connector": 0.500,
    "ferrite_bead": 0.050,
}


def category_median_price(category: str) -> float:
    prices = [
        item["unit_price_usd"]
        for item in PRICE_DATABASE.values()
        if item.get("category") == category
    ]
    if not prices:
        return HEURISTIC_CATEGORY_PRICES.get(category, 0.25)
    return float(median(prices))
