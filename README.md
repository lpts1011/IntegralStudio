# Integral Studio

One Mac app with two modes, switched at the top left or with ⌘1 and ⌘2:

![Canvas mode in the Classic edition, in three columns: a slider for a, a circle, a line and a cosine; the circle's special points with exact coordinates such as (3√2/2, 3√2/2); and an integral with its exact value, shaded area and steps](docs/images/canvas-mode.png)

- **Integral** is [Integral Calculator](https://github.com/lpts1011/Integral-Calculator): one integral at a time, with exact answers, steps, graph and animation.
- **Canvas** is IntegralCanvas: a graphing sheet with functions, equations, sliders and integrals. Click a curve for its zeros, turning points and intersections, with exact coordinates where there are any.

Both use the same engines: SymPy, the Rubi rules, FriCAS and Giac. What stands in one mode stays there while you use the other. The app works offline, and everything stays on your computer.

![Integral mode in the Retro edition: the integral of e^(−x) sin(3x) from 0 to π with its exact result, confirmed by FriCAS, the graph and the worked steps](docs/images/integral-mode.png)

*Canvas mode in the Classic edition, and Integral mode in the Retro edition.*

## Download for Apple silicon · macOS 13 or later

Choose one edition from [Releases](https://github.com/lpts1011/IntegralStudio/releases/latest). Both include Integral and Canvas, with the same four local engines.

| Edition | Appearance | Application |
|---|---|---|
| [Classic](https://github.com/lpts1011/IntegralStudio/releases/download/v1.1/IntegralStudio-Classic-v1.1-macOS-arm64.zip) | Silver controls and a navy mode bar | `Integral Studio.app` |
| [Retro](https://github.com/lpts1011/IntegralStudio/releases/download/v1.1/IntegralStudio-Retro-v1.1-macOS-arm64.zip) | Warm gray controls, inset buttons and a dark blue title plate | `Integral Studio Retro.app` |

Unzip the archive and open the app. The builds are ad hoc signed and have not been notarized by Apple. Quit one edition before opening the other, as they use the same sheet and settings.

Canvas saves its sheet as you work, in `~/Library/Application Support/Peichi Li/Integral Studio/canvas.json`. What was saved by IntegralCanvas in a browser is not taken over.

## How it is put together

| File | What it does |
|---|---|
| `integral_studio.py` | Starts the window, an engine for Canvas, or the self-test |
| `studio_window.py` | The window: modes, menus, saving |
| `canvas_server.py` | IntegralCanvas's server inside the app |
| `canvas_storage.py` | The file with Canvas's sheet |
| `studio_self_test.py` | Uses both modes without a visible window |

For development, Studio reads the sibling checkouts `../Integral-Calculator` and `../IntegralCanvas`. With the release source bundle, use the included snapshots instead:

```sh
export STUDIO_CALCULATOR="$PWD/build/sources/calculator/python"
export STUDIO_CANVAS="$PWD/build/sources/canvas"
~/.venvs/integral-calculator/bin/python integral_studio.py
STUDIO_EDITION=Retro ~/.venvs/integral-calculator/bin/python integral_studio.py
```

## Build and test

The [complete v1.1 source bundle](https://github.com/lpts1011/IntegralStudio/releases/download/v1.1/IntegralStudio-v1.1-sources.zip) includes the Studio code and the exact Calculator and Canvas build inputs, including the updated integration engine and offline browser assets. Run these commands from the extracted Studio folder with Python 3.14 and the macOS command-line tools installed.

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
"Integral Studio.app/Contents/MacOS/Integral Studio" --self-test /tmp/classic.json
"Integral Studio Retro.app/Contents/MacOS/Integral Studio" --self-test /tmp/retro.json
```

When building from both sibling Git checkouts, omit `STUDIO_USE_SNAPSHOT` to refresh `build/sources` from the working trees. The app records their base commits and local-change flags in `Contents/Resources/SOURCES.json`.

## License

[GNU GPL v3](LICENSE), because Integral Calculator is part of the app. IntegralCanvas is under the MIT License. The licences of all parts are in the app under `Contents/Resources/LICENSES`.
