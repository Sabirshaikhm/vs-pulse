"use strict";

/* ==========================================
   VISIONPULSE CINEMATIC CONTACT ROOM
========================================== */

const officeScene = document.getElementById("officeScene");
const officeSvg = document.getElementById("officeSvg");
const officeColumn = document.querySelector(".office-column");

const stage =
    officeColumn.closest(".contact-stage") || officeColumn;

const cameraHead = document.getElementById("cameraHead");
const lightBeam = document.getElementById("lightBeam");
const lightSpot = document.getElementById("lightSpot");

const seatedWorker = document.getElementById("seatedWorker");
const walkingWorker = document.getElementById("walkingWorker");

const cameraStatus = document.getElementById("cameraStatus");
const animationStatus = document.getElementById("animationStatus");

const contactButtons = document.querySelectorAll(
    ".room-contact-button"
);

const leftArm = document.getElementById("leftArm");
const rightArm = document.getElementById("rightArm");

const leftLeg = document.getElementById("leftLeg");
const rightLeg = document.getElementById("rightLeg");

const workerBody = document.getElementById("workerBody");

const reducedMotion = window.matchMedia(
    "(prefers-reduced-motion: reduce)"
);


/* ==========================================
   ANIMATION STATE
========================================== */

let animationRunning = false;
let emergencyMode = false;
let walkingPhase = 0;


/* ==========================================
   ANIMATION SETTINGS

   All durations are in milliseconds.
========================================== */

const SETTINGS = {

    // Original CCTV scanning speed
    cameraSpeed: 0.00085,

    // Cinematic focus
    zoomDuration: 700,

    // Walking
    leaveDeskDuration: 950,
    walkDuration: 1750,
    returnDuration: 1750,
    sitDuration: 1000,

    // Button interaction
    beforePressDuration: 180,
    armRaiseDuration: 530,
    buttonPressDuration: 520,
    armReturnDuration: 420,

    // Final zoom-out
    redirectDelay: 700

};


/* ==========================================
   CONTACT INFORMATION
========================================== */

const CONTACT = {

    email: "sabirshaikh.2kk7@gmail.com",

    whatsapp: "919326968135"

};


/* ==========================================
   HELPER FUNCTIONS
========================================== */

function delay(milliseconds) {

    return new Promise(resolve => {

        setTimeout(resolve, milliseconds);

    });

}


function easeInOut(value) {

    return value < 0.5

        ? 2 * value * value

        : 1 - Math.pow(-2 * value + 2, 2) / 2;

}


function interpolate(start, end, progress) {

    return start + (end - start) * progress;

}


/* ==========================================
   CINEMATIC DEPTH OF FIELD

   Automatically identifies room objects.

   Camera, flashlight and walking stickman
   remain sharp.
========================================== */

function prepareFocusLayers(parent) {

    const sharpElements = [
        "#cameraHead",
        "#cameraLight",
        "#cameraLed",
        "#lightBeam",
        "#lightSpot"
    ].join(",");

    for (const element of parent.children) {

        if (
            element.matches(
                "defs, style, title, desc, metadata, clipPath, mask, filter"
            )
        ) {
            continue;
        }

        if (element.matches(sharpElements)) {
            continue;
        }

        if (element.querySelector(sharpElements)) {

            prepareFocusLayers(element);

        } else {

            element.classList.add("vp-soft");

        }

    }

}


prepareFocusLayers(officeSvg);


/* ==========================================
   ACTIVATE CINEMATIC FOCUS
========================================== */

function activateFocus(button) {

    stage.classList.add("vp-focus");

    button.classList.add("targeted");

    animationStatus.textContent =
        "The office assistant is preparing your contact link.";

}


/* ==========================================
   REMOVE CINEMATIC FOCUS
========================================== */

function deactivateFocus(button) {

    stage.classList.remove("vp-focus");

    button.classList.remove(
        "targeted",
        "pressed"
    );

}


/* ==========================================
   TRACK THE WALKING STICKMAN

   Converts browser coordinates into
   the CCTV room's SVG coordinates.
========================================== */

