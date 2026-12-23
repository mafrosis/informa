/**
 * Tests for the tasks-todo-sync plugin.
 *
 * This lives in `.opencode/tests/` rather than beside the plugin because opencode loads *every*
 * file under `.opencode/plugins/` as a plugin module at startup, and a test file exports no plugin.
 *
 * Run with `cd .opencode && bun test tests/`.
 *
 * Each guard below has a mutation recorded on the test that proves it. Two notes are worth reading
 * before adding another: a test that passes because a file is absent is not testing the guard it
 * names, and two guards that mask each other are one guard.
 */

import { describe, expect, test } from "bun:test"
import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { join } from "node:path"

import plugin from "../plugins/tasks-todo-sync.ts"

const dir = mkdtempSync(join(tmpdir(), "tasks-todo-sync-"))
const TASKS = join(dir, "tasks.md")
const DESIGN = join(dir, "design.md")

/*
 * The per-request hook matches a candidate path on `changes/<name>/tasks.md`, so its fixtures have
 * to live at that shape rather than loose in the temp directory. The archived one is the case that
 * matters: it is entirely ticked, so comparing a live session against it would report every open
 * todo as stale on every request for the rest of the session.
 */
const ACTIVE_DIR = join(dir, "changes", "mirror-fixture")
const ARCHIVED_DIR = join(dir, "changes", "archive", "2026-01-01-old")
const ACTIVE = join(ACTIVE_DIR, "tasks.md")
const ARCHIVED = join(ARCHIVED_DIR, "tasks.md")
const GONE = join(dir, "changes", "deleted-by-archive", "tasks.md")

mkdirSync(ACTIVE_DIR, { recursive: true })
mkdirSync(ARCHIVED_DIR, { recursive: true })

/** Three tasks over two groups: 1.1 ticked, 1.2 and 2.1 not. */
writeFileSync(
  ACTIVE,
  `# Tasks — mirror fixture

## 1. Group one

- [x] 1.1 done
- [ ] 1.2 pending

## 2. Group two

- [ ] 2.1 later
`,
)

/** An archived change: every box ticked, which is what makes it dangerous to compare against. */
writeFileSync(ARCHIVED, "# Tasks — archived\n\n- [x] 1.1 done\n- [x] 1.2 also done\n- [x] 2.1 done\n")

/**
 * Eight tasks over two groups: two ticked, three unticked, one of them under a star bullet and one
 * a review fix. The preamble's last line is prose that carries a bullet, a box *and* an identifier,
 * so only its position in the line distinguishes it from a task.
 */
writeFileSync(
  TASKS,
  `# Tasks — fixture

Prose mentioning - [ ] 9.9 mid-sentence must not count as a task.

## 1. Group one

- [x] 1.1 done thing
      a continuation line, which is not a task
- [x] 1.2 another done thing
- [ ] 1.3 pending thing

## 2. Group two

- [ ] 2.1 later thing
* [ ] R1.4 a review fix, under a star bullet
`,
)

/** A sibling artifact that exists and carries task-shaped checkboxes. See the basename test. */
writeFileSync(DESIGN, "# Design — fixture\n\n- [ ] 1.1 not a task list\n- [x] 9.9 nor this\n")

type Todo = { content: string; status: string }

const todo = (content: string, status = "pending"): Todo => ({ content, status })

/** The mirror `wf-implement-change` step 3 seeds for this fixture when nothing has been done yet. */
const seeded = () => [todo("1.1 done thing"), todo("1.2 another"), todo("1.3 pending"), todo("2.1 later"), todo("R1.4 fix")]

/** The same mirror once group 1 is finished — which is what agreement with the fixture looks like. */
const inSync = () => [
  todo("1.1 done thing", "completed"),
  todo("1.2 another", "completed"),
  todo("1.3 pending"),
  todo("2.1 later"),
  todo("R1.4 fix"),
]

const UNCHANGED = "PATCH"

type Hook = (event: any) => Promise<void>

