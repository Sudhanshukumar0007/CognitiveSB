import { Link } from 'react-router-dom'

export default function Privacy() {
  return (
    <main className="min-h-screen bg-[var(--bg-base)] text-[var(--text-primary)] p-6">
      <article className="max-w-2xl mx-auto my-12 space-y-5 leading-7">
        <Link to="/" className="underline">Back to ShadowByte</Link>
        <h1 className="text-3xl font-bold">Privacy and data use</h1>
        <p>Supabase manages sign-in, including your email and profile name. Google may handle sign-in if you choose that option. The landing page loads fonts from Google.</p>
        <p>The server temporarily saves uploads for processing. It keeps extracted text, search indexes, chat history, study materials and progress until you delete them. Only upload material you have permission to share.</p>
        <h2 className="text-xl font-semibold">Who processes your material</h2>
        <p>Depending on this installation, Groq or Amazon Bedrock receives excerpts, prompts and answers to generate study content. Keyword search runs on the server. If semantic search is enabled, the server or Bedrock processes your text for embeddings. YouTube and any configured transcript proxy receive the requested video ID.</p>
        <p>Operators may enable Sentry for error reporting or LangSmith for tracing. Traces can include prompts and responses. Ask the operator about settings, log retention and backups before uploading sensitive material.</p>
        <h2 className="text-xl font-semibold">Deleting data</h2>
        <p>Delete individual sessions or all study data from the dashboard. This leaves your Supabase login in place. Contact the operator to remove the login. Temporary task results, backups and third-party records may remain for their own retention periods.</p>
      </article>
    </main>
  )
}
