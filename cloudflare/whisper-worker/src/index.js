const MODEL = "@cf/openai/whisper-large-v3-turbo";
const MAX_AUDIO_BYTES = 8 * 1024 * 1024;
const ALLOWED_AUDIO_TYPES = new Set([
  "audio/mpeg",
  "audio/mp3",
  "audio/mp4",
  "audio/m4a",
  "audio/wav",
  "audio/x-wav",
  "audio/webm",
  "audio/ogg",
  "audio/flac",
]);

function json(data, status = 200, origin = "") {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
      ...(origin ? {
        "access-control-allow-origin": origin,
        "vary": "Origin",
      } : {}),
    },
  });
}

function allowedOrigin(request, env) {
  const origin = request.headers.get("Origin") || "";
  return env.ALLOWED_ORIGIN && origin === env.ALLOWED_ORIGIN ? origin : "";
}

export default {
  async fetch(request, env) {
    const origin = allowedOrigin(request, env);
    const requestOrigin = request.headers.get("Origin") || "";

    if (request.method === "OPTIONS") {
      if (!origin) return new Response(null, { status: 403 });
      return new Response(null, {
        status: 204,
        headers: {
          "access-control-allow-origin": origin,
          "access-control-allow-methods": "POST, OPTIONS",
          "access-control-allow-headers": "content-type, x-beta-token",
          "access-control-max-age": "600",
          "vary": "Origin",
        },
      });
    }

    const url = new URL(request.url);
    if (url.pathname !== "/api/transcribe") {
      return json({ error: "Not found" }, 404, origin);
    }
    if (request.method !== "POST") {
      return json({ error: "Method not allowed" }, 405, origin);
    }
    if (requestOrigin && !origin) {
      return json({ error: "Origin not allowed" }, 403);
    }

    // Fail closed until a beta token is configured as a Worker secret.
    if (!env.BETA_API_TOKEN) {
      return json({ error: "Prototype is not configured" }, 503, origin);
    }
    if (request.headers.get("X-Beta-Token") !== env.BETA_API_TOKEN) {
      return json({ error: "Unauthorized" }, 401, origin);
    }

    const declaredLength = Number(request.headers.get("Content-Length") || 0);
    if (declaredLength > MAX_AUDIO_BYTES) {
      return json({ error: "Audio file exceeds the 8 MiB prototype limit" }, 413, origin);
    }

    let form;
    try {
      form = await request.formData();
    } catch {
      return json({ error: "Expected multipart form data" }, 400, origin);
    }

    const audio = form.get("audio");
    if (!(audio instanceof File)) {
      return json({ error: "Attach an audio file using the 'audio' field" }, 400, origin);
    }
    if (audio.size === 0 || audio.size > MAX_AUDIO_BYTES) {
      return json({ error: "Audio must be between 1 byte and 8 MiB" }, 413, origin);
    }
    if (!ALLOWED_AUDIO_TYPES.has(audio.type)) {
      return json({ error: "Unsupported audio MIME type" }, 415, origin);
    }

    try {
      const bytes = new Uint8Array(await audio.arrayBuffer());
      // Cloudflare's Whisper model accepts audio as an array of byte values.
      const result = await env.AI.run(MODEL, { audio: [...bytes] });
      const transcript = typeof result?.text === "string" ? result.text : "";
      if (!transcript) {
        return json({ error: "The model returned no transcript", model: MODEL }, 502, origin);
      }
      return json({
        ok: true,
        model: MODEL,
        transcript,
        detected_language: result?. detected_language ?? null,
        note: "Experimental transcription. Verify names, numbers and mixed-language speech.",
      }, 200, origin);
    } catch {
      // Do not expose provider errors, request bodies, or uploaded content.
      return json({ error: "Transcription failed. Try a shorter supported audio file." }, 502, origin);
    }
  },
};