/** load runs the plugin's setup over a stub context, and returns the two hooks it registered. */
async function load(directory = "/nowhere") {
  const hooks: Record<string, Hook> = {}
  const domain = { hook: async (name: string, hook: Hook) => void (hooks[name] = hook) }

  await plugin.setup({ location: { directory }, tool: domain, session: domain } as never)

  return { after: hooks["execute.after"]!, context: hooks["context"]! }
}

/** call reports one finished tool call to the plugin, and returns the result text the model would see. */
async function call(after: Hook, tool: string, input: unknown, over: Record<string, unknown> = {}) {
  const event = { tool, sessionID: "ses_1", input, status: "completed", result: { content: UNCHANGED }, ...over }
  await after(event)

  return event.result.content as string
}

/** run writes a todo list, then drives one edit, and reports the result text the model would have seen. */
async function run(todos: Todo[], path = TASKS, tool = "edit") {
  const { after } = await load()
  await call(after, "todowrite", { todos })

  return { text: await call(after, tool, { path }) }
}

describe("the drift it reports", () => {
  // Fails without the `stale` comparison: drop it and this reports nothing.
  test("a checkbox that moved while its todo stayed open", async () => {
    const { text } = await run([todo("1.1 done thing"), todo("1.2 another", "in_progress"), todo("1.3 pending")])

    expect(text).toContain("ticked in the file, todo still open: 1.1, 1.2")
  })

  // Fails without the `absent` comparison.
  test("an unticked task with no todo at all", async () => {
    const { text } = await run([todo("1.1 x", "completed"), todo("1.2 x", "completed"), todo("1.3 pending")])

    expect(text).toContain("no todo at all: 2.1, R1.4")
  })

  // Fails without the `early` comparison.
  test("a todo closed ahead of its checkbox, which also blocks the group commit", async () => {
    const { text } = await run([...inSync().slice(0, 2), todo("1.3 pending", "completed"), todo("2.1 later"), todo("R1.4 fix")])

    expect(text).toContain("todo already closed: 1.3")
  })

  // Fails without "cancelled" in CLOSED: the todo reads as open and nothing is reported.
  test("a cancelled todo counts as closed, since nothing is pending", async () => {
    expect((await run([todo("1.3 pending thing", "cancelled")])).text).toContain("closed: 1.3")
  })

  // Fails without "* [" in checkbox's bullet list: R1.4 stops being seen as a task.
  test("a star bullet is a task", async () => {
    expect((await run([todo("1.1 x", "completed"), todo("1.2 x", "completed"), todo("1.3 p")])).text).toContain("R1.4")
  })
})

describe("the silence, which is the whole design", () => {
  // Fails without the `stale + absent + early === 0` guard: every edit reports something, and a
  // reminder that fires when nothing is wrong teaches the reader to skip it.
  test("agreement says nothing", async () => {
    expect((await run(inSync())).text).toBe(UNCHANGED)
  })

  // Fails without the `mirror.length === 0` guard.
  test("todos that are not a task mirror are not a task mirror", async () => {
    expect((await run([todo("Write the plugin"), todo("Verify it")])).text).toBe(UNCHANGED)
  })

  // Fails without the same guard: an empty list is /wf-propose writing the file, not apply drift.
  test("an empty todo list is a session that is not applying", async () => {
    expect((await run([])).text).toBe(UNCHANGED)
  })

  // Fails without checkbox's line-start anchoring AND its `]` check — mutating either alone is
  // masked by the other, so the proof is removing both: `indexOf(bullet)` with no `]` check
  // reports the preamble's 9.9 as an unticked task.
  test("a checkbox mid-sentence is prose", async () => {
    expect((await run(inSync())).text).not.toContain("9.9")
  })

  // Fails without the EDIT_TOOLS set.
  test("a tool that did not write the file", async () => {
    expect((await run(seeded(), TASKS, "read")).text).toBe(UNCHANGED)
  })

  /*
   * Fails without the basename check — but only because design.md exists and carries checkboxes.
   * The first version of this test pointed at a path that did not exist, so it passed with the
   * guard removed: the read threw and the catch swallowed it. It was asserting the error handling,
   * under the name of the scope check. The todo has to disagree with design.md for the same reason.
   */
  test("a sibling artifact that merely looks like a task list", async () => {
    expect((await run([todo("9.9 nor this")], DESIGN)).text).toBe(UNCHANGED)
  })

  // Fails without the try/catch: the read rejects and the unhandled rejection fails the edit that
  // the hook is attached to, which is the work.
  test("an unreadable file costs the reminder and nothing else", async () => {
    expect((await run(seeded(), join(dir, "absent", "tasks.md"))).text).toBe(UNCHANGED)
  })

  // Fails without the status gate: a rejected todowrite replaces the list the session really has.
  test("a failed call changes nothing", async () => {
    const { after } = await load()
    await call(after, "todowrite", { todos: inSync() })
    await call(after, "todowrite", { todos: seeded() }, { status: "error" })

    expect(await call(after, "edit", { path: TASKS })).toBe(UNCHANGED)
  })
})

