/**
 * TC ID helper for Vitest and Jest.
 *
 * Recording happens at REGISTRATION time (not when the test body runs), so
 * `test.skip` / `test.skipIf` / `test.todo` / fixture-failure cases still
 * register the TC mapping.
 *
 * ## Setup
 *
 *     // <project>/test/<your>.test.ts:
 *     import { test, describe } from 'vitest'              // or '@jest/globals'
 *     import { createTcSuite, tc } from './tc'
 *     const { tcTest, tcDescribe } = createTcSuite(test, describe)
 *
 *     tcDescribe('Auth', () => {
 *       tcTest('TC-SY-001', 'login success', () => { expect(...).toBe(...) })
 *       tcTest(['TC-SY-001', 'TC-SY-002'], 'bulk partial', () => { ... })
 *       tcTest.skip('TC-SY-003', 'wip', () => { ... })
 *       tcTest.skipIf(!process.env.LIVE)('TC-SY-004', 'live only', () => { ... })
 *       tcTest.only('TC-SY-005', 'focused', () => { ... })
 *       tcTest.todo('TC-SY-006', 'pending')
 *       tcTest.concurrent('TC-SY-007', 'parallel', () => { ... })
 *       tcTest.each([1,2,3])('TC-SY-008', 'row %s', (n) => { ... })
 *       tcTest('TC-SY-009', 'with timeout', () => { ... }, 5000)
 *       tcTest('TC-SY-010', 'with options', { timeout: 3000 }, () => { ... })
 *     })
 *
 *     // top-level (no surrounding describe)
 *     tcTest('TC-SY-011', 'standalone', () => { ... })
 *
 * Use `tcDescribe` (not plain `describe`), so that the helper knows the full
 * name of a test: "Auth > login success" in Vitest, "Auth login success" in
 * Jest. gen_report.py looks for the test file and this name in the JUnit XML.
 *
 * For TC IDs computed at runtime (rare — derived from test input), the
 * in-body `tc(...)` form is exported below; it records only when the body
 * runs, so skipped tests are not covered via that path.
 *
 * In Playwright this helper does not work. Name the case in the test itself:
 * `test('login', { annotation: { type: 'tc', description: 'TC-SY-001' } }, ...)`
 *
 * Set `TC_SIDECAR_STRICT=1` in CI, so that a link that cannot be recorded
 * fails the test (otherwise a permission/disk error leaves its case untested).
 *
 * Each registration appends one JSONL line to `test/results/tc-map.jsonl` in
 * the folder of the unit (override via `TC_SIDECAR`). The Makefile `test`
 * target truncates the sidecar before each run.
 */

import { appendFileSync, existsSync, mkdirSync } from 'node:fs'
import { dirname, relative, resolve } from 'node:path'
import { format, inspect } from 'node:util'

// Shape of Vitest/Jest's `test` function. Methods are optional so Jest
// (which lacks .skipIf / .runIf / .fails) still type-checks against the
// factory; runtime fallbacks handle missing methods.
interface RunnerTest {
  (...args: any[]): unknown
  skip: (...args: any[]) => unknown
  only: (...args: any[]) => unknown
  todo?: (...args: any[]) => unknown
  concurrent?: (...args: any[]) => unknown
  fails?: (...args: any[]) => unknown
  skipIf?: (cond: boolean) => (...args: any[]) => unknown
  runIf?: (cond: boolean) => (...args: any[]) => unknown
  each?: (table: any) => (...args: any[]) => unknown
}

type RunnerDescribe = (name: string, cb: () => void) => unknown

const startFolder = process.cwd() // read here, because a test can change the working directory

/** The file that gen_report.py reads. A relative path starts in the folder of the unit. That is
 *  the nearest folder that has test/.report-config.json, going up from the folder in which the
 *  test runner was started. If there is none, the path starts where the runner was started. */
function sidecarPath(): string {
  const path = process.env.TC_SIDECAR || 'test/results/tc-map.jsonl'
  let folder = startFolder
  while (!existsSync(resolve(folder, 'test/.report-config.json'))) {
    if (folder === dirname(folder)) return resolve(startFolder, path)
    folder = dirname(folder)
  }
  return resolve(folder, path) // an absolute path stays as it is
}

/** What Vitest or Jest knows about the test file that it is running. */
function runner() {
  const vitest = (globalThis as any).__vitest_worker__
  const jest = (globalThis as any)[Symbol.for('$$jest-matchers-object')]?.state
  if (vitest?.filepath) {
    // In the JUnit XML, the path of the file starts at the root of the whole run. A project of a
    // larger run has a name, and only knows its own root.
    const config = vitest.config
    const root: string = config && !config.name ? config.root : startFolder
    return { name: 'vitest', state: vitest, root, file: relative(root, vitest.filepath), separator: ' > ' }
  }
  if (jest?.testPath) {
    return { name: 'jest', state: jest, root: startFolder, file: relative(startFolder, jest.testPath), separator: ' ' }
  }
  return undefined
}

