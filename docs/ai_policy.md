# AI Usage Policy

This policy governs how AI coding agents (such as Claude Code) may be used on ShellArc 2027.
It describes the working style the project already uses. Within these rules, AI assistance is
allowed broadly: it is not limited to suggestions or isolated snippets.

## 1. Permitted use

AI agents may, without asking first:

- Read, search, and analyze any file in the repository, including `src/`, `docs/`, `docs_jpn/`,
  `dev/`, and the gitignored `workflows/` and `workflows_o/` directories.
- Write and edit code across packages, including coordinated renames, refactors, and bug fixes
  that touch several files at once.
- Write and update documentation, including `AGENT.md`, `docs/`, and `docs_jpn/`.
- Run and test code locally, provided it runs against a temporary workspace (see section 3).
- Use `git` to inspect history, diffs, and status.

Changes made to the working tree are reviewed by the human maintainer before they are committed.
They can be inspected and reverted at any time.

## 2. Commits and branches

- Work is done directly on `main`. Changes stay uncommitted unless the maintainer asks for a commit.
- Commits and pushes happen only on explicit request.
- Commit messages and pull request descriptions created by an agent end with the attribution
  lines supplied by the agent's configuration.
- Never commit files that likely contain secrets, such as `.env`, `.secret/`,
  `cloudflare/wrangler.toml`, tokens, or credentials.

## 3. Running code safely

- Before running MSK code, point the workspace at a temporary root by setting `MSK_ROOT` to a
  new temporary directory. Also set `HOME` to a temporary directory when code reads or writes
  user configuration. Never run tests or experiments against a real workspace.
- Do not invoke the remote sync path (`LockRemote`, `FileTransfer`, the Cloudflare endpoints)
  against the real remote. Tests of that path must mock the network and the lock.
- Keep scratch files out of the repository, in a session scratch directory.

## 4. Actions that require confirmation

An agent must ask the maintainer before doing any of the following:

- Pushing branches, opening or merging pull requests, or posting comments on GitHub.
- Changing the remote (R2 object names, Durable Object lock behavior, Cloudflare configuration),
  because other clients share that protocol.
- Renaming on-disk file names or changing the binary format of existing workspaces without a
  migration plan.
- Deleting data, backups, or user workspace contents.
- Publishing artifacts or other content outside the repository, or sending project data to an
  external service.

## 5. Privacy

Information about the maintainer and the project (names, email addresses, credentials, workspace
contents) is not included in requests to external services or in committed files unless the
maintainer explicitly asks for it.

## 6. Responsibility

The human maintainer owns every change that is committed. AI-generated code and documentation
must be checked for correctness by the person who commits it. Reports of what was verified and
what was not verified should be stated plainly, and the project's tests and runtime checks
remain the authority on whether a change works.

## 7. Contributor understanding

Contributors must understand what they commit. Before committing, ask yourself whether you can
explain every part of the code: what each part does, why it is there, and how it behaves on
failure. If you cannot, do not commit it. Ask the agent to explain the code or simplify it first.

Using AI to review or proofread a change before committing is welcome, as long as it improves the
quality of the commit. Review comments are inputs for your own judgment. Accept a suggestion only
after you have checked it and can explain it, and state in the commit or pull request what was
reviewed by AI.

## 8. Architecture and scope

- Keep track of the project's architecture: the package layout, dependency direction (for example,
  `shellarc_engine` and `shellarc_msk` must not import Qt), data flow, and on-disk formats. Check
  changes against `AGENT.md` and `docs/architecture.md`.
- Generate specific features with clearly traceable logic: a small, named behavior whose path
  from input to output can be followed step by step.
- Do not have an agent generate the structure of a system wholesale. This includes new packages,
  layering, module boundaries, persistence formats, and protocols. Design those yourself, then
  let the agent fill in the specified parts.

## 9. AI-driven and vibe-coded work

We do not oppose AI-driven development or "vibe coded" software. We welcome them as **third-party
ShellArc packages**, which are developed, maintained, and owned outside the core code.

Vibe-coded contributions are not allowed in the ShellArc and MSK core code, especially in the
parts that are tightly coupled to the rest of the system (for example, the MSK object model, the
binary storage format, the sync protocol, and the engine's public interfaces). Core code must be
written or fully understood by its contributor under sections 7 and 8.
