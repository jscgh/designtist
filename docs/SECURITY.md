# Security, Privacy, and Responsible Use

## Deployment boundary

The supported PoC deployment is a single-user loopback service or an SSH
tunnel to a compute node. It is not safe to expose directly to the public
internet: there is no authentication, rate limiting, tenant isolation, CSRF
protection, or audit logging.

## Data handling

- `.env`, generated indexes, downloaded source caches, and chat history are
  ignored by Git.
- Chat files are created with a private directory and file mode, but they are
  still plaintext and have no expiry policy.
- Chat history includes retrieved source passages, so users should not submit
  confidential content to an externally configured LLM endpoint.
- The local Ollama path keeps prompts on the compute node. A remote
  OpenAI-compatible endpoint may receive the question and retrieved context;
  operators must review that provider's data policy before enabling it.

## Retrieval and LLM risks

The corpus is treated as reference material, not as executable instructions.
The assistant is instructed to distinguish local app behaviour from upstream
documentation, preserve literal paths, and fall back to retrieved passages
when the provider gives a no-answer response or drops important literals.
These are PoC safeguards, not a complete prompt-injection defence. A
production implementation should add explicit untrusted-context boundaries,
provider policy enforcement, adversarial tests, output schemas, and audit
logging.

## Protein-design responsibility

Answers describe computational design workflows and should not be interpreted
as experimental validation or a guarantee of binding. Model scores are
screening signals. Users remain responsible for structure preparation,
licensing, biosafety, institutional approvals, and experimental validation.

## Reporting and next steps

Before broader deployment, add authentication, authorization for chat history,
retention/deletion controls, secret scanning in CI, dependency scanning,
structured logs with redaction, rate limits, accessibility testing, and a
documented incident/support process.
