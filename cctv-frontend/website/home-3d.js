import * as THREE from
    "https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.js";


/* ==========================================
   HTML REFERENCES
========================================== */

const canvas = document.getElementById("cameraCanvas");

const container = document.getElementById(
    "camera-container"
);

const sections = [
    ...document.querySelectorAll(".story-section")
];

const contents = [
    ...document.querySelectorAll(".story-content")
];

const scrollFill = document.getElementById("scrollFill");

const sectionCounter = document.getElementById(
    "currentSection"
);

const scrollHint = document.getElementById("scrollHint");

const reducedMotion = window.matchMedia(
    "(prefers-reduced-motion: reduce)"
);


/* ==========================================
   THREE JS SETUP
========================================== */

const scene = new THREE.Scene();

const camera = new THREE.PerspectiveCamera(

    35,

    container.clientWidth / container.clientHeight,

    .1,

    100

);

camera.position.set(0, .22, 8);

camera.lookAt(0, 0, 0);


const renderer = new THREE.WebGLRenderer({

    canvas,

    alpha: true,

    antialias: true,

    powerPreference: "high-performance"

});

renderer.setClearColor(0x000000, 0);

renderer.setPixelRatio(
    Math.min(window.devicePixelRatio, 2)
);

renderer.setSize(

    container.clientWidth,

    container.clientHeight,

    false

);

renderer.outputColorSpace = THREE.SRGBColorSpace;

renderer.toneMapping = THREE.ACESFilmicToneMapping;

renderer.toneMappingExposure = 1.25;


/* ==========================================
   MATERIALS
========================================== */

const blackMetal = new THREE.MeshStandardMaterial({

    color: 0x19191b,

    metalness: .72,

    roughness: .32

});


const matteBlack = new THREE.MeshStandardMaterial({

    color: 0x111113,

    metalness: .35,

    roughness: .58

});


const darkSteel = new THREE.MeshStandardMaterial({

    color: 0x373639,

    metalness: .82,

    roughness: .27

});


const champagne = new THREE.MeshStandardMaterial({

    color: 0xcd9f79,

    metalness: .85,

    roughness: .25

});


const silver = new THREE.MeshStandardMaterial({

    color: 0xaaaaaa,

    metalness: .9,

    roughness: .28

});


const housing = new THREE.MeshStandardMaterial({

    color: 0x454344,

    metalness: .65,

    roughness: .33

});


/* ==========================================
   STUDIO LIGHTING
========================================== */

const ambient = new THREE.HemisphereLight(

    0xfff4e8,

    0x352c29,

    1.5

);

scene.add(ambient);


const mainLight = new THREE.DirectionalLight(

    0xffe2c2,

    3.4

);

mainLight.position.set(-4, 5, 4);

scene.add(mainLight);


const edgeLight = new THREE.DirectionalLight(

    0xffffff,

    2.4

);

edgeLight.position.set(4, 2, -3);

scene.add(edgeLight);


const warmLight = new THREE.PointLight(

    0xffa566,

    12,

    12

);

warmLight.position.set(-3, 1, 3);

scene.add(warmLight);


const frontLight = new THREE.PointLight(

    0xfff0dc,

    5,

    10

);

frontLight.position.set(2, 2, 4);

scene.add(frontLight);


/* ==========================================
   CAMERA MODEL GROUPS
========================================== */

const model = new THREE.Group();

scene.add(model);


const head = new THREE.Group();

model.add(head);

head.position.y = .36;


const base = new THREE.Group();

model.add(base);


/* ==========================================
   GEOMETRY HELPERS
========================================== */

function addCylinder(

    parent,

    radiusTop,

    radiusBottom,

    depth,

    material,

    x,

    y,

    z,

    horizontal = false

) {

    const geometry = new THREE.CylinderGeometry(

        radiusTop,

        radiusBottom,

        depth,

        96

    );

    const mesh = new THREE.Mesh(
        geometry,
        material
    );

    mesh.position.set(x, y, z);

    if (horizontal) {

        mesh.rotation.x = Math.PI / 2;

    }

    parent.add(mesh);

    return mesh;

}


