# micro:bit wiring diagrams

A [Claude skill](https://docs.claude.com/en/docs/agents-and-tools/agent-skills/overview) that draws clear, Fritzing-style wiring diagrams (PNG + SVG) for BBC micro:bit circuits on the **Keyestudio Sensor Shield V2 (KS0360)**, with a breadboard, plug-in sensor modules, or both. Made for classroom worksheets that students copy by hand.

![Example: speedometer with 2 IR sensors, a traffic light module and an I2C LCD](docs/example-speedometer.png)

## What it does

- You (or Claude) describe the circuit in a small JSON file; `scripts/draw_wiring.py` draws it, always in the same style.
- The script knows the shield's real pin layout, so the picture and the checks come from one connection list.
- It **checks the circuit** before drawing: shorts, pins used twice, analog reads on non-analog pins, and 5V mistakes (the V1 / V2 jumpers, HC-SR04 echo at 5V).
- It prints a connection table you can paste into a worksheet.
- Labels in English or Greek (`"lang": "el"`).

## Use it with Claude

Add this folder as a skill (Claude app: upload it as a skill; Claude Code: copy it into `~/.claude/skills/microbit-wiring-diagrams`). Then ask things like *"Draw the wiring for a PIR alarm with a buzzer on the micro:bit shield"*. Claude asks whether you want a breadboard and which parts you have, then draws the diagram. `SKILL.md` holds the instructions Claude follows.

## Use the script on its own

```bash
python3 scripts/draw_wiring.py examples/speedometer.json -o speedometer
```

This writes `speedometer.svg` and `speedometer.png`. Needs Python 3; for the PNG it uses `rsvg-convert` if installed, otherwise `cairosvg` (installed automatically).

- File format: [`references/spec.md`](references/spec.md)
- Examples: [`examples/`](examples/) — breadboard (`rgb_led_button.json`), plug-in modules with an I2C display (`plug_in_modules.json`), both with Greek labels (`mixed.json`), and the speedometer above (`speedometer.json`).

## Limits

Drawn for the KS0360 shield and a 30-column breadboard; it is not a Fritzing file. Module pin orders differ between makers, so match the letters printed on your module. Circuits are checked on paper, not on real parts.

## License

[MIT](LICENSE)