function trackWorker() {

    const workerRect =
        walkingWorker.getBoundingClientRect();

    const screenPoint = new DOMPoint(

        workerRect.left + workerRect.width / 2,

        workerRect.top + workerRect.height * .55

    );

    const matrix = officeSvg.getScreenCTM();

    if (!matrix) {

        return {
            x: 300,
            y: 281
        };

    }

    return screenPoint.matrixTransform(
        matrix.inverse()
    );

}


/* ==========================================
   CCTV CAMERA MOVEMENT
========================================== */
/* ==========================================
   VISIONPULSE INTELLIGENT CAMERA SYSTEM
========================================== */

const trackingForm = document.getElementById(
    "roomContactForm"
);

const trackingFields = document.querySelectorAll(
    `
    #roomContactForm input:not([type="hidden"])
    :not([type="submit"]),
    #roomContactForm textarea,
    #roomContactForm select
    `.replace(
        /\)\s+:not/g,
        "):not"
    )
);


/* ==========================================
   CREATE FLASHLIGHT ELEMENTS
========================================== */

const formBeam = document.createElement("div");

formBeam.className = "vp-form-beam";

formBeam.setAttribute("aria-hidden", "true");

document.body.appendChild(formBeam);


const fieldSpotlight = document.createElement("div");

fieldSpotlight.className = "vp-field-spotlight";

fieldSpotlight.setAttribute("aria-hidden", "true");

document.body.appendChild(fieldSpotlight);


/* ==========================================
   CAMERA TRACKING STATE
========================================== */

let activeFormField = null;

let cameraRotation = 0;

let smoothTargetX = 300;

let smoothTargetY = 220;

let smoothFieldX = 0;

let smoothFieldY = 0;

let smoothBeamHeight = 55;

let smoothSpotWidth = 200;

let smoothSpotHeight = 80;

let formLightInitialized = false;

let lastCameraTime = 0;


/* ==========================================
   CAMERA SETTINGS
========================================== */

const CAMERA_SETTINGS = {

    // Higher values make movement faster.

    rotationSpeed: 5,

    trackingSpeed: 6,

    flashlightSpeed: 6,

    spotlightSpeed: 5,

    normalBeamWidth: 68,

    emergencyBeamWidth: 45,

    maximumRotation: 85

};


/* ==========================================
   SMOOTH INTERPOLATION
========================================== */

function smoothValue(current, target, speed, deltaTime) {

    const factor = 1 - Math.exp(
        -speed * deltaTime
    );

    return current + (target - current) * factor;

}


/* ==========================================
   CAMERA ORIGIN ON SCREEN
========================================== */

function getCameraScreenPosition() {

    const matrix = officeSvg.getScreenCTM();

    if (!matrix) return null;

    const point = new DOMPoint(300, 52);

    return point.matrixTransform(matrix);

}


/* ==========================================
   CONVERT SCREEN TO ROOM COORDINATES
========================================== */

function screenToRoom(x, y) {

    const matrix = officeSvg.getScreenCTM();

    if (!matrix) {

        return {
            x: 300,
            y: 220
        };

    }

    return new DOMPoint(x, y)
        .matrixTransform(matrix.inverse());

}


/* ==========================================
   GET SELECTED FORM FIELD POSITION
========================================== */

function getFieldPosition(field) {

    const rect = field.getBoundingClientRect();

    return {

        x: rect.left + rect.width / 2,

        y: rect.top + rect.height / 2,

        width: rect.width,

        height: rect.height,

        left: rect.left,

        right: rect.right,

        top: rect.top,

        bottom: rect.bottom

    };

}


/* ==========================================
   ACTIVATE FIELD LIGHTING
========================================== */