describe("how a tool names the file and returns its result", () => {
  /*
   * Fails without resolving against the project's directory: the server's own working directory is
   * not the project's, the read throws, and the catch turns the plugin silent on every relative path.
   */
  test("a path relative to the project is resolved against it", async () => {
    const { after } = await load(dir)
    await call(after, "todowrite", { todos: [todo("1.1 done")] })

    expect(await call(after, "edit", { path: "changes/mirror-fixture/tasks.md" })).toContain("todo still open: 1.1")
  })

  // Fails without "patch" in EDIT_TOOLS, or if its path is looked for in a `path` argument.
  test("a patch names it in a header line", async () => {
    const { after } = await load(dir)
    await call(after, "todowrite", { todos: [todo("1.1 done")] })
    const patchText = "*** Begin Patch\n*** Update File: changes/mirror-fixture/tasks.md\n@@\n-a\n+b\n*** End Patch"

    expect(await call(after, "patch", { patchText })).toContain("todo still open: 1.1")
  })

  // Fails if the report is concatenated onto a list of content parts: the model sees "[object Object]".
  test("a result made of parts gains a part and keeps the others", async () => {
    const { after } = await load()
    await call(after, "todowrite", { todos: seeded() })
    const parts = [{ type: "text", text: UNCHANGED }]
    const content = (await call(after, "edit", { path: TASKS }, { result: { content: parts } })) as unknown as typeof parts

    expect(content).toHaveLength(2)
    expect(content[0]).toEqual(parts[0]!)
    expect(content[1]!.text).toContain("todo still open: 1.1, 1.2")
  })
})

/**
 * runSkill drives the skill-load hook and reports the skill text the model would have seen.
 *
 * `wf-implement-change` is the default because it is the skill whose failure prompted this: a
 * session that loads it and starts on the previous session's list.
 */
async function runSkill(todos: Todo[], id = "wf-implement-change") {
  const { after } = await load()
  await call(after, "todowrite", { todos })

  return { text: await call(after, "skill", { id }) }
}

