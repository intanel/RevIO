const revioLogos = document.querySelectorAll(".logo-3d");
const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

if (!reduceMotion) {
    revioLogos.forEach((logo) => {
        const resetTilt = () => {
            logo.style.setProperty("--tilt-x", "4deg");
            logo.style.setProperty("--tilt-y", "-7deg");
        };

        logo.addEventListener("pointermove", (event) => {
            const bounds = logo.getBoundingClientRect();
            if (!bounds.width || !bounds.height) return;

            const horizontal = (event.clientX - bounds.left) / bounds.width - 0.5;
            const vertical = (event.clientY - bounds.top) / bounds.height - 0.5;
            const x = Math.max(-0.5, Math.min(0.5, horizontal));
            const y = Math.max(-0.5, Math.min(0.5, vertical));

            logo.style.setProperty("--tilt-x", `${4 - y * 18}deg`);
            logo.style.setProperty("--tilt-y", `${-7 + x * 22}deg`);
        });

        logo.addEventListener("pointerleave", resetTilt);
        logo.addEventListener("pointercancel", resetTilt);
    });
}