function focusFormField(field) {

    if (animationRunning || emergencyMode) {
        return;
    }

    if (!field) return;


    // Remove previous field lighting.

    trackingFields.forEach(item => {

        item.classList.remove(
            "vp-illuminated"
        );

        if (item.labels) {

            for (const label of item.labels) {

                label.classList.remove(
                    "vp-active-label"
                );

            }

        }

    });


    activeFormField = field;


    // Highlight selected field.

    field.classList.add(
        "vp-illuminated"
    );


    if (field.labels) {

        for (const label of field.labels) {

            label.classList.add(
                "vp-active-label"
            );

        }

    }


    if (reducedMotion.matches) return;


    // Begin tracking.

    officeScene.classList.add(
        "form-tracking"
    );


    cameraStatus.textContent = "FOCUS";


    // Initialize beam at the current CCTV target.

    if (!formLightInitialized) {

        const matrix = officeSvg.getScreenCTM();

        if (matrix) {

            const currentTarget = new DOMPoint(

                smoothTargetX,

                smoothTargetY

            ).matrixTransform(matrix);


            smoothFieldX = currentTarget.x;

            smoothFieldY = currentTarget.y;

        } else {

            const target = getFieldPosition(field);

            smoothFieldX = target.x;

            smoothFieldY = target.y;

        }

        formLightInitialized = true;

    }


    formBeam.classList.add("visible");

    fieldSpotlight.classList.add("visible");

}


/* ==========================================
   REMOVE FIELD LIGHTING
========================================== */

function removeFormFocus() {

    activeFormField = null;

    formLightInitialized = false;


    trackingFields.forEach(field => {

        field.classList.remove(
            "vp-illuminated"
        );


        if (field.labels) {

            for (const label of field.labels) {

                label.classList.remove(
                    "vp-active-label"
                );

            }

        }

    });


    officeScene.classList.remove(
        "form-tracking"
    );


    formBeam.classList.remove("visible");

    fieldSpotlight.classList.remove("visible");


    if (!emergencyMode) {

        cameraStatus.textContent = "REC";

    }

}


/* ==========================================
   DRAW FLASHLIGHT FROM CCTV TO FORM
========================================== */

function updateFormFlashlight(deltaTime) {

    if (!activeFormField) return;


    const camera = getCameraScreenPosition();

    if (!camera) return;


    const field = getFieldPosition(
        activeFormField
    );


    /* Smooth horizontal movement */

    smoothFieldX = smoothValue(

        smoothFieldX,

        field.x,

        CAMERA_SETTINGS.flashlightSpeed,

        deltaTime

    );


    /* Smooth vertical movement */

    smoothFieldY = smoothValue(

        smoothFieldY,

        field.y,

        CAMERA_SETTINGS.flashlightSpeed,

        deltaTime

    );


    /* Dynamic flashlight size */

    const desiredBeamHeight = Math.min(

        135,

        Math.max(45, field.height * .95)

    );


    smoothBeamHeight = smoothValue(

        smoothBeamHeight,

        desiredBeamHeight,

        CAMERA_SETTINGS.spotlightSpeed,

        deltaTime

    );


    smoothSpotWidth = smoothValue(

        smoothSpotWidth,

        field.width * 1.08,

        CAMERA_SETTINGS.spotlightSpeed,

        deltaTime

    );


    smoothSpotHeight = smoothValue(

        smoothSpotHeight,

        field.height + 38,

        CAMERA_SETTINGS.spotlightSpeed,

        deltaTime

    );


    /* Calculate direction */

    const deltaX = smoothFieldX - camera.x;

    const deltaY = smoothFieldY - camera.y;


    const distance = Math.hypot(

        deltaX,

        deltaY

    );


    const angle = Math.atan2(

        deltaY,

        deltaX

    ) * 180 / Math.PI;


    /* Hide long beams when the CCTV is
       outside the visible mobile viewport. */

    const cameraVisible =

        camera.x >= 0 &&

        camera.x <= window.innerWidth &&

        camera.y >= 0 &&

        camera.y <= window.innerHeight;


    formBeam.classList.toggle(

        "visible",

        cameraVisible

    );


    /* Draw the flashlight cone */

    formBeam.style.width = `${distance}px`;

    formBeam.style.height =
        `${smoothBeamHeight}px`;


    formBeam.style.transform = `

        translate3d(

            ${camera.x}px,

            ${camera.y - smoothBeamHeight / 2}px,

            0

        )

        rotate(${angle}deg)

    `;


    /* Draw soft light over the field */

    fieldSpotlight.style.width =
        `${smoothSpotWidth}px`;


    fieldSpotlight.style.height =
        `${smoothSpotHeight}px`;


    fieldSpotlight.style.transform = `

        translate3d(

            ${smoothFieldX - smoothSpotWidth / 2}px,

            ${smoothFieldY - smoothSpotHeight / 2}px,

            0

        )

    `;

}


