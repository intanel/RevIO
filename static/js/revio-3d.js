import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";

const stage = document.getElementById("revio3dStage");

function hasWebGLSupport() {
    try {
        const probe = document.createElement("canvas");
        return Boolean(
            window.WebGLRenderingContext &&
            (probe.getContext("webgl2") || probe.getContext("webgl") || probe.getContext("experimental-webgl"))
        );
    } catch {
        return false;
    }
}

function initRevio3DLogo(container) {
    const modelUrl = container.dataset.modelUrl;
    const fallbackImg = container.querySelector(".hero-fallback-png");
    if (!modelUrl || !hasWebGLSupport()) return;

    container.querySelectorAll("canvas").forEach((node) => node.remove());

    const width = container.clientWidth || 220;
    const height = container.clientHeight || 220;

    let renderer;
    try {
        renderer = new THREE.WebGLRenderer({
            antialias: true,
            alpha: true,
            powerPreference: "high-performance",
        });
    } catch {
        return;
    }

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(width, height, false);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.15;

    const canvas = renderer.domElement;
    canvas.className = "revio-3d-canvas";
    canvas.setAttribute("aria-hidden", "true");
    canvas.style.opacity = "0";

    const scene = new THREE.Scene();
    const bgHex = container.dataset.bgColor || "#EEF4FD";
    scene.background = new THREE.Color(bgHex);
    const camera = new THREE.PerspectiveCamera(32, width / height, 0.1, 50);
    camera.position.set(0, 0.08, 4.5);
    camera.lookAt(0, 0, 0);

    const pmremGenerator = new THREE.PMREMGenerator(renderer);
    const envTarget = pmremGenerator.fromScene(new RoomEnvironment(), 0.04);
    scene.environment = envTarget.texture;
    scene.environmentIntensity = 1.05;

    const ambientLight = new THREE.AmbientLight(0xdce8ff, 1.35);
    scene.add(ambientLight);

    const keyLight = new THREE.DirectionalLight(0xffffff, 2.2);
    keyLight.position.set(3.5, 4.8, 4.5);
    scene.add(keyLight);

    const rimLight = new THREE.DirectionalLight(0x6ba1ff, 1.4);
    rimLight.position.set(-3.5, 2.4, -2.5);
    scene.add(rimLight);

    const fillLight = new THREE.DirectionalLight(0xeef4ff, 0.95);
    fillLight.position.set(0, -1.5, 4.0);
    scene.add(fillLight);

    const pivot = new THREE.Group();
    const baseTiltX = 0.12;
    const baseTiltY = -0.36;
    pivot.rotation.set(baseTiltX, baseTiltY, 0);
    scene.add(pivot);

    let animFrameId = 0;
    let isDisposed = false;
    let isHovered = false;
    let targetMouseX = 0;
    let targetMouseY = 0;
    let smoothMouseX = 0;
    let smoothMouseY = 0;
    let smoothScale = 1.0;
    let elapsed = 0;
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    const resizeRenderer = () => {
        if (isDisposed) return;
        const w = container.clientWidth || 148;
        const h = container.clientHeight || 148;
        if (w <= 0 || h <= 0) return;
        camera.aspect = w / h;
        camera.updateProjectionMatrix();
        renderer.setSize(w, h, false);
    };

    const resizeObserver = "ResizeObserver" in window
        ? new ResizeObserver(resizeRenderer)
        : null;
    resizeObserver?.observe(container);
    window.addEventListener("resize", resizeRenderer);

    const onPointerMove = (event) => {
        const rect = container.getBoundingClientRect();
        if (!rect.width || !rect.height) return;
        const nx = (event.clientX - rect.left) / rect.width - 0.5;
        const ny = (event.clientY - rect.top) / rect.height - 0.5;
        targetMouseX = Math.max(-0.5, Math.min(0.5, nx)) * 0.75;
        targetMouseY = Math.max(-0.5, Math.min(0.5, ny)) * 0.55;
    };

    const onPointerEnter = () => {
        isHovered = true;
    };

    const onPointerLeave = () => {
        isHovered = false;
        targetMouseX = 0;
        targetMouseY = 0;
    };

    container.addEventListener("pointermove", onPointerMove);
    container.addEventListener("pointerenter", onPointerEnter);
    container.addEventListener("pointerleave", onPointerLeave);

    let lastTime = performance.now();
    const animate = (now) => {
        if (isDisposed) return;
        const delta = Math.min(0.05, (now - lastTime) / 1000);
        lastTime = now;

        if (!reduceMotion) {
            elapsed += delta;
        }

        const swayY = reduceMotion ? 0 : Math.sin(elapsed * 0.85) * 0.46;
        const swayX = reduceMotion ? 0 : Math.cos(elapsed * 0.65) * 0.12;
        const floatY = reduceMotion ? 0 : Math.sin(elapsed * 1.2) * 0.06;

        smoothMouseX += (targetMouseX - smoothMouseX) * 0.08;
        smoothMouseY += (targetMouseY - smoothMouseY) * 0.08;
        const targetScale = isHovered && !reduceMotion ? 1.05 : 1.0;
        smoothScale += (targetScale - smoothScale) * 0.09;

        pivot.position.y = floatY;
        pivot.rotation.y = baseTiltY + swayY + smoothMouseX;
        pivot.rotation.x = baseTiltX + swayX + smoothMouseY;
        pivot.scale.setScalar(smoothScale);

        renderer.render(scene, camera);
        animFrameId = requestAnimationFrame(animate);
    };

    const disposeAll = () => {
        if (isDisposed) return;
        isDisposed = true;
        cancelAnimationFrame(animFrameId);
        resizeObserver?.disconnect();
        window.removeEventListener("resize", resizeRenderer);
        container.removeEventListener("pointermove", onPointerMove);
        container.removeEventListener("pointerenter", onPointerEnter);
        container.removeEventListener("pointerleave", onPointerLeave);
        envTarget.dispose();
        pmremGenerator.dispose();
        renderer.dispose();
        canvas.remove();
    };
    window.addEventListener("pagehide", disposeAll, { once: true });

    const loader = new GLTFLoader();
    loader.load(
        modelUrl,
        (gltf) => {
            if (isDisposed) return;
            const model = gltf.scene;

            model.traverse((node) => {
                if (!node.isMesh || !node.material) return;
                const mat = node.material;
                const name = mat.name || "";

                if (name.includes("Cyan_Back")) {
                    mat.color.set("#2B5AA8");
                    mat.metalness = 0.08;
                    mat.roughness = 0.24;
                    if ("transmission" in mat) mat.transmission = 0.26;
                    mat.opacity = 0.8;
                } else if (name.includes("Navy_Dark")) {
                    mat.color.set("#1A356B");
                    mat.metalness = 0.12;
                    mat.roughness = 0.28;
                } else if (name.includes("Navy_Glass")) {
                    mat.color.set("#22488A");
                    mat.metalness = 0.08;
                    mat.roughness = 0.2;
                    if ("transmission" in mat) mat.transmission = 0.2;
                    mat.opacity = 0.86;
                } else if (name.includes("Fold_Blue") || name.includes("Handle") || name.includes("Lens")) {
                    mat.color.set(name.includes("Lens") ? "#5B8EE8" : "#477BDB");
                    mat.metalness = 0.1;
                    mat.roughness = 0.2;
                    if (name.includes("Lens") && "transmission" in mat) {
                        mat.transmission = 0.55;
                        mat.opacity = 0.65;
                    }
                } else if (name.includes("Line_Light") || name.includes("Glass_Frame")) {
                    mat.color.set("#DCEBFF");
                    mat.metalness = 0.1;
                    mat.roughness = 0.18;
                }
                mat.needsUpdate = true;
            });

            model.updateMatrixWorld(true);

            const box = new THREE.Box3().setFromObject(model);
            const size = box.getSize(new THREE.Vector3());
            const center = box.getCenter(new THREE.Vector3());
            const maxAxis = Math.max(size.x, size.y, size.z) || 1;
            const targetSize = 1.84;
            const uniformScale = targetSize / maxAxis;

            const wrapper = new THREE.Group();
            model.position.sub(center);
            wrapper.add(model);
            wrapper.scale.setScalar(uniformScale);
            pivot.add(wrapper);

            container.appendChild(canvas);
            renderer.render(scene, camera);
            requestAnimationFrame(() => {
                canvas.style.opacity = "1";
                if (fallbackImg) fallbackImg.classList.add("is-hidden");
            });
            animFrameId = requestAnimationFrame(animate);
        },
        undefined,
        () => {

            disposeAll();
        }
    );
}

if (stage) {
    initRevio3DLogo(stage);
}
