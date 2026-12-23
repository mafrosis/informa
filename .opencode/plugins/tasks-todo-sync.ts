/**
 * tasks-todo-sync — report when a change's `tasks.md` and the session todo list disagree.
 *
 * `/wf-implement` keeps two copies of the same state: the `- [x]` checkboxes in
 * `changes/<name>/tasks.md`, which are the durable record, and the harness todo list, which is a
 * session mirror of it so the user can see progress without reading the file.
 *
 * The two drift in one direction. The checkbox is bundled into the per-group commit, so it cannot
 * be skipped without the commit being wrong. The todo has no anchor — nothing in the loop reads it
 * back, and the closing report counts `N/M` from `tasks.md`, so it reads correct while the sidebar
 * is stale.
 *
 * A rule read once at session start does not survive the rest of the session, so this reports the
 * fact at the moment it becomes true instead, in the result of the very edit that caused it.
 *
 * # What it cannot do
 *
 * It cannot fix the drift. opencode keeps no todo list a plugin could write to: the list is whatever
 * the model last passed to `todowrite`, so only the model can author it.
 *
 * Todos are off by default in opencode 2. Without `todowrite` there is no list, so nothing here
 * ever reports.
 *
 * # What it deliberately stays silent about
 *
 * An apply session that never seeded the list at all: an empty sidebar is visible to the user from
 * the first turn. This covers the failure that is *invisible*.
 *
 * Silence when in sync is the whole design. A reminder that fires on a correct edit teaches the
 * reader to skip it, and then it is worse than nothing — so every branch that is not a genuine
 * disagreement returns without touching the output.
 */

import type { Plugin } from "@opencode/plugin"
import { readFile } from "node:fs/promises"
import { basename, resolve } from "node:path"

import { split, TASK_ID, TASKS_FILE, type Tasks } from "../workflow/tasks.ts"

/** The tools that can have written it. `shell` is not among them: the skills edit files with `edit`. */
const EDIT_TOOLS = new Set(["edit", "write", "patch"])

/** The tool whose input *is* the todo list: each call replaces it whole. */
const TODO_TOOL = "todowrite"

/**
 * A task identifier: `4.1`, or `R2.13` for a review fix. It is the join key between a checkbox
 * line and its todo, which is why `wf-implement-change` requires a todo to be labelled with it.
 *
 * Imported from `../workflow/tasks.ts` rather than declared here, along with the checkbox parsing
 * below. Two parsers of one file must agree on what a task is, or the two of them disagreeing
 * becomes a third bug on top of the drift this is here to report — so there is one parser, and the
 * agreement is a property of the code rather than a rule to remember.
 */

/** A todo is closed when it will not be worked again; `cancelled` counts, since nothing is pending. */
const CLOSED = new Set(["completed", "cancelled"])

/** The native tool that loads a skill. Its parameter schema is a single `id`. */
const SKILL_TOOL = "skill"

/**
 * A workflow skill. Matched on the prefix rather than a list of five names, so a sixth workflow
 * skill is in scope the moment it exists — the property is held by the match, not by anybody
 * remembering to extend a list. Anchored, so `not-wf-thing` is not a workflow skill.
 */
const WORKFLOW_SKILL = /^wf-/

/**
 * A candidate task file, as it appears in a tool argument or a shell command.
 *
 * The edit-time hook matches on basename alone, deliberately, so it covers an archived change too —
 * correct for reporting an edit. The per-request hook cannot afford that: an archived `tasks.md` is
 * entirely ticked, so comparing a live session's open todos against it makes every one of them
 * `stale` on every request for the rest of the session. So this wants the full shape, and archived
 * paths are rejected separately below rather than left to the pattern by luck.
 */
