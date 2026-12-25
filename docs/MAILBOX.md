# The mailbox for shared looks

With the mailbox, people share a look by pressing **Send it** in the app: no account. It is a small program on
Cloudflare's free plan ([deploy/cloudflare-mailbox.js](../deploy/cloudflare-mailbox.js)) that files each look as a
request on GitHub, where the owner approves it with the label `approved`. Without it, sharing opens GitHub.

Only the owner of the app sets this up, once.

## 1. The GitHub key

1. On GitHub: your picture → **Settings** → **Developer settings** → **Personal access tokens** →
   **Fine-grained tokens** → **Generate new token**.
2. Name: `house lights mailbox`. Pick an expiration; sharing without an account stops that day until you make a new key.
3. **Repository access**: *Only select repositories*, and pick this one repository.
4. **Permissions**: set **Issues** to **Read and write**. Nothing else.
5. **Generate token** and copy it. It goes in step 2 and nowhere else: not in the app, a file or a message.

## 2. The mailbox

1. On Cloudflare: **Workers & Pages** → **Create application** → start from the Hello World Worker, name it
   `house-lights-mailbox` → **Deploy**.
2. **Edit code**: replace everything with the text of `deploy/cloudflare-mailbox.js` → **Deploy**.
3. The Worker's **Settings** → **Variables and Secrets** → **Add**: type **Secret**, name `GITHUB_KEY`, value: the key.
   → **Deploy**.
4. Open the Worker's address (`https://house-lights-mailbox.….workers.dev`) in a browser. It should say
   *The mailbox works.*

## 3. The app

Put the address in `MAILBOX` in `goveelights/share.py`. Everyone's app uses it from the next update.
(To try it on one computer first: start the app with `GOVEE_MAILBOX=https://…`.)

## What keeps junk out

Five looks waiting per sender and forty in all, 24 KB each, and nothing reaches anybody before the owner approves it.
The sender's address is not kept: a request carries a mark made from it that can't be turned back.
To switch the mailbox off, delete the Worker or the key.
