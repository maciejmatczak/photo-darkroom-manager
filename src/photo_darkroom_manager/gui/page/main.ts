import { mount } from "svelte";

import "$design/design.css";

import App from "./App.svelte";

mount(App, { target: document.getElementById("app")! });