const TASKS_PATH = /[^\s"'`;|&]*changes\/[^\s"'`;|&]*tasks\.md/g

/** Where an archived change lives. Never a candidate; see above. */
const ARCHIVED = "changes/archive/"

/**
 * The tools whose arguments are scanned for a candidate task file, and the argument each names it in.
 *
 * `shell` can name it anywhere in `command`, because `wf-implement-change` step 2 says to read the
 * change's artifacts without saying with which tool and `cat changes/<n>/tasks.md` is a legal reading
 * of that. `patch` names it in a header line of `patchText`. Every other tool is out of scope: a
 * `grep` or `glob` call carrying a matching `path` is searching for a task file, not handling one,
 * and letting it set the candidate would point the comparison at a file the session never opened.
 */
const SCANNED: Record<string, string> = {
  read: "path",
  edit: "path",
  write: "path",
  patch: "patchText",
  shell: "command",
}

type Todo = { content: string; status: string }

/** A todo reduced to what the comparison needs: its task identifier and whether it is done with. */
type Mirrored = { id: string; closed: boolean }

/** The three ways a mirror can disagree with its file. Absent means no disagreement. */
type Drift = { stale: string[]; absent: string[]; early: string[] }

/** What the plugin remembers about one session, for its whole process lifetime. */
type Session = {
  /** The last list this session wrote. Absent until one is seen, which is not the same as empty. */
  todos?: Todo[]
  /** The last active `changes/<name>/tasks.md` this session was seen handling. */
  tasksPath?: string
}

/**
 * mirrored reduces a todo list to the entries that carry a task identifier.
 *
 * A todo without one has no join key, so it could only ever be reported as a phantom
 * disagreement — and a list where *none* of them has one is not a mirror of any task file. That
 * emptiness is the gate both comparing hooks lean on to stay quiet in a session tracking something
 * other than a change.
 */
function mirrored(todos: Todo[]): Mirrored[] {
  return todos.flatMap((t) => {
    const id = t.content.match(TASK_ID)?.[1]

    return id ? [{ id, closed: CLOSED.has(t.status) }] : []
  })
}

/**
 * compare names the three ways a mirror can disagree with its file, or reports nothing when they
 * agree. Silence on agreement is the whole design: a reminder that fires when nothing is wrong
 * teaches the reader to skip it, and then it is worse than nothing.
 */
function compare(tasks: Tasks, mirror: Mirrored[]): Drift | undefined {
  const open = new Set(mirror.filter((t) => !t.closed).map((t) => t.id))
  const closed = new Set(mirror.filter((t) => t.closed).map((t) => t.id))

  // The reported case: the checkbox moved and the todo did not.
  const stale = [...open].filter((id) => tasks.ticked.has(id))
  // The mirror is missing a task, so the sidebar understates what is left.
  const absent = [...tasks.unticked].filter((id) => !open.has(id) && !closed.has(id))
  // The todo moved and the checkbox did not, which also means the group is not committable.
  const early = [...closed].filter((id) => tasks.unticked.has(id))

  if (stale.length + absent.length + early.length === 0) return undefined

  return { stale, absent, early }
}

/** describe renders a drift as one line per disagreeing kind, indented for reading. */
function describe(drift: Drift): string[] {
  const lines: string[] = []

  if (drift.stale.length > 0) lines.push(`  ticked in the file, todo still open: ${drift.stale.join(", ")}`)
  if (drift.absent.length > 0) lines.push(`  unticked in the file, no todo at all: ${drift.absent.join(", ")}`)
  if (drift.early.length > 0) lines.push(`  unticked in the file, todo already closed: ${drift.early.join(", ")}`)

  return lines
}

/**
 * candidate reports the task file named in a piece of text, or nothing.
 *
 * The last match wins, so a session that moves from one change to another compares against the one
 * it is handling now. An archived path is never returned, and because it is skipped rather than
 * returned-and-rejected, it cannot displace an active path already recorded.
 */
function candidate(text: string): string | undefined {
  const found = text.match(TASKS_PATH)
  if (!found) return undefined

  for (const path of found.reverse()) {
    if (!path.includes(ARCHIVED)) return path
  }

  return undefined
}

/** argument returns a tool's named string argument, or nothing. Tool input reaches a hook untyped. */
function argument(input: unknown, name: string): string | undefined {
  const value = (input as Record<string, unknown> | undefined)?.[name]

  return typeof value === "string" ? value : undefined
}

/** listed returns the list a `todowrite` call carried, or nothing when the input is not one. */
function listed(input: unknown): Todo[] | undefined {
  const todos = (input as { todos?: unknown } | undefined)?.todos

  return Array.isArray(todos) ? (todos as Todo[]) : undefined
}

export default {
  id: "gaw.tasks-todo-sync",

  async setup(ctx) {
    /**
     * What the plugin knows per session, for the lifetime of the plugin.
     *
     * Keyed by `sessionID`, so a subagent — which fires these hooks under its own id — is a separate
     * entry and cannot be confused with its parent. Each entry is a handful of strings, and the map
     * is bounded by the process, so nothing prunes it.
     */
    const sessions = new Map<string, Session>()

    const of = (id: string): Session => {
      const existing = sessions.get(id)
      if (existing) return existing

      const fresh: Session = {}
      sessions.set(id, fresh)

      return fresh
    }

    /**
     * read loads a task file. A tool may name it relative to the project, and the server's own
     * working directory is not the project's, so a relative path is resolved against the project.
     */
    const read = async (path: string) => split(await readFile(resolve(ctx.location.directory, path), "utf8"))

    /**
     * skillReport states this session's todo list back to the model, inside the skill text it just
     * asked for.
     *
     * It deliberately does **not** judge. It cannot: at skill load no change has been selected, so
     * there is no `tasks.md` to compare against, and guessing which of the active changes a list
     * belongs to would be a heuristic wrong in the case that matters. Stating the contents is
     * enough — a resumed session recognises its own list, and a session inheriting one change's
     * list while being asked about another sees the mismatch immediately. The reader does the
     * judging because the reader is the only party with the information.
     *
     * Every todo is stated, labelled or not. The edit-time branch below filters on a task
     * identifier because there it is a *join key*; here there is nothing to join to, and an
     * unlabelled todo is exactly what a stale list looks like when the previous session was doing
     * something other than applying.
     *
     * A session with todos switched off has no list and gets no report: telling it to seed one it has
     * no tool for is noise.
     */
    function skillReport(input: unknown, todos: Todo[] | undefined): string | undefined {
      const id = argument(input, "id")
      if (!id || !WORKFLOW_SKILL.test(id) || !todos) return undefined

      const lines = [`\n\n<!-- tasks-todo-sync: this session's todo list, as ${id} loaded.`]

      if (todos.length === 0) {
        lines.push("  The list is empty.")
        lines.push("  For /wf-implement that is an obligation — step 3 seeds it from tasks.md before any code.")
        lines.push("  For /wf-archive it is correct. This hook does not know which; you do.")
      } else {
        for (const t of todos) lines.push(`  [${t.status}] ${t.content}`)
        lines.push("  If this list is not the one this session should be working, re-seed it from tasks.md.")
      }

      lines.push("-->")

      return lines.join("\n")
    }

    /**
     * editReport compares the task file an edit just wrote with the session's list.
     *
     * Only todos labelled with a task identifier are considered, and if none is, this session's list
     * is not a mirror of any task file and nothing is said. That is what keeps the hook quiet in the
     * sessions that legitimately edit a `tasks.md` while tracking something else — `/wf-propose`
     * writing the list in the first place, `/wf-review` recording findings, or a session whose todos
     * are about the tooling rather than the change.
     */
    async function editReport(tool: string, input: unknown, todos: Todo[] | undefined): Promise<string | undefined> {
      const text = argument(input, SCANNED[tool]!)
      const path = tool === "patch" ? candidate(text ?? "") : text
      if (!path || basename(path) !== TASKS_FILE) return undefined

      const mirror = mirrored(todos ?? [])
      if (mirror.length === 0) return undefined

      const drift = compare(await read(path), mirror)
      if (!drift) return undefined

      return [
        `\n\n<!-- tasks-todo-sync: ${basename(path)} and this session's todo list disagree.`,
        ...describe(drift),
        "  The file is authoritative. Call todowrite to re-seed the list from it before the group commit. -->",
      ].join("\n")
    }

    await ctx.tool.hook("execute.after", async (event) => {
      try {
        // A failed call changed nothing: a rejected list is not the list, and an edit that did not
        // land moved no checkbox.
        if (event.status !== "completed") return

        const session = of(event.sessionID)

        if (event.tool === TODO_TOOL) {
          session.todos = listed(event.input) ?? session.todos
          return
        }

        const scanned = SCANNED[event.tool]
        const found = scanned && candidate(argument(event.input, scanned) ?? "")
        if (found) session.tasksPath = found

        const report =
          event.tool === SKILL_TOOL
            ? skillReport(event.input, session.todos)
            : EDIT_TOOLS.has(event.tool)
              ? await editReport(event.tool, event.input, session.todos)
              : undefined
        if (!report) return

        const content = event.result.content
        event.result = {
          ...event.result,
          content: typeof content === "string" ? content + report : [...(content ?? []), { type: "text", text: report }],
        }
      } catch {
        /*
         * Never let this break the tool call. It is a progress display for a human, and the edit,
         * read or skill load it is attached to is the work — so a malformed task list, a hostile
         * argument reaching the path scraper, or a bug in the parsing above costs the reminder and
         * nothing else.
         */
      }
    })

    /**
     * Restate the disagreement on every request until it is fixed.
     *
     * The edit-time hook above reports at the instant drift is *created*, which is the cheapest
     * moment to fix it, and it reports once. This reports for as long as the session is *wrong*, so
     * ignoring it stops being a one-time decision. The two are kept distinct in wording.
     *
     * It is appended as the last message, never to the system prompt. A provider's prompt cache
     * matches from the start of a request, so a changed system prompt re-bills the whole
     * conversation — and drift comes and goes once per task, between ticking the box and closing the
     * todo. A last message leaves everything before it cached.
     */
    await ctx.session.hook("context", async (event) => {
      try {
        const session = of(event.sessionID)

        /*
         * The conversation carries the list this plugin did not see written: a session resumed after
         * a restart. Only read until a list is known, since from then on every write is seen, and
         * compaction can drop the call from the conversation while the list still stands. With no
         * such call the list is empty, unless the session has no `todowrite` and so no list at all.
         */
        session.todos ??=
          event.messages
            .flatMap((m) => m.content as ReadonlyArray<{ type: string; name?: string; input?: unknown }>)
            .filter((part) => part.type === "tool-call" && part.name === TODO_TOOL)
            .map((part) => listed(part.input))
            .findLast((todos) => todos !== undefined) ?? (TODO_TOOL in event.tools ? [] : undefined)

        if (!session.tasksPath || !session.todos) return

        const mirror = mirrored(session.todos)
        if (mirror.length === 0) return

        const drift = compare(await read(session.tasksPath), mirror)
        if (!drift) return

        const text = [
          `tasks-todo-sync: this session's todo list disagrees with ${session.tasksPath}.`,
          ...describe(drift),
          "The file is authoritative. Call todowrite to re-seed the list from it.",
          "This is an automatic notice, not a message from the user. It is restated on every request",
          "until the two agree.",
        ].join("\n")

        event.messages.push({ role: "user", content: [{ type: "text", text }] })
      } catch {
        /*
         * The highest-consequence guard in this plugin. The edit-time hook can only spoil one edit;
         * this one sits on every request in every session, so an unhandled rejection here breaks
         * the conversation rather than a reminder. A moved task file — which /wf-archive's `git mv`
         * produces — reaches this path routinely.
         */
      }
    })
  },
} satisfies Plugin.Plugin
