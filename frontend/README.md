# StoryLens frontend

Next.js UI for the StoryLens API. The repository root README covers the product, stack, Docker Compose setup, and design choices.

## Scripts

```bash
npm install
npm run dev
```

- `npm run dev` — development server on port 3000
- `npm test` — unit tests
- `npm run lint` — ESLint
- `npm run typecheck` — TypeScript

Set `NEXT_PUBLIC_API_BASE_URL` to the API origin. It defaults to `http://localhost:8000`.
