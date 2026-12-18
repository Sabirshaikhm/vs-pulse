"use strict";

/* ==========================================
   VISIONPULSE SOLUTION ANIMATION
========================================== */

const motionPreference = window.matchMedia(
    "(prefers-reduced-motion: reduce)"
);


/* ==========================================
   ANIMATION SETTINGS
========================================== */

const VP_SETTINGS = {

    // Individual letter speed in milliseconds

    letterSpeed: 145,

    // Pause after completing both lines

    glowRestartDelay: 850,

    // Seconds required for one full rotation

    orbitDuration: 32,

    // Small floating movement

    floatingAmount: 5,

    // Card scaling

    minimumScale: .74,

    maximumScale: 1.08,

    // Card visibility

    minimumOpacity: .48,

    maximumOpacity: 1,

    // Background particles

    particleCount: 32

};


/* ==========================================
   HERO LETTER GLOW ANIMATION
========================================== */

const glowLines = document.querySelectorAll(
    ".vp-glow-line"
);

const glowingLetters = [];

let currentLetter = 0;

let previousLetter = null;

let glowTimer = null;


/* Generate gradient colour for each letter */

function getLetterColor(index, total) {

    const start = {

        r: 255,

        g: 240,

        b: 218

    };

    const end = {

        r: 188,

        g: 126,

        b: 87

    };

    const progress = index / Math.max(total - 1, 1);

    const red = Math.round(

        start.r + (end.r - start.r) * progress

    );

    const green = Math.round(

        start.g + (end.g - start.g) * progress

    );

    const blue = Math.round(

        start.b + (end.b - start.b) * progress

    );

    return `rgb(${red}, ${green}, ${blue})`;

}


/* Split heading into individual characters */

glowLines.forEach((line, lineIndex) => {

    const text = line.textContent.trim();

    line.textContent = "";


    Array.from(text).forEach((character, index) => {

        if (character === " ") {

            line.appendChild(
                document.createTextNode("\u00A0")
            );

            return;

        }


        const letter = document.createElement("span");

        letter.className = "vp-letter";

        letter.textContent = character;


        const color = lineIndex === 0

            ? "#f7f6f4"

            : getLetterColor(index, text.length);


        letter.style.setProperty(

            "--letter-color",

            color

        );


        line.appendChild(letter);


        // Animate alphabetic characters only.

        if (/[a-zA-Z]/.test(character)) {

            glowingLetters.push(letter);

        }

    });

});


/* Sequential glow */

function animateLetters() {

    if (

        motionPreference.matches ||

        glowingLetters.length === 0

    ) {

        return;

    }


    // Immediately turn off the previous letter.

    if (previousLetter) {

        previousLetter.classList.remove(
            "is-glowing"
        );

    }


    // Pause after reaching the final letter.

    if (currentLetter >= glowingLetters.length) {

        currentLetter = 0;

        previousLetter = null;

        glowTimer = setTimeout(

            animateLetters,

            VP_SETTINGS.glowRestartDelay

        );

        return;

    }


    const letter = glowingLetters[currentLetter];


    // Only one letter glows at a time.

    letter.classList.add("is-glowing");


    previousLetter = letter;

    currentLetter++;


    glowTimer = setTimeout(

        animateLetters,

        VP_SETTINGS.letterSpeed

    );

}


animateLetters();


/* ==========================================
   FEATURE DATA
========================================== */

const VP_FEATURES = [

    {

        title: "Live CCTV Monitoring",

        category: "MONITOR",

        icon: "video",

        description:
            "Bring camera feeds together in a centralised workspace designed for clear and efficient monitoring. Review footage and observe activity across your monitored spaces.",

        tags: [

            "Camera feeds",

            "Video review",

            "Monitoring"

        ]

    },

    {

        title: "People Detection",

        category: "DETECT",

        icon: "users",

        description:
            "Understand occupancy and movement across monitored rooms. Explore changes in the number of people present throughout a recording.",

        tags: [

            "Occupancy",

            "Counting",

            "People tracking"

        ]

    },

    {

        title: "Activity Recognition",

        category: "ANALYZE",

        icon: "activity",

        description:
            "Explore movement patterns and identify important activity events. Review detected actions through an organised activity timeline.",

        tags: [

            "Motion",

            "Timeline",

            "Activity"

        ]

    },

    {

        title: "AI Room Summaries",

        category: "SUMMARIZE",

        icon: "file-text",

        description:
            "Turn 30–40 minutes of room activity into a concise summary that highlights significant events, movement and changes in occupancy.",

        tags: [

            "AI Reports",

            "Room Insights",

            "Event History"

        ]

    },

    {

        title: "Intelligent Alerts",

        category: "ALERT",

        icon: "bell",

        description:
            "Bring important activity to your attention through notifications. Review detected events and explore their associated timestamps.",

        tags: [

            "Alerts",

            "Events",

            "Notifications"

        ]

    },

    {

        title: "Room Analytics",

        category: "INSIGHTS",

        icon: "chart-column",

        description:
            "Explore trends in occupancy, movement and room activity. Understand how spaces are used through visual reports and activity analysis.",

        tags: [

            "Analytics",

            "Trends",

            "Occupancy"

        ]

    },

    {

        title: "Ask AI",

        category: "ASSIST",

        icon: "sparkles",

        description:
            "Ask questions about recorded activity and explore available insights through a natural language interface.",

        tags: [

            "AI Assistant",

            "Q&A",

            "Insights"

        ]

    }

];