/* ==========================================
   FORM FIELD EVENT LISTENERS
========================================== */

trackingFields.forEach(field => {

    field.addEventListener("focus", () => {

        focusFormField(field);

    });


    field.addEventListener("blur", () => {

        // Allow keyboard navigation between
        // fields without resetting the light.

        requestAnimationFrame(() => {

            const nextElement =
                document.activeElement;

            const anotherFieldSelected =
                Array.from(trackingFields)
                    .includes(nextElement);


            if (!anotherFieldSelected) {

                removeFormFocus();

            }

        });

    });

});


/* ==========================================
   CONTACT BUTTON PRIORITY
========================================== */

contactButtons.forEach(button => {

    button.addEventListener(

        "click",

        () => {

            removeFormFocus();

        },

        true

    );

});


/* ==========================================
   RESET WHEN FORM IS SUBMITTED
========================================== */

if (trackingForm) {

    trackingForm.addEventListener(

        "submit",

        () => {

            removeFormFocus();

        }

    );

}


/* ==========================================
   MAIN CCTV ANIMATION ENGINE
========================================== */

function animateCamera(time) {

    const deltaTime = lastCameraTime

        ? Math.min(
            (time - lastCameraTime) / 1000,
            .05
        )

        : 1 / 60;


    lastCameraTime = time;


    const speed = SETTINGS.cameraSpeed;


    let targetX;

    let targetY;


    const trackingWorker =
        walkingWorker.classList.contains("active");


    const trackingField =

        activeFormField &&

        !trackingWorker &&

        !emergencyMode &&

        !animationRunning &&

        !reducedMotion.matches;


    /* ======================================
       MODE 1 — REDUCED MOTION
    ====================================== */

    if (reducedMotion.matches) {

        targetX = 300;

        targetY = 220;

    }


    /* ======================================
       MODE 2 — STICKMAN TRACKING
    ====================================== */

    else if (trackingWorker) {

        if (activeFormField) {

            removeFormFocus();

        }

        const workerPosition = trackWorker();

        targetX = workerPosition.x;

        targetY = workerPosition.y;

    }


    /* ======================================
       MODE 3 — FORM FIELD TRACKING
    ====================================== */

    else if (trackingField) {

        updateFormFlashlight(deltaTime);


        const fieldPosition = screenToRoom(

            smoothFieldX,

            smoothFieldY

        );


        targetX = fieldPosition.x;

        targetY = fieldPosition.y;

    }


    /* ======================================
       MODE 4 — NORMAL OFFICE SCANNING
    ====================================== */

    else {

        targetX =

            300 +

            Math.sin(time * speed) * 155;


        targetY =

            210 +

            Math.cos(time * speed * 1.7) * 45;

    }


    /* ======================================
       SMOOTH CCTV TARGET MOVEMENT
    ====================================== */

    const movementSpeed = trackingWorker

        ? 12

        : CAMERA_SETTINGS.trackingSpeed;


    smoothTargetX = smoothValue(

        smoothTargetX,

        targetX,

        movementSpeed,

        deltaTime

    );


    smoothTargetY = smoothValue(

        smoothTargetY,

        targetY,

        movementSpeed,

        deltaTime

    );


    const cameraX = 300;

    const cameraY = 52;


    /* Calculate camera rotation */

    let desiredRotation = Math.atan2(

        cameraX - smoothTargetX,

        smoothTargetY - cameraY

    ) * 180 / Math.PI;


    if (!trackingField) {

        desiredRotation *= .55;

    }


    desiredRotation = Math.max(

        -CAMERA_SETTINGS.maximumRotation,

        Math.min(

            CAMERA_SETTINGS.maximumRotation,

            desiredRotation

        )

    );


    cameraRotation = smoothValue(

        cameraRotation,

        desiredRotation,

        CAMERA_SETTINGS.rotationSpeed,

        deltaTime

    );


    cameraHead.setAttribute(

        "transform",

        `rotate(${cameraRotation} 300 52)`

    );


    /* ======================================
       ORIGINAL ROOM FLASHLIGHT
    ====================================== */

    const beamWidth = emergencyMode

        ? CAMERA_SETTINGS.emergencyBeamWidth

        : CAMERA_SETTINGS.normalBeamWidth;


    if (!trackingField) {

        lightBeam.setAttribute(

            "d",

            `
            M ${cameraX} ${cameraY}

            L ${smoothTargetX - beamWidth}
              ${smoothTargetY}

            Q ${smoothTargetX}
              ${smoothTargetY + 30}

              ${smoothTargetX + beamWidth}
              ${smoothTargetY}

            Z
            `

        );


        lightSpot.setAttribute(
            "cx",
            smoothTargetX
        );


        lightSpot.setAttribute(
            "cy",
            smoothTargetY
        );


        lightSpot.setAttribute(
            "rx",
            beamWidth
        );


        lightSpot.setAttribute(

            "ry",

            emergencyMode ? 15 : 23

        );

    }


    requestAnimationFrame(animateCamera);

}


