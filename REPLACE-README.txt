LUNARA AI — REPLACEMENT PACKAGE

This ZIP contains the full Next.js application, not only the landing page.

ROUTES
- /             Landing page
- /app          Full study workspace (upload PDF, paste notes, summaries, AI tutor,
                quizzes, flashcards, study plan and Markdown export)
- /landing.html Same landing page as /

DESIGN UPDATE
- Removed the old petal / bird / flower animation and its external 3D dependencies.
- Replaced it with a restrained midnight-violet, lavender and silver document/knowledge visual.
- Updated all landing-page copy to describe LUNARA AI's real study features.
- Added clear, repeated links to the study workspace and a link back to the landing page.

REPLACEMENT STEPS
1. Extract this ZIP into the root of the GitHub repository (the same folder as package.json).
2. Delete old project files that are not in this package, especially any old next.config.js or next.config.cjs.
3. Keep only next.config.mjs from this package.
4. Commit and push the complete replacement, including file deletions.
5. In Vercel, set Root Directory to this repository root and redeploy with Clear Build Cache.

The package uses package.json with type=module and next.config.mjs with export default.
