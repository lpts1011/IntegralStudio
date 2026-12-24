# Integral Studio

One Mac app with two modes, switched at the top left or with ⌘1 and ⌘2:

- **Integral** is [Integral Calculator](https://github.com/lpts1011/Integral-Calculator): one integral at a time, with exact answers, steps, graph and animation.
- **Canvas** is IntegralCanvas: a graphing sheet with functions, equations, sliders and integrals.

Both use the same engines: SymPy, the Rubi rules, FriCAS and Giac. What stands in one mode stays there while you use the other. The app works offline, and everything stays on your computer.

## Start it

Open `Integral Studio.app`. It needs an Apple silicon Mac with macOS 13 or later. It is signed for this computer only, so on another Mac the first start needs right-click → **Open**.

Canvas saves its sheet as you work, in `~/Library/Application Support/Peichi Li/Integral Studio/canvas.json`. What was saved by IntegralCanvas in a browser is not taken over.

## How it is put together

| File | What it does |
|---|---|
| `integral_studio.py` | Starts the window, an engine for Canvas, or the self-test |
| `studio_window.py` | The window: modes, menus, saving |
| `canvas_server.py` | IntegralCanvas's server inside the app |
| `canvas_storage.py` | The file with Canvas's sheet |
| `studio_self_test.py` | Uses both modes without a visible window |

The two programs are not copied into this project. From the source, they are used from `../Integral-Calculator` and `../IntegralCanvas`:

```sh
~/.venvs/integral-calculator/bin/python integral_studio.py
```

## Build and test

```sh
~/.venvs/integral-calculator/bin/python -m unittest discover -s tests
packaging/build_app.sh
"Integral Studio.app/Contents/MacOS/Integral Studio" --self-test /tmp/report.json
```

The build works on copies in `build/sources`, so the two projects are never changed. To bring a new version of either program into the app, build again. `SOURCES.json` in the app says which commits it holds.

## License

[GNU GPL v3](LICENSE), because Integral Calculator is part of the app. IntegralCanvas is under the MIT License. The licences of all parts are in the app under `Contents/Resources/LICENSES`.
