"use strict";

/* ==========================================
   VISIONPULSE — CINEMATIC 3D ENGINE
========================================== */

const reducedMotion = window.matchMedia(
    "(prefers-reduced-motion: reduce)"
);

const finePointer = window.matchMedia(
    "(pointer: fine)"
);

const stages = [...document.querySelectorAll("[data-lens]")];


/* ==========================================
   BUILD CAMERA LENS
========================================== */

stages.forEach((stage) => {

    const lens = stage.querySelector(".lens-object");

    if (!lens) return;

    lens.replaceChildren();

    const layerCount = 28;
    const depth = 58;

    const fragment = document.createDocumentFragment();

    for (let i = 0; i < layerCount; i++) {

        const layer = document.createElement("div");

        layer.className = "lens-layer";

        const z = -depth + (i / (layerCount - 1)) * depth;

        layer.style.setProperty(
            "--depth",
            `${z}px`
        );

        fragment.appendChild(layer);
    }

    lens.appendChild(fragment);

    const opticalParts = [
        "lens-front",
        "lens-rim",
        "lens-metal",
        "lens-glass",
        "lens-aperture",
        "lens-core",
        "lens-reflection"
    ];

    opticalParts.forEach((className) => {

        const part = document.createElement("div");

        part.className = className;

        lens.appendChild(part);
    });


    /* ======================================
       MOUSE FOLLOWING CAMERA
    ====================================== */

    function moveLens(event) {

        if (
            reducedMotion.matches ||
            !finePointer.matches
        ) {
            return;
        }

        const rect = stage.getBoundingClientRect();

        const x = Math.max(
            0,
            Math.min(
                1,
                (event.clientX - rect.left) / rect.width
            )
        );

        const y = Math.max(
            0,
            Math.min(
                1,
                (event.clientY - rect.top) / rect.height
            )
        );

        const rotationX = -13 + (0.5 - y) * 34;

        const rotationY = -24 + (x - 0.5) * 50;

        lens.style.setProperty(
            "--rx",
            `${rotationX}deg`
        );

        lens.style.setProperty(
            "--ry",
            `${rotationY}deg`
        );
    }

    function resetLens() {

        lens.style.setProperty("--rx", "-13deg");

        lens.style.setProperty("--ry", "-24deg");
    }

    stage.addEventListener(
        "pointermove",
        moveLens
    );

    stage.addEventListener(
        "pointerleave",
        resetLens
    );

    stage.addEventListener(
        "pointercancel",
        resetLens
    );

    reducedMotion.addEventListener(
        "change",
        resetLens
    );
});


/* ==========================================
   INTERACTIVE GLASS CARDS
========================================== */

document.querySelectorAll(".tilt-card").forEach((card) => {

    card.addEventListener("pointermove", (event) => {

        if (
            reducedMotion.matches ||
            !finePointer.matches
        ) {
            return;
        }

        const rect = card.getBoundingClientRect();

        const x = (event.clientX - rect.left) / rect.width;

        const y = (event.clientY - rect.top) / rect.height;

        const rotationX = (0.5 - y) * 10;

        const rotationY = (x - 0.5) * 12;

        card.style.setProperty(
            "--card-rx",
            `${rotationX}deg`
        );

        card.style.setProperty(
            "--card-ry",
            `${rotationY}deg`
        );

        card.style.setProperty(
            "--card-y",
            "-6px"
        );
    });

    function resetCard() {

        card.style.setProperty("--card-rx", "0deg");

        card.style.setProperty("--card-ry", "0deg");

        card.style.setProperty("--card-y", "0px");
    }

    card.addEventListener(
        "pointerleave",
        resetCard
    );

    card.addEventListener(
        "pointercancel",
        resetCard
    );

    reducedMotion.addEventListener(
        "change",
        resetCard
    );
});


/* ==========================================
   SCROLL REVEAL
========================================== */

const revealElements = document.querySelectorAll(".reveal");

if (
    "IntersectionObserver" in window &&
    !reducedMotion.matches
) {

    const observer = new IntersectionObserver(

        (entries) => {

            entries.forEach((entry) => {

                if (entry.isIntersecting) {

                    entry.target.classList.add("visible");

                    observer.unobserve(entry.target);
                }
            });
        },

        {
            threshold: 0.08
        }

    );

    revealElements.forEach((element) => {

        element.classList.add("reveal-ready");

        observer.observe(element);
    });
}


/* ==========================================
   SCROLL CAMERA DEPTH
========================================== */

let scrollQueued = false;

function updateCameraDepth() {

    if (reducedMotion.matches) {

        stages.forEach((stage) => {

            const lens = stage.querySelector(".lens-object");

            if (lens) {
                lens.style.setProperty("--lift", "0px");
            }
        });

        scrollQueued = false;

        return;
    }

    stages.forEach((stage) => {

        const lens = stage.querySelector(".lens-object");

        if (!lens) return;

        const rect = stage.getBoundingClientRect();

        const center = rect.top + rect.height / 2;

        const viewportCenter = window.innerHeight / 2;

        const progress = Math.max(
            -1,
            Math.min(
                1,
                (center - viewportCenter) / window.innerHeight
            )
        );

        const lift = -progress * 18;

        lens.style.setProperty(
            "--lift",
            `${lift}px`
        );
    });

    scrollQueued = false;
}

function queueDepthUpdate() {

    if (!scrollQueued) {

        scrollQueued = true;

        requestAnimationFrame(updateCameraDepth);
    }
}

window.addEventListener(
    "scroll",
    queueDepthUpdate,
    { passive: true }
);

window.addEventListener(
    "resize",
    queueDepthUpdate
);

reducedMotion.addEventListener(
    "change",
    queueDepthUpdate
);

updateCameraDepth();


/* ==========================================
   CONTACT FORM
========================================== */

const contactForm = document.getElementById("contactForm");

if (contactForm) {

    contactForm.addEventListener("submit", (event) => {

        event.preventDefault();

        const status = document.getElementById("formStatus");

        const recipient = contactForm.dataset.email;

        if (
            !recipient ||
            recipient === "team@example.com"
        ) {

            status.textContent =
                "Add your team's email address in contact.html first.";

            return;
        }

        const data = new FormData(contactForm);

        const name = String(data.get("name") || "").trim();

        const email = String(data.get("email") || "").trim();

        const message = String(data.get("message") || "").trim();

        const subject = encodeURIComponent(
            "VisionPulse Project Enquiry"
        );

        const body = encodeURIComponent(
            `Name: ${name}\n` +
            `Email: ${email}\n\n` +
            message
        );

        const mailLink =
            `mailto:${recipient}?subject=${subject}&body=${body}`;

        status.textContent =
            "Opening your email application.";

        window.location.href = mailLink;
    });
}