describe("the list it states when a workflow skill loads", () => {
  // Fails without the skill branch in tool.execute.after: nothing is appended at all.
  test("every todo is stated with its status", async () => {
    const { text } = await runSkill(inSync())

    expect(text).toContain("1.1 done thing")
    expect(text).toContain("completed")
    expect(text).toContain("2.1 later")
    expect(text).toContain("pending")
  })

  /*
   * Fails without the empty-list branch: with `todos.length === 0` falling through to the loop,
   * the block is emitted with no lines and says nothing a reader can act on.
   *
   * Silence is wrong here, which is the one place this hook differs from the edit-time one. An
   * empty list is an obligation for /wf-implement (step 3 has not run) and correct for
   * /wf-archive (the change is gone), and the plugin cannot tell which — so it reports the fact
   * and lets the reader judge.
   */
  test("an empty list is stated as empty rather than passed over", async () => {
    expect((await runSkill([])).text).toContain("empty")
  })

  /*
   * A stage is a fresh session, so this is the ordinary case: nothing written yet, and the tool there
   * to write it with. Fails without the `TODO_TOOL in event.tools` fallback, which is also what tells
   * it apart from the session below.
   */
  test("a session that has written no list yet is told it is empty", async () => {
    const { after, context } = await load()
    await context({ sessionID: "ses_1", messages: [], tools: { todowrite: {} } })

    expect(await call(after, "skill", { id: "wf-implement-change" })).toContain("empty")
  })

  // Fails if a session with todos switched off is treated as having an empty list.
  test("a session with no todowrite is told nothing", async () => {
    const { after, context } = await load()
    await context({ sessionID: "ses_1", messages: [], tools: {} })

    expect(await call(after, "skill", { id: "wf-implement-change" })).toBe(UNCHANGED)
  })

  // Fails without the WORKFLOW_SKILL prefix test.
  test("a skill outside the workflow is not a workflow skill", async () => {
    expect((await runSkill(inSync(), "ast-grep")).text).toBe(UNCHANGED)
  })

  /*
   * Fails if the skill branch reuses the edit branch's TASK_ID filter.
   *
   * At skill load there is no task file to join against, so an identifier has nothing to be a join
   * key *for* — and an unlabelled todo is precisely what a stale list looks like when the previous
   * session was doing something other than applying. Filtering here would hide the case the hook
   * exists to surface.
   */
  test("a todo carrying no task identifier is stated too", async () => {
    const { text } = await runSkill([todo("Write the plugin"), todo("Verify it", "completed")])

    expect(text).toContain("Write the plugin")
    expect(text).toContain("Verify it")
  })

  // Fails without the prefix anchor (`/^wf-/` → `/wf-/`): a skill merely containing the prefix
  // would be treated as a workflow skill.
  test("the prefix is anchored at the start of the name", async () => {
    expect((await runSkill(inSync(), "not-wf-implement-change")).text).toBe(UNCHANGED)
  })
})

describe("a full-sized task list", () => {
  /*
   * 68 tasks over 8 groups, with continuation lines, backticks and em-dashes, and exactly one task
   * left unticked at 8.3 — the shape of a real completed change rather than a three-line fixture.
   * The scale is the point: `absent` is computed from unticked tasks alone, and with 67 ticked
   * tasks carrying no todo, a mistake there is 67 phantom reports rather than one.
   *
   * Generated rather than read from a real change: an active change is ticked by other sessions
   * while the test runs, and any change at all is a host-project file the bundle must not depend
   * on.
   */
  const BIG_DIR = join(dir, "changes", "full-sized-fixture")
  const BIG = join(BIG_DIR, "tasks.md")

  mkdirSync(BIG_DIR, { recursive: true })

  writeFileSync(
    BIG,
    (() => {
      const lines = ["# Tasks — full-sized fixture", ""]
      let n = 0

      for (let group = 1; group <= 8; group++) {
        lines.push(`## ${group}. Group ${group}`, "")

        for (let task = 1; task <= (group === 8 ? 5 : 9); task++) {
          n++
          const id = `${group}.${task}`
          const done = id === "8.3" ? " " : "x"

          lines.push(`- [${done}] ${id} do the \`thing\` — with an em-dash and a continuation`)
          lines.push(`      that wraps onto a second line, as a real task list does`)
        }

        lines.push("")
      }

      // The count the comment above claims, asserted rather than trusted.
      if (n !== 68) throw new Error(`fixture generated ${n} tasks, expected 68`)

      return lines.join("\n")
    })(),
  )

  test("a mirror lagging its committed checkboxes is reported", async () => {
    const { text } = await run([todo("1.1 do the thing"), todo("8.3 do the thing")], BIG)

    expect(text).toContain("ticked in the file, todo still open: 1.1")
    expect(text).not.toContain("8.3")
  })

  /*
   * The resumed-session case, and the reason `absent` is computed from unticked tasks alone: step 3
   * seeds one todo per *unticked* task, so the 67 ticked ones having no todo is correct and must
   * not be reported.
   */
  test("a correctly seeded resumed session is silent", async () => {
    expect((await run([todo("8.3 do the thing")], BIG)).text).toBe(UNCHANGED)
  })
})

/** The conversation as it stands before the plugin sees it. */
const PROMPT = { role: "user", content: [{ type: "text", text: "implement it" }] }

/** One earlier `todowrite`, as a resumed conversation carries it. */
const wrote = (todos: Todo[]) => ({
  role: "assistant",
  content: [{ type: "tool-call", id: "c", name: "todowrite", input: { todos } }],
})