/* ==========================================
   ORBIT REFERENCES
========================================== */

const orbitStage = document.getElementById(
    "orbitStage"
);

const orbitContainer = document.getElementById(
    "orbitCards"
);

const orbitToggle = document.getElementById(
    "orbitToggle"
);

const featureDialog = document.getElementById(
    "featureDialog"
);

const dialogClose = document.getElementById(
    "dialogClose"
);

const particlesContainer = document.getElementById(
    "orbitParticles"
);


/* ==========================================
   ORBIT STATE
========================================== */

const orbitCards = [];

let orbitAngle = 0;

let orbitTime = 0;

let previousTime = performance.now();

let userPaused = motionPreference.matches;

let hoveredCard = null;

let focusedCard = null;

let orbitVisible = true;

let radiusX = 0;

let radiusY = 0;


/* ==========================================
   GENERATE FEATURE CARDS
========================================== */

VP_FEATURES.forEach((feature, index) => {

    const card = document.createElement("button");

    card.type = "button";

    card.className = "vp-orbit-card";


    card.setAttribute(

        "aria-label",

        `Explore ${feature.title}`

    );


    card.innerHTML = `

        <span class="vp-orbit-number">

            ${String(index + 1).padStart(2, "0")}

        </span>

        <span class="vp-orbit-icon">

            <i data-lucide="${feature.icon}"></i>

        </span>

        <span class="vp-orbit-title">

            ${feature.title}

        </span>

        <span class="vp-orbit-category">

            ${feature.category}

        </span>

    `;


    card.addEventListener("pointerenter", event => {

        if (event.pointerType === "mouse") {

            hoveredCard = card;

        }

    });


    card.addEventListener("pointerleave", () => {

        if (hoveredCard === card) {

            hoveredCard = null;

        }

    });


    card.addEventListener("focus", () => {

        if (card.matches(":focus-visible")) {

            focusedCard = card;

        }

    });


    card.addEventListener("blur", () => {

        if (focusedCard === card) {

            focusedCard = null;

        }

    });


    card.addEventListener("click", () => {

        openFeatureDialog(feature, index);

    });


    orbitContainer.appendChild(card);


    orbitCards.push({

        element: card,

        offset:

            (index / VP_FEATURES.length) *

            Math.PI * 2,

        scale: 1

    });

});


/* ==========================================
   LOAD ICONS
========================================== */

function renderIcons() {

    if (window.lucide) {

        window.lucide.createIcons();

    }

}

renderIcons();


/* ==========================================
   RESPONSIVE ORBIT SIZE
========================================== */

function updateOrbitSize() {

    const width = orbitStage.clientWidth;

    const height = orbitStage.clientHeight;

    const cardWidth = orbitCards[0].element.offsetWidth;

    const cardHeight = orbitCards[0].element.offsetHeight;


    radiusX = Math.min(

        width * .385,

        width / 2 - cardWidth * .6 - 8

    );


    radiusY = Math.min(

        height * .325,

        height / 2 - cardHeight * .65 - 10

    );


    if (width <= 700) {

        radiusX = Math.min(

            width * .365,

            width / 2 - cardWidth * .57 - 4

        );


        radiusY = height * .385;

    }

}


updateOrbitSize();


const orbitResizeObserver = new ResizeObserver(

    updateOrbitSize

);

orbitResizeObserver.observe(orbitStage);


/* ==========================================
   DETECT SECTION VISIBILITY
========================================== */

const orbitObserver = new IntersectionObserver(

    entries => {

        orbitVisible = entries[0].isIntersecting;

    },

    {

        threshold: 0

    }

);

orbitObserver.observe(orbitStage);


/* ==========================================
   3D ROTATION ENGINE
========================================== */

