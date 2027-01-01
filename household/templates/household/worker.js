"use strict";
// The last lists stay on the phone, to be read without reception. Everything else needs the app.
const OWN = {{ settings|safe }};
const STORE = "stockmyfood";
const PATIENCE = 4000; // milliseconds, then the saved list comes first

const sameFile = { ignoreVary: true };
const clear = () => caches.delete(STORE);
const isFile = (path) => path === OWN.texts || (path.startsWith(OWN.files) && !path.endsWith(".wasm"));

// The login page instead of an answer means: signed out. Then nothing may stay here.
async function load(request, key) {
  const response = await fetch(request);
  if (response.type === "opaqueredirect" || response.redirected || [401, 403].includes(response.status)) {
    await clear();
  } else if (response.ok && response.type === "basic") {
    const copy = response.clone();
    await (await caches.open(STORE)).put(key, copy);
  }
  return response;
}

async function saved(key) {
  const response = await (await caches.open(STORE)).match(key, sameFile);
  if (!response) return null;
  const headers = new Headers(response.headers);
  headers.set("X-Saved-At", response.headers.get("Date") || new Date(0).toUTCString());
  return new Response(await response.blob(), { status: 200, headers });
}

async function answer(request, key) {
  const fresh = load(request, key);
  const late = new Promise((resolve) => { setTimeout(resolve, PATIENCE); });
  try {
    const first = await Promise.race([fresh, late.then(() => saved(key))]);
    return first || await fresh;
  } catch (error) {
    const old = await saved(key);
    if (old) return old;
    throw error;
  }
}

// Everything that the two pages need, even if only one of them has been open so far.
async function prepare() {
  for (const page of OWN.pages) {
    const response = await load(new Request(page, { redirect: "manual" }), page);
    if (!response.ok) return;
    const files = [...(await response.text()).matchAll(/(?:src|href)="([^"]+)"/g)].map(([, url]) => url);
    await Promise.all(files.filter(isFile).map((url) => load(url, url)));
  }
  await Promise.all(OWN.lists.map((list) => load(new Request(list, { redirect: "manual" }), list)));
  await load(OWN.offline, OWN.offline);
}

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => {
  event.waitUntil(clear().then(() => self.clients.claim()).then(prepare).catch(() => {}));
});
self.addEventListener("fetch", (event) => {
  const { request } = event, url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return;
  const key = url.pathname;
  if ((request.mode === "navigate" ? OWN.pages : OWN.lists).includes(key) || isFile(key)) {
    event.respondWith(answer(request, key));
  } else if (request.mode === "navigate") {
    event.respondWith(fetch(request).catch(async (error) => {
      const page = await saved(OWN.offline);
      if (page) return page;
      throw error;
    }));
  }
});