/* Start camera */

requestAnimationFrame(animateCamera);


requestAnimationFrame(animateCamera);


/* ==========================================
   ACTIVATE EMERGENCY LIGHT
========================================== */

function activateEmergency() {

    emergencyMode = true;

    officeScene.classList.add("alert-mode");

    cameraStatus.textContent = "ALERT";

    animationStatus.textContent =
        "Movement detected outside the office.";

}


/* ==========================================
   RESTORE NORMAL CAMERA LIGHT
========================================== */

function deactivateEmergency() {

    emergencyMode = false;

    officeScene.classList.remove("alert-mode");

    cameraStatus.textContent = "REC";

}


/* ==========================================
   SVG POSITION TO PAGE POSITION
========================================== */

function svgPosition(x, y) {

    const matrix = officeSvg.getScreenCTM();

    const point = officeSvg.createSVGPoint();

    point.x = x;
    point.y = y;

    const screenPoint =
        point.matrixTransform(matrix);

    const columnRect =
        officeColumn.getBoundingClientRect();

    return {

        x: screenPoint.x - columnRect.left,

        y: screenPoint.y - columnRect.top

    };

}


/* ==========================================
   FIND SELECTED BUTTON
========================================== */

function getButtonPosition(button) {

    const arrow = button.querySelector(
        ".room-contact-arrow"
    );

    const arrowRect =
        arrow.getBoundingClientRect();

    const columnRect =
        officeColumn.getBoundingClientRect();

    const workerWidth =
        walkingWorker.offsetWidth;

    const workerHeight =
        walkingWorker.offsetHeight;

    return {

        x:

            arrowRect.left -
            columnRect.left +
            arrowRect.width / 2 -
            workerWidth * .43,

        y:

            arrowRect.top -
            columnRect.top +
            arrowRect.height / 2 +
            workerHeight * .57

    };

}


/* ==========================================
   POSITION WALKING STICKMAN
========================================== */

function positionWorker(position, direction = 1) {

    const width = walkingWorker.offsetWidth;

    const height = walkingWorker.offsetHeight;

    walkingWorker.style.transform = `

        translate3d(

            ${position.x - width / 2}px,

            ${position.y - height}px,

            0

        )

        scaleX(${direction})

    `;

}


/* ==========================================
   NATURAL WALKING ANIMATION
========================================== */

