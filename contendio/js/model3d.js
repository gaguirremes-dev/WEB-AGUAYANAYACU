/*
 * Yana Yacu - 3D product viewers.
 *
 * Replaces the static product image (kept as poster / fallback) with a <model-viewer> once the stage is near the viewport.
 *  - drag to orbit only: no zoom (wheel / pinch), no pan, no on-screen controls; the page still scrolls normally
 *    (wheel is not captured, touch-action: pan-y).
 *  - model-viewer is loaded lazily, only when a stage is about to be seen. Skipped on Save-Data / 2g connections and when
 *    WebGL is missing; any load error puts the static image back.
 *  - prefers-reduced-motion: no auto-rotation, water paused.
 *  - bottles / bidons hold water with a looping surface-slosh clip ("water"); it speeds up briefly after a drag.
 *  - 20 L box: tapping the box (not dragging) plays the "bag-out" animation; tapping again puts the bag back.
 *
 * Usage: Y3D.mount(stageElement, key)   or   <div class="y-pstage" data-model="caja"> (auto-observed).
 * Models live in contendio/modelos3d/<file>.glb (see MODELS); to replace one, overwrite the GLB (README.md).
 */
(function () {
    'use strict';

    var SRC = document.currentScript && document.currentScript.src;
    var BASE = SRC ? new URL('../', SRC).href : 'contendio/';
    var MODELS = {
        essential: 'bottle-625ml',
        bidon7: 'bidon-7l',
        bidon20: 'bidon-20l',
        lata: 'lata',
        caja: 'caja-20l'
    };
    var conn = navigator.connection || {};
    var DISABLED = !!conn.saveData || /(^|-)2g$/.test(conn.effectiveType || '');
    var RM = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    var HAND = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M9 11V5.5a1.5 1.5 0 0 1 3 0V10m0-1.5a1.5 1.5 0 0 1 3 0V10m0-.5a1.5 1.5 0 0 1 3 0V14a6 6 0 0 1-6 6h-1.2a6 6 0 0 1-4.5-2L4.3 14.2a1.5 1.5 0 0 1 2.3-1.9L9 14.5"/></svg>';
    var UNDO = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M9 14 4 9l5-5M4 9h10a6 6 0 0 1 0 12h-3"/></svg>';

    function webglOk() {
        try { var c = document.createElement('canvas'); return !!(c.getContext('webgl2') || c.getContext('webgl')); } catch (e) { return false; }
    }
    var CAN_3D = !DISABLED && webglOk();

    var libPromise = null;
    function loadLib() {
        if (!libPromise) {
            libPromise = new Promise(function (resolve, reject) {
                if (window.customElements && customElements.get('model-viewer')) return resolve();
                var s = document.createElement('script');
                s.type = 'module';
                s.src = BASE + 'vendor/model-viewer.min.js';
                s.onload = resolve;
                s.onerror = reject;
                document.head.appendChild(s);
            }).then(function () { return customElements.whenDefined('model-viewer'); });
            libPromise.catch(function () { libPromise = null; });
        }
        return libPromise;
    }

    function setupBag(mv, stage) {
        var st = { out: false, p: 0, raf: 0 };
        var cue = document.createElement('button');
        cue.type = 'button';
        cue.className = 'y-cue';
        cue.setAttribute('aria-label', 'Toca la caja');
        cue.innerHTML = HAND;
        stage.appendChild(cue);

        function set(p) { st.p = p; mv.currentTime = Math.min(p, 0.9995); }   // time == duration would wrap to 0
        function go(to) {
            cancelAnimationFrame(st.raf);
            var from = st.p, t0 = performance.now(), dur = RM ? 1 : 1200;
            function tick(now) {
                var x = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - x, 3);
                set(from + (to - from) * e);
                if (x < 1) st.raf = requestAnimationFrame(tick);
            }
            st.raf = requestAnimationFrame(tick);
            st.out = to > 0.5;
            mv.autoRotate = false;
            cue.classList.add('is-used');
            cue.innerHTML = st.out ? UNDO : HAND;
            cue.setAttribute('aria-label', st.out ? 'Guardar la bolsa' : 'Toca la caja');
        }
        function toggle() { go(st.out ? 0 : 1); }

        mv.addEventListener('load', function () {
            if (!mv.availableAnimations || mv.availableAnimations.indexOf('bag-out') < 0) { cue.remove(); return; }
            mv.animationName = 'bag-out';
            mv.pause();
            set(0);
            cue.hidden = false;
        });
        cue.hidden = true;
        cue.addEventListener('click', toggle);

        // tap on the model itself; a drag (orbit) must not trigger it
        var down = null;
        mv.addEventListener('pointerdown', function (e) { down = { x: e.clientX, y: e.clientY, t: performance.now() }; });
        mv.addEventListener('pointerup', function (e) {
            if (!down) return;
            var moved = Math.hypot(e.clientX - down.x, e.clientY - down.y), dt = performance.now() - down.t;
            down = null;
            if (moved > 6 || dt > 600) return;
            var r = mv.getBoundingClientRect();
            if (mv.positionAndNormalFromPoint(e.clientX - r.left, e.clientY - r.top)) toggle();
        });
        mv.addEventListener('pointercancel', function () { down = null; });
        mv.style.cursor = 'pointer';
    }

    // Water inside the bottles: the "water" clip (surface slosh, 4 s loop) plays forever; right after the user drags the model it
    // runs faster for a moment and settles back. Reduced motion: calm, paused water.
    function setupWater(mv) {
        var calm = null, boostUntil = 0, tick = 0;
        mv.addEventListener('load', function () {
            if (!mv.availableAnimations || mv.availableAnimations.indexOf('water') < 0) return;
            mv.animationName = 'water';
            if (RM) { mv.pause(); mv.currentTime = 0; return; }
            mv.timeScale = 1;
            mv.play();
        });
        if (RM) return;
        function settle() {
            var left = boostUntil - performance.now();
            if (left <= 0) { mv.timeScale = 1; tick = 0; return; }
            mv.timeScale = 1 + 2 * Math.min(1, left / 1200);
            tick = setTimeout(settle, 60);
        }
        mv.addEventListener('camera-change', function (e) {
            if (!e.detail || e.detail.source !== 'user-interaction') return;
            boostUntil = performance.now() + 1500;
            if (!tick) settle();
        });
    }

    function mount(stage, key) {
        var file = MODELS[key];
        if (!file || !CAN_3D || !stage || stage.querySelector('model-viewer')) return;
        var token = (stage._y3d = {});
        loadLib().then(function () {
            if (stage._y3d !== token || stage.querySelector('model-viewer') || !stage.isConnected) return;
            var img = stage.querySelector('img');
            var mv = document.createElement('model-viewer');
            mv.className = 'y-3d';
            mv.setAttribute('src', BASE + 'modelos3d/' + file + '.glb');
            if (img && img.alt) mv.setAttribute('alt', img.alt);
            // On phones the home cards sit in a horizontal swipe carousel: a viewer with camera-controls would swallow the swipe and
            // the carousel could not scroll. There the model only auto-rotates (drag-to-orbit stays in the product modal and on desktop).
            var inCarousel = !!stage.closest('.y-pgrid') && window.matchMedia('(max-width: 899px)').matches;
            if (!inCarousel) {
                mv.setAttribute('camera-controls', '');
                mv.setAttribute('touch-action', 'pan-y');
            }
            mv.setAttribute('disable-zoom', '');
            mv.setAttribute('disable-pan', '');
            mv.setAttribute('interaction-prompt', 'none');
            mv.setAttribute('environment-image', 'neutral');
            mv.setAttribute('shadow-intensity', '0.9');
            mv.setAttribute('shadow-softness', '1');
            mv.setAttribute('exposure', '1.05');
            mv.setAttribute('camera-orbit', '28deg 76deg auto');
            mv.setAttribute('min-camera-orbit', 'auto 45deg auto');
            mv.setAttribute('max-camera-orbit', 'auto 100deg auto');
            if (!RM && key !== 'caja') {
                mv.setAttribute('auto-rotate', '');
                mv.setAttribute('auto-rotate-delay', '1800');
                mv.setAttribute('rotation-per-second', '12deg');
            }
            var timer = setTimeout(function () { drop(); }, 25000);   // never leave an invisible viewer over the image
            function drop() { clearTimeout(timer); mv.remove(); stage.classList.remove('is-3d'); var c = stage.querySelector('.y-cue'); if (c) c.remove(); }
            mv.addEventListener('load', function () { clearTimeout(timer); stage.classList.add('is-3d'); });
            mv.addEventListener('error', drop);
            stage.appendChild(mv);
            if (key === 'caja') setupBag(mv, stage);
            else if (key !== 'lata') setupWater(mv);
        }).catch(function () { /* keep the static image */ });
    }

    function unmount(stage) {
        stage._y3d = null;
        var mv = stage.querySelector('model-viewer');
        if (mv) mv.remove();
        var c = stage.querySelector('.y-cue');
        if (c) c.remove();
        stage.classList.remove('is-3d');
    }

    // Cards: mount when near the viewport, free the WebGL context when far away.
    function observe() {
        var stages = document.querySelectorAll('[data-model]');
        if (!stages.length || !CAN_3D || !('IntersectionObserver' in window)) return;
        var io = new IntersectionObserver(function (entries) {
            entries.forEach(function (en) {
                var s = en.target;
                if (en.isIntersecting) { clearTimeout(s._y3dOff); mount(s, s.getAttribute('data-model')); }
                else { clearTimeout(s._y3dOff); s._y3dOff = setTimeout(function () { unmount(s); }, 4000); }
            });
        }, { rootMargin: '300px 0px' });
        stages.forEach(function (s) { io.observe(s); });
    }

    // Mouse drag-to-scroll for the phone-width product carousel (touch scrolls natively; a mouse drag never does, e.g. in device emulators).
    function dragScroll() {
        var grid = document.querySelector('.y-pgrid');
        if (!grid) return;
        var startX = 0, startLeft = 0, active = false, moved = 0;
        var narrow = function () { return window.matchMedia('(max-width: 899px)').matches; };
        grid.addEventListener('pointerdown', function (e) {
            if (e.pointerType !== 'mouse' || e.button !== 0 || !narrow()) return;
            active = true; moved = 0; startX = e.clientX; startLeft = grid.scrollLeft;
        });
        window.addEventListener('pointermove', function (e) {
            if (!active) return;
            var dx = e.clientX - startX;
            moved = Math.max(moved, Math.abs(dx));
            if (moved > 6) { grid.style.scrollSnapType = 'none'; grid.scrollLeft = startLeft - dx; }
        });
        function end() {
            if (!active) return;
            active = false;
            grid.style.scrollSnapType = '';
        }
        window.addEventListener('pointerup', end);
        window.addEventListener('pointercancel', end);
        grid.addEventListener('click', function (e) { if (moved > 6) { e.preventDefault(); e.stopPropagation(); moved = 0; } }, true);
        grid.addEventListener('dragstart', function (e) { e.preventDefault(); });
    }

    window.Y3D = { mount: mount, unmount: unmount, enabled: CAN_3D };
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', observe);
    else observe();
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', dragScroll);
    else dragScroll();
})();
