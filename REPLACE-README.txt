LUNARA AI — VERCEL CONFIG REPLACEMENT

IMPORTANT: Do not just extract these files over an old checkout. Remove the old
Next.js config from the Git repository first. This ZIP intentionally contains
only next.config.cjs (CommonJS), compatible with package.json using "type": "module".

1. Extract this ZIP into the ROOT of the GitHub repository — the same folder
   that contains package.json. The ZIP is flat; do not create another nested folder.
2. Delete any old config files in that same folder:
      next.config.js
      next.config.mjs
   Keep only next.config.cjs.
3. Commit and push the deletion and replacement together.
4. In Vercel → Project Settings → General, set Root Directory to the repository
   root (or the folder that now contains this package.json).
5. Redeploy the newest commit with Clear Build Cache enabled.

If the log still says it is loading /vercel/build/next.config.js, Vercel is not
building this replacement root/commit, or a next.config.js still exists there.

Build command: npm run build
Install command: npm install

This archive does not prove that a live Vercel deployment or provider API calls
have succeeded. Check the Vercel build log after deploying.
