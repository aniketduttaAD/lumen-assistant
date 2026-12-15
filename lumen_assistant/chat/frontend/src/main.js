import { createApp } from "vue";
import { createPinia } from "pinia";
import router from "./router";
import App from "./App.vue";
import { reloadOnStaleChunk } from "./utils/staleChunks";
import { registerServiceWorker } from "./utils/serviceWorker";

// Quiet Ledger styles — single token system.
// Order matters: fonts (@font-face) → tailwind (base/components/utilities) →
// quiet-ledger (tokens, set on :root).
import "./styles/fonts.css";
import "./styles/tailwind.css";
import "./styles/quiet-ledger.css";

reloadOnStaleChunk();
registerServiceWorker();

const app = createApp(App);

app.use(createPinia());
app.use(router);

app.mount("#app");