function addRing(

    parent,

    radius,

    thickness,

    material,

    z

) {

    const geometry = new THREE.TorusGeometry(

        radius,

        thickness,

        16,

        120

    );

    const mesh = new THREE.Mesh(

        geometry,

        material

    );

    mesh.position.z = z;

    parent.add(mesh);

    return mesh;

}


function addSphere(

    parent,

    radius,

    material,

    x,

    y,

    z

) {

    const geometry = new THREE.SphereGeometry(

        radius,

        48,

        32

    );

    const mesh = new THREE.Mesh(

        geometry,

        material

    );

    mesh.position.set(x, y, z);

    parent.add(mesh);

    return mesh;

}


/* ==========================================
   CAMERA BODY
========================================== */

addCylinder(

    head,

    .94,

    .94,

    1.65,

    housing,

    0,

    0,

    -.18,

    true

);


const rearCap = addSphere(

    head,

    .94,

    blackMetal,

    0,

    0,

    -.985

);

rearCap.scale.z = .36;


/* Rear edge */

addRing(

    head,

    .94,

    .025,

    darkSteel,

    -.84

);


/* Front housing */

addCylinder(

    head,

    .99,

    .97,

    .24,

    blackMetal,

    0,

    0,

    .65,

    true

);


/* Metallic gold trim */

addRing(

    head,

    .972,

    .018,

    champagne,

    .76

);


/* ==========================================
   LENS BODY
========================================== */

addCylinder(

    head,

    .86,

    .86,

    .35,

    matteBlack,

    0,

    0,

    .88,

    true

);


addRing(head, .85, .045, darkSteel, 1.045);

addRing(head, .79, .018, champagne, 1.073);

addRing(head, .745, .036, blackMetal, 1.082);

addRing(head, .68, .015, silver, 1.088);

addRing(head, .625, .035, matteBlack, 1.095);


/* ==========================================
   FOCUS GRIP DETAILS
========================================== */

const gripGeometry = new THREE.BoxGeometry(

    .018,

    .035,

    .19

);

const gripCount = 110;


for (let i = 0; i < gripCount; i++) {

    const angle = i / gripCount * Math.PI * 2;

    const grip = new THREE.Mesh(

        gripGeometry,

        darkSteel

    );

    grip.position.set(

        Math.cos(angle) * .86,

        Math.sin(angle) * .86,

        .91

    );

    grip.rotation.z = angle;

    head.add(grip);

}


/* ==========================================
   INFRARED SENSOR RING
========================================== */

const sensorMaterial = new THREE.MeshStandardMaterial({

    color: 0x847468,

    emissive: 0x9d6c42,

    emissiveIntensity: .3,

    metalness: .5,

    roughness: .3

});


const sensorGeometry = new THREE.SphereGeometry(

    .017,

    12,

    8

);


for (let i = 0; i < 40; i++) {

    const angle = i / 40 * Math.PI * 2;

    const sensor = new THREE.Mesh(

        sensorGeometry,

        sensorMaterial

    );

    sensor.position.set(

        Math.cos(angle) * .715,

        Math.sin(angle) * .715,

        1.115

    );

    head.add(sensor);

}


/* ==========================================
   RECORDING INDICATOR
========================================== */

const ledMaterial = new THREE.MeshStandardMaterial({

    color: 0xff3929,

    emissive: 0xff1f11,

    emissiveIntensity: 2

});


addSphere(

    head,

    .035,

    ledMaterial,

    .64,

    .65,

    .82

);


/* ==========================================
   DYNAMIC LENS TEXTURE
========================================== */

const lensCanvas = document.createElement("canvas");

lensCanvas.width = 1024;

lensCanvas.height = 1024;

const ctx = lensCanvas.getContext("2d");


const lensTexture = new THREE.CanvasTexture(
    lensCanvas
);

lensTexture.colorSpace = THREE.SRGBColorSpace;

lensTexture.minFilter = THREE.LinearFilter;

lensTexture.magFilter = THREE.LinearFilter;

lensTexture.generateMipmaps = false;


const lensMaterial = new THREE.MeshBasicMaterial({

    map: lensTexture,

    toneMapped: false

});


const lensGeometry = new THREE.CircleGeometry(

    .618,

    128

);


