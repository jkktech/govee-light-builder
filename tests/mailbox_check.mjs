import worker from "../deploy/cloudflare-mailbox.js";
const out = [], env = { GITHUB_KEY: "k" }; let open = [], made = [], down = false;
globalThis.fetch = async (u, o) => { if (down) return new Response("{}", { status: 401 });
  if (o.method === "POST") { const b = JSON.parse(o.body); made.push(b); open.push(b); return new Response("{}", { status: 201 }) } return new Response(JSON.stringify(open)) };
const send = async (body, ip = "1.2.3.4", e = env, method = "POST") => { const r = await worker.fetch(new Request("https://x/", { method, body: method === "POST" ? body : undefined, headers: { "CF-Connecting-IP": ip } }), e); return r.status };
const look = { name: "Hi <b> @jkktech ```", tags: ["Party", "@x"], layers: [{ effect: "comet", params: { colors: ["#ff0000"] }, target: "```\n@boo" }] };
const good = JSON.stringify({ look, by: "Kim @evil" });
out.push(await send(good, "1.2.3.4", {}));                       // no key
out.push(await send("", "", env, "GET"), await send("nope"), await send('{"look":{"layers":[]}}'), await send("null"), await send("x".repeat(30000)));
for (let i = 0; i < 6; i++) out.push(await send(good));          // five, then enough
out.push(await send(good, "9.9.9.9"));
open = Array.from({ length: 40 }, () => ({ title: "Shared look: x", body: "" })); out.push(await send(good, "8.8.8.8"));
down = true; out.push(await send(good, "7.7.7.7"), await send("", "", env, "GET"));
console.log(JSON.stringify({ out, first: made[0], made: made.length }));