function walkingPose(phase) {

    const swing = Math.sin(phase);

    const opposite = -swing;

    const bounce = Math.abs(
        Math.cos(phase)
    ) * 2;


    workerBody.setAttribute(

        "transform",

        `translate(0 ${-bounce})`

    );


    // Left leg

    leftLeg.setAttribute(

        "d",

        `
        M22 38

        L${22 + swing * 5} 49

        L${22 + swing * 10}
         ${60 - Math.max(0, swing) * 5}
        `

    );


    // Right leg

    rightLeg.setAttribute(

        "d",

        `
        M22 38

        L${22 + opposite * 5} 49

        L${22 + opposite * 10}
         ${60 - Math.max(0, opposite) * 5}
        `

    );


    // Left arm

    leftArm.setAttribute(

        "d",

        `
        M22 22

        L${22 + opposite * 6} 30

        L${22 + opposite * 10} 38
        `

    );


    // Right arm

    rightArm.setAttribute(

        "d",

        `
        M22 22

        L${22 + swing * 6} 30

        L${22 + swing * 10} 38
        `

    );

}


/* ==========================================
   STANDING POSE
========================================== */

function standingPose() {

    workerBody.setAttribute(

        "transform",

        "translate(0 0)"

    );

    leftLeg.setAttribute(

        "d",

        "M22 38L17 60"

    );

    rightLeg.setAttribute(

        "d",

        "M22 38L27 60"

    );

    leftArm.setAttribute(

        "d",

        "M22 22L13 37"

    );

    rightArm.setAttribute(

        "d",

        "M22 22L31 37"

    );

}


/* ==========================================
   SMOOTH WALKING MOVEMENT
========================================== */

function walkTo(start, destination, duration) {

    return new Promise(resolve => {

        const startTime = performance.now();

        const direction = destination.x >= start.x

            ? 1

            : -1;

        const initialPhase = walkingPhase;

        const distance = Math.hypot(

            destination.x - start.x,

            destination.y - start.y

        );


        function frame(time) {

            const elapsed = time - startTime;

            const progress = Math.max(

                0,

                Math.min(elapsed / duration, 1)

            );

            const eased = easeInOut(progress);


            const x = interpolate(

                start.x,

                destination.x,

                eased

            );


            const y = interpolate(

                start.y,

                destination.y,

                eased

            );


            walkingPhase =

                initialPhase +

                eased * distance * .16;


            walkingPose(walkingPhase);


            positionWorker(

                { x, y },

                direction

            );


            if (progress < 1) {

                requestAnimationFrame(frame);

            } else {

                standingPose();

                resolve();

            }

        }


        requestAnimationFrame(frame);

    });

}


/* ==========================================
   SMOOTH HAND MOVEMENT

   The arm gradually extends instead
   of instantly changing position.
========================================== */

function animateHand(button, from, to, duration) {

    return new Promise(resolve => {

        const startTime = performance.now();


        function frame(time) {

            const progress = Math.max(

                0,

                Math.min(

                    (time - startTime) / duration,

                    1

                )

            );


            const eased = easeInOut(progress);


            const movement = interpolate(

                from,

                to,

                eased

            );


            const elbowX = 31 + movement * 2;

            const elbowY = 31 - movement * 10;

            const handX = 31 + movement * 10;

            const handY = 37 - movement * 9;


            rightArm.setAttribute(

                "d",

                `
                M22 22

                Q${elbowX} ${elbowY}

                ${handX} ${handY}
                `

            );


            positionWorker(
                getButtonPosition(button)
            );


            if (progress < 1) {

                requestAnimationFrame(frame);

            } else {

                resolve();

            }

        }

        requestAnimationFrame(frame);

    });

}


/* ==========================================
   CINEMATIC BUTTON PRESS
========================================== */

async function pressContactButton(button) {

    standingPose();


    // Pause after reaching the button.

    await delay(
        SETTINGS.beforePressDuration
    );


    // Slowly raise the hand.

    await animateHand(

        button,

        0,

        1,

        SETTINGS.armRaiseDuration

    );


    // Press the button.

    button.classList.add("pressed");


    await delay(
        SETTINGS.buttonPressDuration
    );


    // Release the button.

    button.classList.remove("pressed");


    // Slowly lower the hand.

    await animateHand(

        button,

        1,

        0,

        SETTINGS.armReturnDuration

    );


    standingPose();

}


