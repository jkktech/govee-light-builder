// The mailbox for shared looks: a free Cloudflare Worker. The app sends a look here and this files it as a
// request on GitHub, so nobody who shares needs an account. Setting it up: docs/MAILBOX.md.
//
// It needs one secret, GITHUB_KEY: a GitHub key that may only write issues on this one repository.
// It can't approve anything: that takes the owner's label, and the look is checked again then (share.py).
const REPO = "jkktech/govee-light-builder";
const MAX_BYTES = 24000, PER_SENDER = 5, WAITING = 40;      // at most this many waiting: from one sender, and in all

const say = (status, body) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const words = (s, n) => String(s ?? "").replace(/[^\p{L}\p{N} '&+,.!():-]/gu, "").replace(/\s+/g, " ").trim().slice(0, n);

const github = (env, path, body) => fetch(`https://api.github.com/repos/${REPO}/${path}`, {
  method: body ? "POST" : "GET", body: body && JSON.stringify(body),
  headers: { Authorization: `Bearer ${env.GITHUB_KEY}`, Accept: "application/vnd.github+json", "User-Agent": "house-lights-mailbox", "Content-Type": "application/json" },
});

/* A mark for one sender that nobody can turn back into an address. */
async function mark(env, ip) {
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(env.GITHUB_KEY), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const sig = new Uint8Array(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(ip)));
  return [...sig.slice(0, 6)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export default {
  async fetch(req, env) {
    if (!env.GITHUB_KEY) return say(503, { error: "the mailbox has no GitHub key yet" });
    try {
      if (req.method === "GET") {                   // open the address in a browser to see that it works
        const r = await github(env, "issues?per_page=1");
        return r.ok ? say(200, { ok: true, says: "The mailbox works." }) : say(502, { error: `GitHub says no (${r.status}): check the key` });
      }
      if (req.method !== "POST") return say(405, { error: "send a look" });
      const text = await req.text();
      if (text.length > MAX_BYTES) return say(413, { error: "this look is too big to share" });
      let sent; try { sent = JSON.parse(text); } catch { return say(400, { error: "that isn't a look" }); }
      const look = sent && sent.look;
      if (!look || typeof look !== "object" || !Array.isArray(look.layers) || !look.layers.length || !look.layers.every((l) => l && typeof l.effect === "string"))
        return say(400, { error: "that isn't a look" });

      const r = await github(env, "issues?state=open&per_page=100");
      if (!r.ok) return say(502, { error: "the mailbox can't reach GitHub right now" });
      const waiting = (await r.json()).filter((i) => !i.pull_request && String(i.title).startsWith("Shared look:"));
      const from = `sender ${await mark(env, req.headers.get("CF-Connecting-IP") || "")}`;
      if (waiting.length >= WAITING) return say(429, { error: "a lot of looks are waiting already, try again in a few days" });
      if (waiting.filter((i) => String(i.body).includes(from)).length >= PER_SENDER) return say(429, { error: "you have a few looks waiting already, let those be looked at first" });

      const name = words(look.name, 50) || "Shared look", by = words(sent.by, 30) || "somebody";
      const tags = (Array.isArray(look.tags) ? look.tags : []).slice(0, 6).map((t) => words(t, 20)).filter(Boolean).join(", ");
      const json = JSON.stringify(look).replace(/`/g, "\\u0060");      // nothing in it can end the code block
      const made = await github(env, "issues", { title: `Shared look: ${name}`,
        body: `A look shared from the app.\n\n**Name:** ${name}\n**From:** ${by}\n**Tags:** ${tags}\n\n\`\`\`json\n${json}\n\`\`\`\n\n<!-- ${from} -->` });
      return made.ok ? say(200, { ok: true }) : say(502, { error: "the mailbox couldn't file it on GitHub" });
    } catch {
      return say(502, { error: "the mailbox had a problem, try again later" });
    }
  },
};
