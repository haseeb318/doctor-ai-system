# Doctor AI Frontend

React and Vite client for the AI-Powered Doctor's Note Taker & Prescription System.

## Audio recordings

- Open a consultation and select **Recordings**. Confirm the patient has been informed and consented before starting a microphone recording.
- Record, pause, resume, stop, preview, and save audio, or select an existing recording to upload.
- Playback uses the authenticated backend endpoint; storage URLs are never exposed to the browser.
- Supported audio formats are WAV, MP3, M4A, and WebM. Set `VITE_MAX_AUDIO_UPLOAD_MB` in `.env` (default: 50 MiB) to match the backend upload limit.

Run the frontend with `npm run dev`; use `npm run lint` and `npm run build` for checks.
