# Jumper Pulse Oximeter for Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2024.6%2B-blue.svg)](https://www.home-assistant.io/)

A local Bluetooth Low Energy (BLE) Home Assistant custom integration for **Jumper Medical** fingertip pulse oximeters (such as the JPD-500G / JPD-500F series and OEM equivalents advertising service `cdeacb80-5235-4c07-8846-93a37ee6b86d`).

Works natively with Home Assistant's Bluetooth stack as well as **ESPHome Bluetooth Proxies**.

---

## Features

* **Automatic Discovery:** Automatically detected when powered on within range of Home Assistant or an ESPHome Bluetooth proxy.
* **Real-Time Sensors:**
  * **SpO2 (%)** — Blood oxygen saturation (`1–100%`)
  * **Pulse Rate (bpm)** — Heart rate (`1–249 bpm`)
  * **Perfusion Index (%)** — Pulse strength (`0.1–25.4%`)
* **Auto-Reconnect & Clean State:** Automatically connects when you put the oximeter on your finger and clears stale sensor values (`Unknown`) when the device powers off.

---

## Installation

### Option 1: HACS (Custom Repository)

1. Open **HACS** in Home Assistant.
2. Click the **three-dot menu (`⋮`)** in the top-right corner and select **Custom repositories**.
3. Paste the URL of this repository, select **Integration** as the category, and click **Add**.
4. Find **Jumper Pulse Oximeter** in HACS and click **Download**.
5. **Restart Home Assistant**.

### Option 2: Manual Installation

1. Copy the `custom_components/jumper_oximeter` folder into your Home Assistant `/config/custom_components/` directory.
2. **Restart Home Assistant**.

---

## Setup

1. Turn on your Jumper pulse oximeter and place your finger inside so it begins broadcasting.
2. Go to **Settings → Devices & Services**.
3. If discovered automatically, click **Configure** on the **Jumper Pulse Oximeter** card.
4. Otherwise, click **+ Add Integration**, search for **Jumper Pulse Oximeter**, and select your device or enter its Bluetooth MAC address.

---

## Reverse-Engineered BLE Protocol

The oximeter exposes a proprietary GATT service (`cdeacb80-5235-4c07-8846-93a37ee6b86d`) with a Notify characteristic (`cdeacb81-5235-4c07-8846-93a37ee6b86d`) that streams two packet types:

### Vitals Packet (`0x81` — 4 bytes, ~1 Hz)

| Byte | Description | Formula / Values |
| :--- | :--- | :--- |
| `0` | Packet Header | `0x81` (Vitals) |
| `1` | Pulse Rate (BPM) | Unsigned integer (`1–249`; `0xFF` = invalid) |
| `2` | SpO2 (%) | Unsigned integer (`1–100`; `0x7F`/`0xFF` = invalid) |
| `3` | Perfusion Index (%) | `raw_byte / 10.0` (`0.1–25.4%`; `0xFF` = invalid) |

### Waveform Packet (`0x80` — 11 bytes, ~5 Hz)

* Byte `0`: `0x80` (Plethysmograph waveform header)
* Bytes `1–10`: 10 sequential PPG waveform samples (currently ignored by this integration to avoid database bloat)

---

## Disclaimer

This integration is intended for general wellness tracking and smart-home automation only. Do not rely on it for medical diagnosis, clinical monitoring, or critical health alerts.

---
*This is for informational purposes only. For medical advice or diagnosis, consult a professional. AI responses may include mistakes.*