const lens = new THREE.Mesh(

    lensGeometry,

    lensMaterial

);

lens.position.z = 1.115;

head.add(lens);


/* ==========================================
   CREATE OPTICAL GLASS
========================================== */

function drawLens(scrollPosition, time) {

    const w = 1024;

    const center = w / 2;


    ctx.clearRect(0, 0, w, w);


    // Lens background

    const glass = ctx.createRadialGradient(

        465,

        455,

        12,

        center,

        center,

        520

    );


    glass.addColorStop(0, "#030405");

    glass.addColorStop(.25, "#0b1113");

    glass.addColorStop(.48, "#182629");

    glass.addColorStop(.68, "#141b20");

    glass.addColorStop(.82, "#30231c");

    glass.addColorStop(1, "#040405");


    ctx.fillStyle = glass;

    ctx.fillRect(0, 0, w, w);


    /* Internal optical rings */

    for (let i = 0; i < 9; i++) {

        const radius = 460 - i * 36;

        ctx.beginPath();

        ctx.arc(

            center,

            center,

            radius,

            0,

            Math.PI * 2

        );

        ctx.strokeStyle =

            i % 2 === 0

                ? "rgba(238,201,163,.13)"

                : "rgba(140,180,185,.09)";


        ctx.lineWidth = i % 2 === 0 ? 4 : 2;

        ctx.stroke();

    }


    /* Aperture */

    const aperture = ctx.createRadialGradient(

        512,

        512,

        10,

        512,

        512,

        210

    );


    aperture.addColorStop(0, "#010101");

    aperture.addColorStop(.72, "#040608");

    aperture.addColorStop(1, "#10191c");


    ctx.fillStyle = aperture;

    ctx.beginPath();

    ctx.arc(512, 512, 190, 0, Math.PI * 2);

    ctx.fill();


    /* ======================================
       REFLECT WEBSITE CONTENT
    ====================================== */

    ctx.save();


    ctx.beginPath();

    ctx.arc(512, 512, 455, 0, Math.PI * 2);

    ctx.clip();


    // Mirror text inside lens.

    ctx.translate(1024, 0);

    ctx.scale(-1, 1);


    ctx.globalCompositeOperation = "screen";


    contents.forEach((content, index) => {

        const rect = content.getBoundingClientRect();

        const viewportCenter = window.innerHeight / 2;

        const contentCenter = rect.top + rect.height / 2;

        const difference =

            (contentCenter - viewportCenter) /

            window.innerHeight;


        if (Math.abs(difference) > 1.2) return;


        const y = 490 + difference * 650;


        const opacity = Math.max(

            0,

            1 - Math.abs(difference)

        );


        const heading = content.querySelector(
            "h1, h2"
        );

        const label = content.querySelector(
            ".eyebrow"
        );

        const description = content.querySelector(
            "p"
        );


        const lines = heading.innerText

            .split("\n")

            .map(line => line.trim())

            .filter(Boolean);


        ctx.save();


        ctx.globalAlpha = opacity * .38;

        ctx.textAlign = "center";

        ctx.textBaseline = "middle";


        ctx.translate(

            512 + Math.sin(scrollPosition * 5) * 25,

            y

        );


        ctx.rotate(

            index % 2 === 0 ? -.08 : .08

        );


        ctx.scale(.95, .9);


        ctx.shadowColor = "#ffd1a0";

        ctx.shadowBlur = 12;


        ctx.fillStyle = "#d9ae89";

        ctx.font = "500 18px monospace";


        ctx.fillText(

            label.innerText.trim(),

            0,

            -110,

            630

        );


        ctx.font = '700 76px "Manrope", sans-serif';


        lines.forEach((line, lineIndex) => {

            ctx.fillStyle = lineIndex === 0

                ? "#fff8e9"

                : "#e8b18b";


            ctx.fillText(

                line,

                0,

                -45 + lineIndex * 79,

                730

            );

        });


        ctx.globalAlpha = opacity * .18;

        ctx.shadowBlur = 2;

        ctx.fillStyle = "#e8d6c4";

        ctx.font = '400 21px "DM Sans", sans-serif';


        const words = description.innerText

            .trim()

            .split(/\s+/);


        for (let i = 0; i < 3; i++) {

            ctx.fillText(

                words.slice(i * 7, i * 7 + 7).join(" "),

                0,

                125 + i * 30,

                620

            );

        }


        ctx.restore();

    });


    ctx.restore();


    /* Warm glass highlight */

    const highlightX =

        300 + Math.sin(scrollPosition * 5) * 75;


    const highlight = ctx.createRadialGradient(

        highlightX,

        260,

        1,

        highlightX,

        260,

        300

    );


    highlight.addColorStop(

        0,

        "rgba(255,245,210,.63)"

    );

    highlight.addColorStop(

        .2,

        "rgba(255,184,110,.30)"

    );

    highlight.addColorStop(

        1,

        "rgba(255,160,80,0)"

    );


    ctx.fillStyle = highlight;

    ctx.fillRect(0, 0, w, w);


    /* Secondary lens reflection */

    const reflection = ctx.createRadialGradient(

        745,

        735,

        5,

        745,

        735,

        330

    );


    reflection.addColorStop(

        0,

        "rgba(239,151,83,.36)"

    );

    reflection.addColorStop(

        .55,

        "rgba(155,95,64,.16)"

    );

    reflection.addColorStop(

        1,

        "rgba(55,120,150,0)"

    );


    ctx.fillStyle = reflection;

    ctx.fillRect(0, 0, w, w);


    /* Glass highlight streak */

    ctx.save();

    ctx.translate(512, 512);

    ctx.rotate(-.7);

    ctx.scale(1, .4);


    ctx.beginPath();

    ctx.arc(0, 0, 460, Math.PI, Math.PI * 1.55);

    ctx.strokeStyle = "rgba(255,245,225,.29)";

    ctx.lineWidth = 8;

    ctx.shadowBlur = 22;

    ctx.shadowColor = "#ffd5a4";

    ctx.stroke();


    ctx.restore();


    lensTexture.needsUpdate = true;

}


