# Circuit file format

```json
{
  "title": "optional heading",
  "lang": "en",
  "voltage": {"V1": "3V3", "V2": "3V3"},
  "wires": [], "parts": [], "modules": []
}
```
`lang` is `en` or `el` (built-in labels). `voltage` defaults to 3V3 for both. The breadboard appears only if there are `wires` or `parts`.

## Names of places

| Place | Write |
|---|---|
| Signal pin | `P0`-`P16`, `P19`, `P20` |
| Any free ground / supply pin | `GND`, `V` (left side), or add `"side": "R"` to the wire |
| A particular row | `G@8`, `V@9` |
| I2C header | `20@I2C` (SDA), `19@I2C` (SCL), `V2@I2C`, `G@I2C` |
| SPI header | `16@SPI`, `15@SPI`, `14@SPI`, `13@SPI`, `V2@SPI`, `G@SPI` |
| Breadboard hole | `A1`-`J30`. F-J of a column are joined, A-E are joined. J is the top row, nearest the shield |
| Rails | `T+8`, `T-8` (top), `B+8`, `B-8` (bottom). Top and bottom are not joined. No holes at 1, 7, 13, 19, 25 |

Each hole and each shield pin can be used once, as in real life. For more ground or supply, use the rails.

## wires
`{"from": "P0", "to": "J3", "color": "orange", "label": "P0"}`; `color` and `label` are optional. A wire goes from the shield to a hole, or from hole to hole. GND is black and supply red by default. Colours: red, black, orange, green, blue, yellow, purple, white, brown, grey, pink. Keep red and black for power.

## parts (on the breadboard)

| type | pins | also |
|---|---|---|
| `resistor` | `["G3","D3"]` | `"value": "220"`, `"10k"`, `"4.7k"`; colour bands are drawn from it |
| `led` | `{"+": "A10", "-": "A11"}` | `"color"`: red, green, blue, yellow, white, orange |
| `rgb_led` | `{"R": "A3", "-": "B4", "G": "A5", "B": "A6"}` | use `"+"` instead of `"-"` for common anode, wired to V |
| `button` | `["F24","F26","E24","E26"]` | always across the middle gap, two columns apart |
| `potentiometer` | `["G2","G4","G6"]` | outer legs to V and GND, middle to an analog pin |
| `ldr` | `["H5","H8"]` | needs a 10k resistor to GND to read it |
| `buzzer` | `["G15","G18"]` | first pin is + |
| `part` | any list | plain block with your `label`, for chips and anything else |

`label` changes the text next to a part (`""` hides it) and `label_at` moves it to a hole, e.g. `"C23"`; for `led`, `rgb_led`, `ldr` and `part` only `label` works. For several equal resistors, hide all labels but the rightmost one and write `"3 × 220 Ω"` there. Leave 4 columns between LEDs.

## modules (beside the shield)

Three pins, plugged on one shield row:
`{"type": "pir", "name": "PIR sensor", "signal": "P0"}`
Pins are drawn in the order G, V, S; `"labels": ["-","+","S"]` changes the letters printed, in that same order. Add `"analog": true` for a sensor read as analog, so the pin is checked, and `"output": true` for an unlisted module that only receives a signal.

Other pins, left to right as on the module:
`{"type": "oled", "name": "OLED", "pins": [["GND","G@I2C"],["VCC","V2@I2C"],["SCL","19@I2C"],["SDA","20@I2C"]]}`
All its signal pins must be on the same side of the shield (P0-P9 left; P10-P20, I2C and SPI right). `GND` and `V` pick free pins on that side.

Types with their own picture: `led:red` (also green, blue, yellow, white), `traffic_light`, `buzzer`, `button`, `potentiometer`, `light`, `temperature`, `dht`, `pir`, `sound`, `obstacle`, `relay`, `soil`, `ultrasonic`, `servo`, `lcd`, `oled`. Any other type gets a plain board with your name under it.
A traffic light module has 4 pins: `[["GND","GND"],["R","P0"],["Y","P1"],["G","P2"]]`.
