# Privacy and data handling (draft)

> **Draft for the project owner.** This describes what the code does today. Have it
> reviewed before publishing it as a user-facing privacy policy, and fill in the
> bracketed parts.

## What we store

| Data | Where | Kept until |
|---|---|---|
| Account (email, name) | Supabase Auth | You delete your account in Supabase |
| Uploaded files | Server disk, only while being processed | Deleted as soon as text extraction finishes |
| Extracted document text | Application database | You delete the session or all your data |
| Search index (text chunks and optional embeddings) | Server disk, one per session | You delete the session or all your data |
| Chat messages, notes, flashcards, quizzes, scores | Application database | You delete the session or all your data |
| Application logs | [log destination] | [retention period] |

Task results can remain in Redis for up to an hour. Include backup retention and the
procedure for handling uploads interrupted by a hard worker shutdown. Logs record
request IDs, timings and token counts. Treat diagnostic logs as sensitive because
exceptions and third-party libraries can include request details.

## Third parties that process your content

| Processor | What it receives | Why |
|---|---|---|
| Groq *(if configured)* | Excerpts of your material, your questions and answers | Generating answers, notes, quizzes, flashcards, grades |
| Amazon Web Services Bedrock *(if configured)* | Same as above; with Bedrock embeddings, also your document text | Generation and/or embeddings |
| Google Fonts | Browser request metadata | Landing page typography |
| Supabase | Email, name, password hash | Authentication |
| YouTube (via proxy if configured) | The video id you submit | Fetching the transcript |
| Sentry *(if configured)* | Error reports without personal data (`send_default_pii=False`) | Fixing bugs |
| LangSmith *(off by default)* | Full prompts and responses | Debugging. Enable only with a DPA and update this page. |

## Your controls

- **Delete a session:** removes its text, index, messages, generated material and progress.
- **Delete all my data** (dashboard): removes everything above for your account.
- **Delete your account:** [describe the process; deleting the Supabase user needs a
  service-role call or a support request].

## Copyright

Only upload material you have the right to use. [Add your terms / takedown contact.]

Contact: [email]