/* ==========================================
   CAMERA MOUNT
========================================== */

addSphere(

    base,

    .31,

    darkSteel,

    0,

    -.52,

    -.25

);


addCylinder(

    base,

    .19,

    .25,

    .58,

    housing,

    0,

    -.87,

    -.25

);


addCylinder(

    base,

    .3,

    .33,

    .14,

    champagne,

    0,

    -1.15,

    -.25

);


addCylinder(

    base,

    .42,

    .68,

    .28,

    blackMetal,

    0,

    -1.34,

    -.25

);


addCylinder(

    base,

    .71,

    .72,

    .11,

    darkSteel,

    0,

    -1.53,

    -.25

);


addCylinder(

    base,

    .72,

    .72,

    .025,

    champagne,

    0,

    -1.595,

    -.25

);


/* ==========================================
   SCROLL TRACKING
========================================== */

let scrollProgress = 0;

let targetRotationY = -.48;

let targetRotationX = .05;

let currentIndex = 0;

let lensDirty = true;


function updateScroll() {

    const maxScroll =

        document.documentElement.scrollHeight -

        window.innerHeight;


    scrollProgress = Math.max(

        0,

        Math.min(

            window.scrollY / Math.max(maxScroll, 1),

            1

        )

    );


    scrollFill.style.height =
        `${scrollProgress * 100}%`;


    scrollHint.style.opacity =

        window.scrollY > 100 ? "0" : "1";


    let nearestDistance = Infinity;

    let nearestIndex = 0;


    let weightedDirection = 0;

    let totalWeight = 0;

    let verticalDirection = 0;


    contents.forEach((content, index) => {

        const rect = content.getBoundingClientRect();

        const center = rect.top + rect.height / 2;

        const delta =

            (center - window.innerHeight / 2) /

            window.innerHeight;


        const distance = Math.abs(delta);


        if (distance < nearestDistance) {

            nearestDistance = distance;

            nearestIndex = index;

        }


        const weight = Math.exp(

            -distance * distance * 7

        );


        const direction =

            sections[index].classList.contains("left")

                ? -1

                : 1;


        weightedDirection += direction * weight;

        verticalDirection += delta * weight;

        totalWeight += weight;


        if (distance < .74) {

            content.classList.add("visible");

        }

    });


    const mobile = window.innerWidth <= 760;


    targetRotationY =

        weightedDirection /

        Math.max(totalWeight, .001) *

        (mobile ? .20 : .52);


    targetRotationX = mobile

        ? .20

        : THREE.MathUtils.clamp(

            verticalDirection /

            Math.max(totalWeight, .001) * .55,

            -.24,

            .24

        );


    currentIndex = nearestIndex;


    sectionCounter.textContent =

        String(currentIndex + 1).padStart(2, "0");


    lensDirty = true;

}


