# Guardian Language and Scenario Plan

**Goal:** Align Customer and Ops screens with the selected locale and expose the three existing demo scenarios.

- [x] Pass the active locale through `Accept-Language` when starting a Customer analysis or Ops investigation. Let the backend accept supported locales only and add a language directive for newly generated prose. Keep quotations, transcription, official facts and enum values verbatim. Replay an existing request with a different locale and confirm the stored result is returned.
- [x] Use next-intl for the notice editor's starter copy, status badges and visible investigation labels. Preserve operator-edited text and posted notices. Keep evidence and identifiers visible verbatim.
- [x] Expose the three server-defined scenarios on sign-in. Confirming a different scenario starts a fresh sandbox, while choosing another actor in the same scenario reuses its data. Retain the scenario on session recovery without falling back to a different actor.
- [x] Run PostgreSQL tests for Customer and Ops locale propagation, replay, notices and the API contract. Check the Frontend locale dictionaries, typechecking, lint and build. Exercise the scenario picker and locale controls through the current sign-in and operator routes.

PostgreSQL passed 323 tests with injected model responses. The Frontend production build passed locale checks and typechecking. A local Chrome smoke test used stubbed API responses to verify scenario selection, editing a notice before switching locale, sending the Ops locale header and viewing stored prose after switching locale. No provider calls were used for verification.
