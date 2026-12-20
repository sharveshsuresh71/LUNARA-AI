import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
const landing=await readFile(new URL("../public/landing.html",import.meta.url),"utf8");
const workspace=await readFile(new URL("../pages/app.js",import.meta.url),"utf8");
const styles=await readFile(new URL("../styles/globals.css",import.meta.url),"utf8");
const backend=await readFile(new URL("../backend/main.py",import.meta.url),"utf8");
const services=await readFile(new URL("../backend/lunara/services.py",import.meta.url),"utf8");

test("landing has LUNARA product messaging and no old petal/architecture brand",()=>{assert.match(landing,/LUNARA AI/);assert.match(landing,/TURN DOCUMENTS/);assert.match(landing,/source-grounded answers/i);assert.doesNotMatch(landing,/petal|flower|The Birds|LITHO|BUILD WITH LIGHT/i);assert.match(landing,/href="\/app"/)});
test("cinematic landing uses a WebGL particle morph with reduced-motion support",()=>{assert.match(landing,/three@0\.160\.0/);assert.match(landing,/60000/);assert.match(landing,/25000/);assert.match(landing,/prefers-reduced-motion/);assert.match(landing,/aOrbit/);assert.match(landing,/aBook/)});
test("workspace includes every original study area and modern active recall",()=>{for(const item of ["Dashboard","My Library","Document Workspace","Ask LUNARA","AI Summaries","Practice Quizzes","Flashcards","Study Planner","Learning Progress","Export Center","Settings"])assert.ok(workspace.includes(item),`Missing ${item}`);assert.match(workspace,/Pomodoro|FOCUS TIMER/);assert.match(workspace,/spaced repetition/i)});
test("workspace is cloud authenticated and does not use browser-only document storage",()=>{assert.match(workspace,/useAuth/);assert.match(workspace,/getToken/);assert.match(workspace,/Authorization=`Bearer/);assert.match(workspace,/X-Guest-Id/);assert.doesNotMatch(workspace,/isSignedIn\)return/);assert.doesNotMatch(workspace,/localStorage|indexedDB/)});
test("backend verifies Clerk JWT and scopes document queries by user",()=>{assert.match(backend,/PyJWKClient/);assert.match(backend,/jwt\.decode/);assert.match(backend,/owner_id=%s/);assert.match(services,/Not found in the uploaded document/)});
test("responsive study workspace styles are present",()=>{for(const selector of [".study-shell",".sidebar",".metric-grid",".document-grid",".review-card",".task-form","@media(max-width:760px)"])assert.ok(styles.includes(selector),`Missing style ${selector}`)});
test("guest mode: app is reachable without sign-in and does not redirect to sign-in",()=>{assert.doesNotMatch(workspace,/window\.location\.replace\("\/sign-in/);assert.match(workspace,/clerkConfigured\)\s*return <ClerkStudy/);assert.match(workspace,/identityKey="guest"/)});
test("guest id helper emits a UUID and is stored only as an opaque id",async()=>{const g=await readFile(new URL("../lib/guest.js",import.meta.url),"utf8");assert.match(g,/randomUUID/);assert.match(g,/\^\[0-9a-f\]\{8\}/);assert.doesNotMatch(g,/token|secret|password/i)});

test("landing navigation works on mobile and has an accessible close path",()=>{
  assert.match(landing,/aria-controls="primary-navigation"/);
  assert.match(landing,/aria-expanded="false"/);
  assert.match(landing,/nav\?\.classList\.toggle\('open'\)/);
  assert.match(landing,/event\.key === 'Escape'/);
  assert.match(landing,/nav\?\.querySelectorAll\('a'\)/);
});

test("landing remains visible when WebGL or browser animation APIs are unavailable",()=>{
  assert.match(landing,/\.reveal\{opacity:1;transform:none\}/);
  assert.match(landing,/!\('IntersectionObserver' in window\)/);
  assert.match(landing,/setTimeout\(\(\) => loader\?\.classList\.add\('done'\), 1800\)/);
});

test("document upload uses Psycopg cursor executemany instead of Connection executemany",()=>{
  assert.match(backend,/with conn\.cursor\(\) as cur:/);
  assert.match(backend,/cur\.executemany\(/);
  assert.doesNotMatch(backend,/conn\.executemany\(/);
});