function strict(): boolean {
  return ['1', 'true', 'yes'].includes((process.env.TC_SIDECAR_STRICT ?? '').toLowerCase())
}

function notLinked(ids: string[], reason: string): void {
  const message = `${ids.join(', ')} is not linked to a test: ${reason}`
  if (strict()) throw new Error(message)
  console.warn(message)
}

/** The links that are written, each as a test and one of its IDs. */
const linked = new Set<string>()

/** Write the link of the test with these names: those of its groups, then its own.
 *
 *  A test that names a case again in its body, or runs again, gets no second link: gen_report.py
 *  would take it for the link of another test with the same name. */
function record(names: string[] | undefined, ids: string[], inBody = false): void {
  if (ids.length === 0) return
  const running = runner()
  if (!running) return notLinked(ids, 'neither Vitest nor Jest runs this file. For Playwright, see the top of tc.ts')
  if (!names) return notLinked(ids, 'no test is running, or several at the same time')
  const test = `${running.file}::${names.join(running.separator)}`
  const sameForm = ids.map((id) => id.replace(/_/g, '-')) // for gen_report.py, TC_SY_001 is TC-SY-001
  const newIds = inBody ? sameForm.filter((id) => !linked.has(`${test} ${id}`)) : sameForm
  if (newIds.length === 0) return
  for (const id of newIds) linked.add(`${test} ${id}`)
  const path = sidecarPath()
  try {
    mkdirSync(dirname(path), { recursive: true })
    appendFileSync(path, JSON.stringify({ test, root: running.root, tc_ids: newIds }) + '\n', 'utf-8')
  } catch (err) {
    if (strict()) throw err
    // best-effort fallback (default)
  }
}

function normaliseIds(ids: string | string[]): string[] {
  return Array.isArray(ids) ? ids.filter(Boolean) : ids ? [ids] : []
}

/** A title can be a class or a function too. The runner takes its name. */
function nameOf(title: unknown): string {
  return typeof title === 'function' ? title.name : String(title)
}

/** Fill in the title of a row: `%s` and the like, `$key` and `$key.key` if the first value is an
 *  object, `$0` for the first value and `$1` for the second, and the number of the row, from 0 for
 *  `%#` and `$#`, from 1 for `%$`. */
function fillIn(title: string, values: any[], index: number): string {
  let next = 0
  return title.replace(/%[sdifjoOp%#$]|\$#|\$\w+(?:\.\w+)*/g, (part) => {
    if (part === '%%') return '%'
    if (part === '%#' || part === '$#') return String(index)
    if (part === '%$') return String(index + 1)
    if (part.startsWith('$')) {
      const source = /^\$\d/.test(part) ? values : typeof values[0] === 'object' ? values[0] : undefined
      const value = part.slice(1).split('.').reduce((object, key) => object?.[key], source)
      return value === undefined ? part : typeof value === 'string' ? value : inspect(value)
    }
    if (next === values.length) return part
    const value = values[next++]
    return part === '%p' ? inspect(value) : format(part, value)
  })
}

/**
 * Build a tcTest + tcDescribe pair bound to the user's runner globals.
 * Use this in test files so describes can be tracked at collection time.
 */