/* ==========================================
   COMPLETE CINEMATIC SEQUENCE
========================================== */

async function runContactAnimation(button) {

    if (animationRunning) return;

    animationRunning = true;


    const destinationUrl = button.href;


    try {

        /* STEP 1
           Focus on the selected stickman.
        */

        activateFocus(button);


        seatedWorker.style.visibility = "hidden";

        walkingWorker.classList.add("active");


        standingPose();


        positionWorker(
            svgPosition(300, 281)
        );


        /* STEP 2
           Wait for cinematic zoom.
        */

        await delay(
            SETTINGS.zoomDuration
        );


        // Recalculate coordinates after zoom.

        const desk = svgPosition(300, 281);

        const exit = svgPosition(300, 335);


        positionWorker(desk);


        /* STEP 3
           Slowly leave the workstation.
        */

        await walkTo(

            desk,

            exit,

            SETTINGS.leaveDeskDuration

        );


        /* STEP 4
           CCTV detects movement outside.
        */

        activateEmergency();


        /* STEP 5
           Walk toward selected button.
        */

        const target = getButtonPosition(button);


        await walkTo(

            exit,

            target,

            SETTINGS.walkDuration

        );


        /* STEP 6
           Slowly press the selected button.
        */

        await pressContactButton(button);


        /* STEP 7
           Return to the office.
        */

        await walkTo(

            getButtonPosition(button),

            svgPosition(300, 335),

            SETTINGS.returnDuration

        );


        /* STEP 8
           Restore normal CCTV lighting.
        */

        deactivateEmergency();


        /* STEP 9
           Return to the workstation.
        */

        await walkTo(

            svgPosition(300, 335),

            svgPosition(300, 281),

            SETTINGS.sitDuration

        );


    } catch (error) {

        console.error(

            "Contact animation error:",

            error

        );


    } finally {

        /* STEP 10
           Restore the original room.
        */

        deactivateEmergency();

        deactivateFocus(button);


        walkingWorker.classList.remove(
            "active"
        );


        seatedWorker.style.visibility = "visible";


        animationStatus.textContent =
            "Opening your contact link.";


        /* STEP 11
           Wait for smooth zoom-out.
        */

        await delay(
            SETTINGS.redirectDelay
        );


        animationRunning = false;

    }


    /* STEP 12
       Open the actual contact link.
    */

    window.location.assign(destinationUrl);

}


/* ==========================================
   CONTACT BUTTON EVENTS
========================================== */

contactButtons.forEach(button => {

    // Keep existing button design.
    // Update the actual destination.

    const originalLink =
        button.getAttribute("href") || "";


    if (originalLink.startsWith("mailto:")) {

        button.href = `mailto:${CONTACT.email}`;

    } else if (

        originalLink.includes("wa.me") ||

        originalLink.includes("whatsapp.com") ||

        button.textContent.toLowerCase().includes("whatsapp")

    ) {

        button.href =
            `https://wa.me/${CONTACT.whatsapp}`;

    }


    button.addEventListener("click", event => {

        if (

            event.ctrlKey ||

            event.metaKey ||

            event.shiftKey ||

            event.altKey

        ) {

            return;

        }


        if (reducedMotion.matches) {

            return;

        }


        event.preventDefault();


        if (animationRunning) {

            return;

        }


        runContactAnimation(button);

    });

});


/* ==========================================
   CONTACT FORM
========================================== */

const contactForm = document.getElementById(
    "roomContactForm"
);


if (contactForm) {

    contactForm.addEventListener("submit", event => {

        event.preventDefault();


        const data = new FormData(contactForm);


        const name = data.get("name");

        const email = data.get("email");

        const message = data.get("message");


        const subject = encodeURIComponent(

            data.get("subject") || "VisionPulse enquiry"

        );


        const body = encodeURIComponent(

            `Name: ${name}\n` +

            `Email: ${email}\n\n` +

            `${message}`

        );


        window.location.href =

            `mailto:${CONTACT.email}` +

            `?subject=${subject}` +

            `&body=${body}`;

    });

}