import test from "node:test";
import assert from "node:assert/strict";
import worker from "../src/index.js";

const TOKEN = "test-only-secret";
const ORIGIN = "http://localhost:5173";

function env(overrides = {}) {
  return {
    BETA_API_TOKEN: TOKEN,
    ALLOWED_ORIGIN: ORIGIN,
    AI: {
      run: async (model, input) => ({
        text: "یہ ایک آزمائشی جملہ ہے",
        detected_language: "urdu",
      }),
    },
    ...overrides,
  };
}

function audioRequest({ token = TOKEN, origin = ORIGIN, file = true } = {}) {
  const form = new FormData();
  if (file) form.append("audio", new File([new Uint8Array([1, 2, 3])], "sample.wav", { type: "audio/wav" }));
  return new Request("https://worker.example/api/transcribe", {
    method: "POST",
    headers: {
      ...(token === null ? {} : { "X-Beta-Token": token }),
      ...(origin === null ? {} : { Origin: origin }),
    },
    body: form,
  });
}

test("unknown route returns 404", async () => {
  const response = await worker.fetch(new Request("https://worker.example/other"), env());
  assert.equal(response.status, 404);
});

test("wrong method returns 405", async () => {
  const response = await worker.fetch(new Request("https://worker.example/api/transcribe"), env());
  assert.equal(response.status, 405);
});

test("fails closed when beta secret is not configured", async () => {
  const response = await worker.fetch(audioRequest(), env({ BETA_API_TOKEN: undefined }));
  assert.equal(response.status, 503);
});

test("rejects missing or incorrect beta token", async () => {
  const response = await worker.fetch(audioRequest({ token: "wrong" }), env());
  assert.equal(response.status, 401);
});

test("rejects an unapproved browser origin", async () => {
  const response = await worker.fetch(audioRequest({ origin: "https://evil.example" }), env());
  assert.equal(response.status, 403);
});

test("rejects a missing audio file", async () => {
  const response = await worker.fetch(audioRequest({ file: false }), env());
  assert.equal(response.status, 400);
});

test("rejects unsupported MIME type", async () => {
  const form = new FormData();
  form.append("audio", new File(["hello"], "sample.txt", { type: "text/plain" }));
  const request = new Request("https://worker.example/api/transcribe", {
    method: "POST",
    headers: { "X-Beta-Token": TOKEN, Origin: ORIGIN },
    body: form,
  });
  const response = await worker.fetch(request, env());
  assert.equal(response.status, 415);
});

test("returns transcript and does not cache result", async () => {
  let calledModel = "";
  let inputBytes = 0;
  const fakeEnv = env({
    AI: {
      run: async (model, input) => {
        calledModel = model;
        inputBytes = input.audio.length;
        return { text: "یہ ایک آزمائشی جملہ ہے", detected_language: "urdu" };
      },
    },
  });
  const response = await worker.fetch(audioRequest(), fakeEnv);
  const body = await response.json();
  assert.equal(response.status, 200);
  assert.equal(body.ok, true);
  assert.equal(body.transcript, "یہ ایک آزمائشی جملہ ہے");
  assert.equal(body.detected_language, "urdu");
  assert.equal(calledModel, "@cf/openai/whisper-large-v3-turbo");
  assert.ok(inputBytes > 0);
  assert.equal(response.headers.get("cache-control"), "no-store");
});

test("does not expose model/provider exception details", async () => {
  const response = await worker.fetch(audioRequest(), env({
    AI: { run: async () => { throw new Error("private provider detail"); } },
  }));
  const body = await response.json();
  assert.equal(response.status, 502);
  assert.equal(JSON.stringify(body).includes("private provider detail"), false);
});