function animateOrbit(time) {

    requestAnimationFrame(animateOrbit);


    const delta = Math.min(

        (time - previousTime) / 1000,

        .05

    );


    previousTime = time;


    if (!orbitVisible || document.hidden) {

        return;

    }


    const isPaused =

        userPaused ||

        hoveredCard !== null ||

        focusedCard !== null ||

        featureDialog.open;


    /* Continuous orbital movement */

    if (!isPaused) {

        orbitAngle +=

            delta *

            (Math.PI * 2 / VP_SETTINGS.orbitDuration);


        orbitTime += delta;

    }


    orbitCards.forEach((card, index) => {

        const angle = orbitAngle + card.offset;


        /* Elliptical path */

        const x = Math.cos(angle) * radiusX;

        const y = Math.sin(angle) * radiusY;


        /* Simulated 3D depth */

        const depth = (Math.sin(angle) + 1) / 2;


        let scale =

            VP_SETTINGS.minimumScale +

            depth *

            (

                VP_SETTINGS.maximumScale -

                VP_SETTINGS.minimumScale

            );


        let opacity =

            VP_SETTINGS.minimumOpacity +

            depth *

            (

                VP_SETTINGS.maximumOpacity -

                VP_SETTINGS.minimumOpacity

            );


        /* Gentle floating */

        const float = motionPreference.matches

            ? 0

            : Math.sin(

                orbitTime * 1.4 + index * 1.7

            ) * VP_SETTINGS.floatingAmount;


        /* Perspective tilt */

        const tilt = Math.cos(angle) * -13;


        const selected =

            hoveredCard === card.element ||

            focusedCard === card.element;


        if (selected) {

            scale = Math.min(scale + .12, 1.15);

            opacity = 1;

        }


        /* Smooth hover enlargement */

        card.scale +=

            (scale - card.scale) *

            (1 - Math.exp(-9 * delta));


        /* Position and rotate the card */

        card.element.style.transform = `

            translate(-50%, -50%)

            translate3d(

                ${x}px,

                ${y + float}px,

                0

            )

            perspective(800px)

            rotateY(${selected ? 0 : tilt}deg)

            scale(${card.scale})

        `;


        card.element.style.opacity = opacity;


        /* Cards at the back appear behind the text */

        card.element.style.zIndex = selected

            ? "150"

            : String(Math.round(10 + depth * 80));


        /* Slightly darker distant cards */

        card.element.style.filter = selected

            ? "brightness(1.15)"

            : `brightness(${.76 + depth * .30})`;

    });

}


requestAnimationFrame(animateOrbit);


/* ==========================================
   PAUSE AND PLAY
========================================== */

function updateOrbitButton() {

    orbitToggle.innerHTML = userPaused

        ? '<i data-lucide="play"></i>'

        : '<i data-lucide="pause"></i>';


    orbitToggle.setAttribute(

        "aria-label",

        userPaused

            ? "Play card rotation"

            : "Pause card rotation"

    );


    renderIcons();

}


orbitToggle.addEventListener("click", () => {

    userPaused = !userPaused;

    updateOrbitButton();

});


updateOrbitButton();


/* ==========================================
   FEATURE DETAILS MODAL
========================================== */

function openFeatureDialog(feature, index) {

    document.getElementById("dialogIcon").innerHTML = `

        <i data-lucide="${feature.icon}"></i>

    `;


    document.getElementById("dialogCategory").textContent =

        `${String(index + 1).padStart(2, "0")} / ${feature.category}`;


    document.getElementById("dialogTitle").textContent =

        feature.title;


    document.getElementById(
        "dialogDescription"
    ).textContent = feature.description;


    document.getElementById("dialogTags").innerHTML =

        feature.tags.map(tag => `

            <span>${tag}</span>

        `).join("");


    renderIcons();


    featureDialog.showModal();

}


dialogClose.addEventListener("click", () => {

    featureDialog.close();

});


featureDialog.addEventListener("click", event => {

    if (event.target !== featureDialog) {

        return;

    }


    const rect = featureDialog.getBoundingClientRect();


    const outside =

        event.clientX < rect.left ||

        event.clientX > rect.right ||

        event.clientY < rect.top ||

        event.clientY > rect.bottom;


    if (outside) {

        featureDialog.close();

    }

});


/* ==========================================
   AMBIENT PARTICLES
========================================== */

function generateParticles() {

    for (

        let index = 0;

        index < VP_SETTINGS.particleCount;

        index++

    ) {

        const particle = document.createElement("span");

        particle.className = "vp-orbit-particle";


        particle.style.left =

            `${Math.random() * 100}%`;


        particle.style.top =

            `${Math.random() * 100}%`;


        const size = Math.random() * 2 + .8;


        particle.style.width = `${size}px`;

        particle.style.height = `${size}px`;


        particle.style.setProperty(

            "--duration",

            `${4 + Math.random() * 7}s`

        );


        particle.style.setProperty(

            "--delay",

            `${-Math.random() * 8}s`

        );


        particlesContainer.appendChild(particle);

    }

}


generateParticles();


/* ==========================================
   ACCESSIBILITY
========================================== */

motionPreference.addEventListener("change", () => {

    clearTimeout(glowTimer);


    glowingLetters.forEach(letter => {

        letter.classList.remove("is-glowing");

    });


    currentLetter = 0;

    previousLetter = null;

    userPaused = motionPreference.matches;


    updateOrbitButton();


    if (!motionPreference.matches) {

        animateLetters();

    }

});