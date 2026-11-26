# Hero smoke (WebGL fluid mist) — parked idea

Not used in the site; kept for reuse in another project. NOT deployed (lives in `_fuentes/`).

`hero-smoke.js` (~20 KB) renders a blue/white fluid-simulation mist on a `<canvas>` injected into a `.hero-board` element, driven by programmatic emitters (mist behind products, denser mist at a waterfall base, ribbons flowing across a river). Based on Pavel Dobryakov's WebGL-Fluid-Simulation (MIT, licence header kept in the file).

To reuse: adapt the mount lookup (`#inicio` > `.hero-board`) and the emitter coordinates in the `CFG` block; add CSS for `canvas.hero-smoke` (absolute, inset 0, pointer-events none, opacity transition via the `.on` class) and load the script on idle after `load` only for viewport >= 1024px, no `prefers-reduced-motion`, no `saveData`. Add `?smoke=force` to the URL to skip the performance self-check when testing on software rendering.