/**
 * driver builds one plugin instance and exposes the ways a session reaches it: a tool call that may
 * carry a candidate path, a `todowrite`, and a model request.
 *
 * One instance per driver matters — the session cache lives inside `setup`, so sharing an instance
 * across tests would let one test's session leak into the next.
 */
async function driver() {
  const { after, context } = await load()

  return {
    /** A tool call the session made, from which a candidate `tasks.md` path may be recorded. */
    saw: (tool: string, input: unknown, id = "ses_1") => call(after, tool, input, { sessionID: id }),

    /** The session writing its list. */
    updated: (todos: Todo[], id = "ses_1") => call(after, "todowrite", { todos }, { sessionID: id }),

    /** One model request. Returns the text of whatever the plugin added after the conversation. */
    request: async (id = "ses_1", history: unknown[] = [PROMPT]) => {
      const system = [{ type: "text", text: "You are OpenCode." }]
      const event = { sessionID: id, system: [...system], messages: [...history], tools: { todowrite: {} } }
      await context(event)

      // Every request in this suite checks what the prompt cache depends on: the system prompt and
      // the conversation so far are untouched, and anything added comes after them.
      expect(event.system).toEqual(system)
      expect(event.messages.slice(0, history.length)).toEqual(history)

      return event.messages.slice(history.length).map((m) => (m as typeof PROMPT).content[0]!.text)
    },
  }
}

/** The mirror that agrees with the ACTIVE fixture: 1.1 done, the other two still to do. */
const agreeing = () => [todo("1.1 done", "completed"), todo("1.2 pending"), todo("2.1 later")]

