"use strict";

(() => {

    const embedded = window.parent !== window;

    function send(type, data = {}) {

        if (!embedded) return;

        window.parent.postMessage(

            {
                isStreamlitMessage: true,
                type,
                ...data
            },

            window.location.origin

        );

    }


    function setHeight() {

        send("streamlit:setFrameHeight", {

            height: window.innerHeight

        });

    }


    function sendAction(data) {

        send("streamlit:setComponentValue", {

            value: {

                ...data,

                request_id: crypto.randomUUID()

            },

            dataType: "json"

        });

    }


    window.addEventListener("message", event => {

        if (

            event.source !== window.parent ||

            event.origin !== window.location.origin

        ) {

            return;

        }

        if (event.data?.type !== "streamlit:render") {

            return;

        }


        const error = event.data.args?.auth_error;


        if (error) {

            const signup =
                document.getElementById("signup");


            const message = document.getElementById(

                signup?.checked

                    ? "signupMessage"

                    : "loginMessage"

            );


            if (message) {

                message.textContent = error;

                message.style.color = "#ff8b80";

            }

        }


        setHeight();

    });


    send("streamlit:componentReady", {

        apiVersion: 1

    });


    setHeight();


    window.addEventListener("resize", setHeight);


    /* LOGIN */

    const loginForm = document.getElementById(
        "loginForm"
    );


    if (loginForm) {

        loginForm.addEventListener("submit", event => {

            event.preventDefault();

            const message =
                document.getElementById("loginMessage");


            if (!embedded) {

                message.textContent =
                    "Open VisionPulse through Streamlit.";

                return;

            }


            message.style.color = "#efc7a8";

            message.textContent = "Signing in...";


            sendAction({

                action: "login",

                email: document.getElementById(
                    "loginEmail"
                ).value.trim(),

                password: document.getElementById(
                    "loginPassword"
                ).value

            });

        });

    }


    /* SIGNUP */

    const signupForm = document.getElementById(
        "signupForm"
    );


    if (signupForm) {

        signupForm.addEventListener("submit", event => {

            event.preventDefault();


            const name = document.getElementById(
                "signupName"
            ).value.trim();


            const email = document.getElementById(
                "signupEmail"
            ).value.trim();


            const password = document.getElementById(
                "signupPassword"
            ).value;


            const confirm = document.getElementById(
                "confirmSignupPassword"
            ).value;


            const message = document.getElementById(
                "signupMessage"
            );


            if (password !== confirm) {

                message.style.color = "#ff8b80";

                message.textContent =
                    "Passwords do not match.";

                return;

            }


            if (password.length < 10) {

                message.style.color = "#ff8b80";

                message.textContent =
                    "Password must contain at least 10 characters.";

                return;

            }


            if (!embedded) {

                message.textContent =
                    "Open VisionPulse through Streamlit.";

                return;

            }


            message.style.color = "#efc7a8";

            message.textContent = "Creating account...";


            sendAction({

                action: "signup",

                name,

                email,

                password

            });

        });

    }

})();