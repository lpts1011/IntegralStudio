# Integral Studio

One Mac app with two modes, switched at the top left or with ⌘1 and ⌘2:

![Canvas mode in three columns: a slider for a, a circle, a line and a cosine; the circle's special points with exact coordinates such as (3√2/2, 3√2/2); and an integral with its exact value, shaded area and steps](docs/images/canvas-mode.png)

- **Integral** is [Integral Calculator](https://github.com/lpts1011/Integral-Calculator): one integral at a time, with exact answers, steps, graph and animation.
- **Canvas** is IntegralCanvas: a graphing sheet with functions, derivatives, equations, slope fields, sliders and integrals. Click a curve for its zeros, turning points and intersections, with exact coordinates where there are any.

**Open in Canvas** and **Open in Integral**, at the top right, take an integral from one mode to the other. ⌘S, ⌘K and the menus act on the mode that is shown.

Both use the same engines: SymPy, the Rubi rules, FriCAS and Giac. What stands in one mode stays there while you use the other. The app works offline, and everything stays on your computer.

![Integral mode: the integral of e^(−x) sin(3x) from 0 to π with its exact result, confirmed by FriCAS, the graph and the worked steps](docs/images/integral-mode.png)

## Download for Apple silicon · macOS 13 or later

[Download Integral Studio v1.3](https://github.com/lpts1011/IntegralStudio/releases/download/v1.3/IntegralStudio-v1.3-macOS-arm64.zip), or see [Releases](https://github.com/lpts1011/IntegralStudio/releases/latest).

Unzip the archive and open `Integral Studio.app`. The build is ad hoc signed and has not been notarized by Apple.

Canvas saves its sheet as you work, in `~/Library/Application Support/Peichi Li/Integral Studio/canvas.json`. What was saved by IntegralCanvas in a browser is not taken over. The last 200 calculations of Integral are kept in `integral-history.json` beside it, until you press **Clear history** in the History window.

## How it is put together

| File | What it does |
|---|---|
| `integral_studio.py` | Starts the window, an engine for Canvas, or the self-test |
| `studio_window.py` | The window: modes, menus, saving |
| `studio_calculator.py` | Integral Calculator's window with a history that is kept, and the exchange with Canvas |
| `canvas_server.py` | IntegralCanvas's server inside the app |
| `canvas_storage.py` | The file with Canvas's sheet |
| `studio_self_test.py` | Uses both modes without a visible window |

For development, Studio reads the sibling checkouts `../Integral-Calculator` and `../IntegralCanvas`. With the release source bundle, use the included snapshots instead:

```sh
export STUDIO_CALCULATOR="$PWD/build/sources/calculator/python"
export STUDIO_CANVAS="$PWD/build/sources/canvas"
~/.venvs/integral-calculator/bin/python integral_studio.py
```

## Build and test

The [complete v1.3 source bundle](https://github.com/lpts1011/IntegralStudio/releases/download/v1.3/IntegralStudio-v1.3-sources.zip) includes the Studio code and the exact Calculator and Canvas build inputs, including the updated integration engine and offline browser assets. Run these commands from the extracted Studio folder with Python 3.14 and the macOS command-line tools installed.

```sh
python3.14 -m venv ~/.venvs/integral-calculator
export PYTHON_BIN="$HOME/.venvs/integral-calculator/bin/python"
"$PYTHON_BIN" -m pip install -r build/sources/calculator/python/requirements-ci.txt pyinstaller==6.21.0
"$PYTHON_BIN" -m pip install --no-deps passagemath-giac==10.8.16
export INTEGRAL_CALCULATOR_FRICAS_RUNTIME="$PWD/build/fricas-runtime"
"$PYTHON_BIN" -m pip install --no-deps --target "$INTEGRAL_CALCULATOR_FRICAS_RUNTIME" passagemath-fricas==10.8.16 passagemath-ecl==10.8.16
export STUDIO_CALCULATOR="$PWD/build/sources/calculator/python"
export STUDIO_CANVAS="$PWD/build/sources/canvas"

~/.venvs/integral-calculator/bin/python -m unittest discover -s tests
STUDIO_USE_SNAPSHOT=1 packaging/build_app.sh
"Integral Studio.app/Contents/MacOS/Integral Studio" --self-test /tmp/studio.json
```

When building from both sibling Git checkouts, omit `STUDIO_USE_SNAPSHOT` to refresh `build/sources` from the working trees. The app records their base commits and local-change flags in `Contents/Resources/SOURCES.json`.

## License

[GNU GPL v3](LICENSE), because Integral Calculator is part of the app. IntegralCanvas is under the MIT License. The licences of all parts are in the app under `Contents/Resources/LICENSES`.