export function createTcSuite(testFn: RunnerTest, describeFn?: RunnerDescribe) {
  // The names of the groups around the test that is being registered.
  let groups: string[] = []

  function tcDescribe(name: string, cb: () => void): unknown {
    // Vitest calls `cb` later, when the group around it may be finished. So look at `groups` now.
    const names = [...groups, nameOf(name)]
    const inside = (): unknown => {
      const before = groups
      const leave = () => { groups = before }
      let result: unknown
      groups = names
      try {
        result = cb()
      } finally {
        if (!(result instanceof Promise)) leave()
      }
      return result instanceof Promise ? result.finally(leave) : result
    }
    return describeFn ? describeFn(name, inside) : inside()
  }

  // Variadic forwarder: tcTest(ids, ...args) → testFn(...args). The first
  // element of `args` MUST be the test name; everything after passes
  // through unchanged, so all runner overloads work:
  //   test(name, fn)
  //   test(name, fn, timeout)            // Vitest/Jest both support
  //   test(name, options, fn)             // Vitest: { timeout, retry, concurrent, ... }
  //   test.concurrent(name, fn)           // → tcTest.concurrent(ids, name, fn)
  //   test.each(table)(name, fn)          // → tcTest.each(table)(ids, name, fn)
  function recordAndForward(method: any, ids: string | string[], args: any[]): unknown {
    record([...groups, nameOf(args[0])], normaliseIds(ids))
    return method(...args)
  }

  function wrap(ids: string | string[], ...args: any[]): unknown {
    return recordAndForward(testFn, ids, args)
  }
  wrap.skip = function(ids: string | string[], ...args: any[]): unknown {
    return recordAndForward(testFn.skip, ids, args)
  }
  wrap.only = function(ids: string | string[], ...args: any[]): unknown {
    return recordAndForward(testFn.only, ids, args)
  }
  wrap.todo = function(ids: string | string[], ...args: any[]): unknown {
    // jest-junit reports a todo test as passed, and its case would count as passed too.
    if (runner()?.name === 'jest') return recordAndForward(testFn.skip, ids, [args[0], () => {}])
    return recordAndForward(testFn.todo, ids, args)
  }
  wrap.concurrent = function(ids: string | string[], ...args: any[]): unknown {
    // Jest doesn't always expose .concurrent at top-level; fall back to test.
    return recordAndForward(testFn.concurrent ?? testFn, ids, args)
  }
  wrap.fails = function(ids: string | string[], ...args: any[]): unknown {
    // Vitest's expect-failure marker; on Jest, no-op fallback to test.
    return recordAndForward(testFn.fails ?? testFn, ids, args)
  }
  /** tcTest.skipIf(cond)(ids, ...args). Vitest: testFn.skipIf(cond). Jest fallback: branch on cond. */
  wrap.skipIf = function(cond: boolean) {
    return function(ids: string | string[], ...args: any[]): unknown {
      if (typeof testFn.skipIf === 'function') return recordAndForward(testFn.skipIf(cond), ids, args)
      return recordAndForward(cond ? testFn.skip : testFn, ids, args)
    }
  }
  /** tcTest.runIf(cond)(ids, ...args). Vitest equivalent of `skipIf(!cond)`. */
  wrap.runIf = function(cond: boolean) {
    return function(ids: string | string[], ...args: any[]): unknown {
      if (typeof testFn.runIf === 'function') return recordAndForward(testFn.runIf(cond), ids, args)
      return recordAndForward(cond ? testFn : testFn.skip, ids, args)
    }
  }
  /**
   * Parameterized: tcTest.each(table)(ids, title, fn).
   *
   * Registers one test for each row and fills in its title. Vitest and Jest
   * would fill it in too, but each in its own way, and then nobody could tell
   * which name the test has in the JUnit XML.
   *
   * All rows share the same TC IDs by design; for row-specific TC mapping,
   * register each row individually via plain `tcTest(ids, name, fn)`.
   */
  wrap.each = function(table: any) {
    if ('raw' in table) throw new Error('tcTest.each: pass an array of rows, not a template string')
    return function(ids: string | string[], title: string, ...args: any[]): unknown {
      if (table.length === 0) return testFn.each?.(table)(title, ...args)
      const spread = table.every(Array.isArray)
      table.forEach((row: any, index: number) => {
        const values = spread ? row : [row]
        const forRow = (arg: any) => {
          if (typeof arg !== 'function') return arg // options or timeout
          const wantsDone = runner()?.name === 'jest' && arg.length > values.length
          return wantsDone ? (done: unknown) => arg(...values, done) : () => arg(...values)
        }
        wrap(ids, fillIn(nameOf(title), values, index), ...args.map(forRow))
      })
      return undefined
    }
  }

  return { tcTest: wrap, tcDescribe }
}

/** Back-compat: just the tcTest factory, for tests outside of groups. In a group, the link does
 *  not find its test, because the helper does not know the name of the group. */
export function createTcTest(testFn: RunnerTest) {
  return createTcSuite(testFn, undefined).tcTest
}

/** The names of the test that is running, or undefined if that is not clear. */
function runningTest(): string[] | undefined {
  const running = runner()
  if (running?.name === 'vitest') {
    let task = running.state.current
    // Of tests that run at the same time, Vitest names only one, and not always the right one.
    if (task?.type !== 'test' || task.concurrent) return undefined
    const names: string[] = []
    for (; task?.name; task = task.suite) names.unshift(task.name)
    return names
  }
  const name = running?.state.currentConcurrentTestName?.() ?? running?.state.currentTestName
  return name && [name]
}

/** In-body form for runtime-computed TC IDs. Skipped tests are not registered
 *  via this path — use the wrapper for those. Do not call it in `test.concurrent`:
 *  Vitest does not say which of these tests is running, and Jest before 29.6 gives
 *  the name of another one. Tests that call it need different full names, because the
 *  helper knows a running test only by its name. */
export function tc(...ids: string[]): void {
  record(runningTest(), ids, true)
}
