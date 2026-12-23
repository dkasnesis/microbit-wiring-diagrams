---
name: microbit-wiring-diagrams
description: Draws Fritzing-style wiring diagrams (PNG + SVG) for micro:bit circuits on the Keyestudio Sensor Shield V2 (KS0360), with a breadboard, plug-in sensor modules, or both, and checks the circuit for shorts and 5V mistakes. Use whenever the user wants a wiring picture, breadboard drawing, connection diagram or worksheet image for a micro:bit project, describes or photographs a micro:bit circuit, or asks how to connect a sensor, LED, button, servo or display to the micro:bit, even without the word "diagram" (also in Greek - συνδεσμολογία, κύκλωμα, σχέδιο σύνδεσης).
---

# micro:bit wiring diagrams

The user teaches with a micro:bit in a Keyestudio Sensor Shield V2 and needs clear pictures that students can copy by hand. You describe the circuit in a small JSON file; `scripts/draw_wiring.py` draws it, always in the same style, and checks it. Don't draw the picture by hand: the script holds the shield's real pin layout and works from one connection list, so the drawing and the checks agree.

## Steps

1. **Ask before drawing.** The user wants to be asked these, because the same project can be built with or without a breadboard and only they know what is in their kit. Ask in their language, all together in one go (use the question card, `AskUserQuestion`, if it is available), then wait for the answer:
   - **Do you want to use a breadboard?** Yes / No, only modules that plug into the shield / Both.
   - **Which parts do you need on the breadboard?** Let them pick several: LEDs (how many, which colours), RGB LED, button, potentiometer, light sensor (LDR), buzzer, or anything else they type. Say they can skip this one if they don't want a breadboard.
   - **Which plug-in modules do you need?** Let them pick several: for example PIR, LED module, buzzer module, servo, ultrasonic, LCD/OLED, or anything else they type. Say they can skip this one if they only use the breadboard.

   A question card holds only a few options, so list the ones that fit the project and let them type the rest. Leave out any question the user has already answered in the message or a photo. If they named the parts but not a breadboard, ask only about the breadboard. If they said everything, or told you to choose, go straight on. Don't ask about pins, resistors or wire colours: choose those yourself and add the resistors each part needs. If an answer is missing something small, such as LED colours, pick a sensible default and say which.
2. **Choose the kind of drawing** from the answers.
   - Module with G/V/S pins (most Keyestudio sensors): put it in `modules`. It plugs straight into a shield row, no breadboard.
   - Bare parts (LED, resistor, button, potentiometer, LDR, buzzer): put them on the breadboard with `wires` and `parts`.
   - Both can be in one drawing.
3. **Write the JSON.** Read `references/spec.md` for the format. Start from the closest file in `examples/`: `rgb_led_button.json` (breadboard), `plug_in_modules.json` (modules and an I2C display), `mixed.json` (both, labels in Greek).
4. **Draw it:** `python3 scripts/draw_wiring.py circuit.json -o output_name`
   - `ERROR` means the circuit is unsafe or impossible, and nothing is drawn. Fix the JSON, never the check.
   - `WARNING` means it was drawn. Fix it, or tell the user if it's a real limit of the circuit.
5. **Look at the PNG** before sending it. Check that no label covers something important (move it with `label_at`, or hide it with `"label": ""`), wires are easy to follow, and it matches what was asked. The script can't tell whether the circuit does what the user wanted, so trace each part once yourself.
6. **Send the PNG and the SVG**, with a short connection table from the script's output and anything the students must watch for.

## Choosing pins

- P0, P1 and P2 are the best choice: digital and analog, with nothing else on them. For more digital pins use P8, P13, P14, P15, P16.
- P3, P4, P6, P7, P9, P10 share the LED screen. P5 and P11 are buttons A and B. P19 and P20 are for I2C displays and sensors.
- Analog reading (potentiometer, LDR, soil, LM35) works only on P0, P1, P2, P3, P4, P10.
- P0 is also the default music pin, and on a V2 board the built-in speaker plays too.
- With something on the I2C header, prefer P8, P13 or P14 over P15 and P16, whose cables run across that header.

## Voltage

Rows 0-9 are powered by V1 and rows 10-20 by V2. Each has its own 3V3/5V jumper on the shield. Keep both on 3V3 unless a part really needs 5V, because micro:bit pins can be damaged by 5V. For a servo or other 5V part, put it on a right-hand pin, set only V2 to 5V, and keep sensors on the left at 3V3.

When V1 or V2 is 5V, tell the user to power the shield from its own USB port (5V) or DC jack (7-9V). An HC-SR04 at 5V sends 5V back on Echo, so recommend a 3.3V version or a voltage divider.

## Laying out the breadboard

- Bring shield wires in at row J, resistors across the middle gap (`G` to `D`), LEDs at the bottom in rows A/B so they hang below the board.
- Give left-side wires columns in pin order (P0 leftmost), then GND, then V. That avoids crossings. Columns 1-9 give straight wires.
- Put things on right-side pins (P10-P20) toward columns 20-30.
- Every LED needs its own resistor (220 Ω is a safe default). A button to V needs a 10k resistor from the pin to GND, unless the program turns on the internal pull-up or pull-down.
- Rails have no hole at columns 1, 7, 13, 19, 25.

## Limits

This is drawn for the KS0360 shield and a 30-column breadboard. For another shield or for a real Fritzing file, say so instead of passing this off as it. Module pin orders differ between makers, so ask the user to match the letters printed on their module, and say that the circuit was checked on paper, not on real parts.

Answer in the user's language. For Greek worksheets set `"lang": "el"` and write names and titles in Greek.