describe("the drift it restates on every request", () => {
  // Fails without the todowrite branch, or if the cache is not keyed by session.
  test("the cache is fed by todowrite and keyed by session", async () => {
    const d = await driver()
    await d.updated([todo("1.1 done"), todo("1.2 pending"), todo("2.1 later")])
    await d.saw("read", { path: ACTIVE })
    await d.saw("read", { path: ACTIVE }, "ses_2")

    expect((await d.request("ses_1")).join("\n")).toContain("1.1")
    // ses_2 never wrote a list.
    expect(await d.request("ses_2")).toEqual([])
  })

  /*
   * Fails without reading the conversation: after a restart the plugin has seen no todowrite, so a
   * resumed session is silent however wrong its list is. Fails too if the first call is taken
   * instead of the last.
   */
  test("a resumed session's list comes from its conversation, latest first", async () => {
    const d = await driver()
    await d.saw("read", { path: ACTIVE })
    const stale = [todo("1.1 done"), todo("1.2 pending"), todo("2.1 later")]

    expect((await d.request("ses_1", [PROMPT, wrote(agreeing()), wrote(stale)])).join("\n")).toContain("1.1")
  })

  // Fails if the conversation is read on every request: a list written since is overruled by an older
  // one, or lost when compaction drops the call that wrote it.
  test("a list this plugin saw written is not overruled by the conversation", async () => {
    const d = await driver()
    await d.updated(agreeing())
    await d.saw("read", { path: ACTIVE })

    expect(await d.request("ses_1", [PROMPT, wrote([todo("1.1 done")])])).toEqual([])
  })

  // Fails without the string check in `argument`, together with the try: the scraper throws on a
  // number and the tool call fails with it. Either one alone hides the loss of the other.
  test("a non-string path argument is ignored rather than thrown on", async () => {
    const d = await driver()
    await d.updated(agreeing())

    expect(await d.saw("read", { path: 123 })).toBe(UNCHANGED)
  })

  /*
   * Fails without `if (!found) return undefined` in candidate: `String.match` answers null when
   * nothing matches, `null.reverse()` throws, and since the scraper runs before the report inside
   * the hook's try that throw abandons the rest of the body — so the edit-time drift report is
   * silently suppressed for the very edit that caused the drift.
   *
   * Every ordinary file a session touches takes this path, and this is the named test for it: the
   * 12 edit-time tests also go red, but only because their fixture path happens to carry no
   * `changes/` segment, which is incidental rather than a statement of the claim.
   */
  test("an ordinary path records no candidate and does not suppress the edit-time report", async () => {
    const d = await driver()
    await d.updated(agreeing())
    expect(await d.saw("read", { path: "/Users/x/project/src/main.go" })).toBe(UNCHANGED)

    // No candidate was recorded, so the per-request hook stays silent...
    expect(await d.request()).toEqual([])
    // ...and the edit-time hook still reports on a real task file.
    expect((await run(seeded(), TASKS)).text).toContain("ticked in the file, todo still open")
  })

  /*
   * Fails without the SCANNED restriction: any tool carrying a matching `path` sets the
   * candidate. A `grep` or `glob` call is *searching for* a task file rather than handling one, so
   * letting it set the candidate points the comparison at a file the session never opened —
   * plausibly a different change's.
   */
  test("a tool outside the scanned set does not set the candidate", async () => {
    const d = await driver()
    await d.updated([todo("1.1 done"), todo("1.2 pending"), todo("2.1 later")])
    await d.saw("grep", { path: ACTIVE })

    expect(await d.request()).toEqual([])
  })

  /*
   * Fails without the try around the hook body: the throw escapes, this rejects, and the tool
   * call fails with it.
   *
   * A throwing property getter is the only way to reach a throw inside the scraper now that its two
   * internal checks hold, and it is what makes the wrapper provable rather than assumed.
   */
  test("a hostile argument costs the reminder and not the tool call", async () => {
    const d = await driver()
    const hostile = {
      get path(): string {
        throw new Error("boom")
      },
    }

    expect(await d.saw("read", hostile)).toBe(UNCHANGED)
  })

  // Fails without the labelled-mirror gate: an unrelated session's todos get compared to whatever
  // task file it happened to read, and every unticked task is reported as absent.
  test("a session whose todos are not a task mirror is left alone", async () => {
    const d = await driver()
    await d.updated([todo("Write the plugin"), todo("Verify it")])
    await d.saw("read", { path: ACTIVE })

    expect(await d.request()).toEqual([])
  })

  // Pins behaviour rather than a guard: with no path the read throws, and the catch says nothing too.
  test("labelled todos with no task file in hand say nothing", async () => {
    const d = await driver()
    await d.updated([todo("1.1 done")])

    expect(await d.request()).toEqual([])
  })

  // Fails without `shell` in the tools scanned, or without scanning the command text rather than a
  // path argument. wf-implement-change step 2 says "read all of them" without saying how, and
  // `cat changes/<name>/tasks.md` is a legal reading of that instruction.
  test.each([
    ["read", { path: ACTIVE }],
    ["edit", { path: ACTIVE }],
    ["write", { path: ACTIVE }],
    ["patch", { patchText: `*** Update File: ${ACTIVE}` }],
    ["shell", { command: `sed -n '1,5p' ${ACTIVE}` }],
  ])("a candidate path is recorded from %s", async (tool, args) => {
    const d = await driver()
    await d.updated([todo("1.1 done"), todo("1.2 pending"), todo("2.1 later")])
    await d.saw(tool, args)

    expect((await d.request()).join("\n")).toContain("1.1")
  })

  /*
   * Fails without the `changes/archive/` rejection. This is the permanent false positive: an
   * archived task file is entirely ticked, so every open todo reads as `stale` on every request
   * until the session ends. The plugin's own test fixtures read an archived file, and a review
   * session reading one for reference is ordinary.
   */
  test("an archived task file is never a candidate", async () => {
    const d = await driver()
    await d.updated(agreeing())
    await d.saw("read", { path: ARCHIVED })

    expect(await d.request()).toEqual([])
  })

  /*
   * Fails if the archived path is rejected by taking the last match and testing it, rather than by
   * skipping archived matches while scanning backwards.
   *
   * Both readings agree when the two paths arrive in separate tool calls, which is why the test
   * above cannot tell them apart. They diverge when one command names both and the archived one is
   * last: "take the last, reject if archived" records nothing and the session goes blind, where
   * skipping finds the active file behind it.
   */
  test("an active path is found behind an archived one in the same command", async () => {
    const d = await driver()
    await d.updated([todo("1.1 done"), todo("1.2 pending"), todo("2.1 later")])
    await d.saw("shell", { command: `diff ${ACTIVE} ${ARCHIVED}` })

    expect((await d.request()).join("\n")).toContain("todo still open: 1.1")
  })

  // Fails if a later archive path overwrites the candidate rather than being ignored: the session
  // would start reporting against the archived file mid-run.
  test("an archived path does not displace an active one already seen", async () => {
    const d = await driver()
    await d.updated(agreeing())
    await d.saw("read", { path: ACTIVE })
    await d.saw("read", { path: ARCHIVED })

    // Still agreeing with the ACTIVE fixture, so still silent. Against ARCHIVED it would report
    // 1.2 and 2.1 as stale.
    expect(await d.request()).toEqual([])
  })

  // Fails without the `stale + absent + early === 0` short circuit.
  test("agreement adds nothing to the request", async () => {
    const d = await driver()
    await d.updated(agreeing())
    await d.saw("read", { path: ACTIVE })

    expect(await d.request()).toEqual([])
  })

  // Fails without the push: the disagreement is computed and then dropped.
  test("a stale mirror is reported, and reported again on the next request", async () => {
    const d = await driver()
    await d.updated([todo("1.1 done"), todo("1.2 pending"), todo("2.1 later")])
    await d.saw("read", { path: ACTIVE })

    const first = await d.request()
    expect(first).toHaveLength(1)
    expect(first[0]).toContain("ticked in the file, todo still open: 1.1")

    // Ignoring it is not a one-time decision — the obligation recurs until the list is fixed.
    const second = await d.request()
    expect(second).toHaveLength(1)
    expect(second[0]).toContain("1.1")
  })

  /*
   * The window `wf-implement-change` step 4 opens, pinned deliberately.
   *
   * The loop ticks the checkbox and marks the todo `completed` as two separate tool calls, and each
   * step of a tool loop is its own LLM request — so between them the state is genuinely stale and
   * this fires on a session doing everything right. Accepted rather than suppressed, because the
   * block's instruction is exactly the call the loop is about to make. Suppressing it would need a
   * settle delay, which is state this hook would then have to be trusted to get right.
   *
   * Fails if a settle delay or a "recently edited" exemption is ever added: this stops reporting.
   */
  test("the tick-then-todowrite window does report, by choice", async () => {
    const d = await driver()
    await d.updated([todo("1.1 done", "in_progress"), todo("1.2 pending"), todo("2.1 later")])
    await d.saw("read", { path: ACTIVE })

    expect((await d.request()).join("\n")).toContain("todo still open: 1.1")
  })

  /*
   * Fails without the try/catch around the read. /wf-archive moves the change with `git mv`, so a
   * session that archives and then takes another turn holds a candidate path that no longer
   * resolves.
   */
  test("a task file moved out from under the session says nothing", async () => {
    const d = await driver()
    await d.updated(agreeing())
    await d.saw("read", { path: GONE })

    expect(await d.request()).toEqual([])
  })

  /*
   * Fails without the try/catch around the whole body — the highest-consequence guard here. The
   * edit-time hook can only spoil one edit; this one sits on every request in every session, so an
   * unhandled rejection breaks the conversation rather than the reminder.
   */
  test("a conversation it cannot read costs the report and not the request", async () => {
    const { context } = await load()

    await expect(context({ sessionID: "ses_1", messages: [null], tools: {} })).resolves.toBeUndefined()
  })

  // Fails if the two blocks are worded alike: a reader cannot tell which hook fired, and the two
  // report at different moments for different reasons.
  test("its wording is distinguishable from the edit-time comment", async () => {
    const d = await driver()
    await d.updated([todo("1.1 done"), todo("1.2 pending"), todo("2.1 later")])
    await d.saw("read", { path: ACTIVE })

    const block = (await d.request())[0]!
    // The edit-time hook emits an HTML comment into a tool result; this is a message of its own.
    expect(block).not.toContain("<!--")
    expect(block).toContain("every request")
    // It arrives in the user's role, so it has to say it is not the user.
    expect(block).toContain("not a message from the user")
  })
})