window.addEventListener(

    "scroll",

    updateScroll,

    { passive: true }

);


/* ==========================================
   SCROLL REVEAL
========================================== */

const observer = new IntersectionObserver(

    entries => {

        entries.forEach(entry => {

            if (entry.isIntersecting) {

                entry.target.classList.add(
                    "visible"
                );

            }

        });

    },

    {

        threshold: .12

    }

);


contents.forEach(content => {

    observer.observe(content);

});


/* ==========================================
   WAVEFORM
========================================== */

const waveform = document.getElementById("waveform");


for (let i = 0; i < 42; i++) {

    const bar = document.createElement("span");

    const value =

        12 +

        Math.abs(Math.sin(i * .55)) * 35 +

        Math.random() * 40;


    bar.style.height = `${value}%`;

    bar.style.animationDelay = `${i * -.07}s`;

    waveform.appendChild(bar);

}


/* ==========================================
   RESPONSIVE CAMERA
========================================== */

function resizeScene() {

    const width = container.clientWidth;

    const height = container.clientHeight;


    camera.aspect = width / height;

    camera.updateProjectionMatrix();


    renderer.setSize(width, height, false);


    const verticalView =

        2 *

        Math.tan(

            THREE.MathUtils.degToRad(camera.fov / 2)

        ) *

        camera.position.z;


    const horizontalView =

        verticalView * camera.aspect;


    const scale = Math.min(

        horizontalView / 3.7,

        verticalView / 4.5

    );


    model.scale.setScalar(scale);


    if (window.innerWidth <= 760) {

        renderer.setPixelRatio(

            Math.min(window.devicePixelRatio, 1.5)

        );

    } else {

        renderer.setPixelRatio(

            Math.min(window.devicePixelRatio, 2)

        );

    }


    updateScroll();

    lensDirty = true;

}


window.addEventListener("resize", resizeScene);


/* ==========================================
   ANIMATION LOOP
========================================== */

const clock = new THREE.Clock();

let lastLensUpdate = 0;


function animate(milliseconds) {

    requestAnimationFrame(animate);


    const delta = Math.min(

        clock.getDelta(),

        .05

    );


    const time = milliseconds * .001;


    /* Camera only follows scrolling content. */

    if (reducedMotion.matches) {

        head.rotation.y = targetRotationY;

        head.rotation.x = targetRotationX;

    } else {

        head.rotation.y = THREE.MathUtils.damp(

            head.rotation.y,

            targetRotationY,

            4.2,

            delta

        );


        head.rotation.x = THREE.MathUtils.damp(

            head.rotation.x,

            targetRotationX,

            4,

            delta

        );


        /* Subtle mechanical movement */

        model.position.y =

            Math.sin(time * .8) * .018;

    }


    /* Recording indicator */

    ledMaterial.emissiveIntensity =

        reducedMotion.matches

            ? 1.5

            : 1.5 + Math.sin(time * 3) * .65;


    /* Studio lighting reacts to scrolling */

    warmLight.position.x =

        -2.5 + Math.sin(scrollProgress * 6) * 1.5;


    warmLight.position.y =

        1.5 + Math.cos(scrollProgress * 5);


    /* Refresh lens only when necessary */

    if (

        lensDirty &&

        milliseconds - lastLensUpdate > 32

    ) {

        drawLens(scrollProgress, time);

        lastLensUpdate = milliseconds;

        lensDirty = false;

    }


    renderer.render(scene, camera);

}


/* ==========================================
   INITIALIZE
========================================== */

resizeScene();

updateScroll();

drawLens(0, 0);


document.fonts.ready.then(() => {

    lensDirty = true;

    updateScroll();

});


requestAnimationFrame(animate);