# Node.js and TypeScript Architecture Playbook

Read this page when you decide how a Node.js or TypeScript program is divided: a service, a worker, a command-line tool, or the long-lived host process of a desktop application. It helps you decide where a module ends, which module owns a piece of state, which way dependencies point, and what may happen between two steps.

The sections follow the order in which the decisions come up. Each one says how to decide, shows a mistake, and says how to check the result in code.

**Take only what the task needs.** The page is a list of questions, not a list of parts to build:

- **A feature in an existing program:** sections 1, 4 and 5 carry the design. Put the feature into the modules that are there, and add a module only for a concept that has no owner yet. Follow the structure and the checks that the repository has. A new import check, a move of existing code or a new layer is a task of its own: mention it in one sentence, and leave it out of the plan unless the feature cannot be built without it.
- **A new program, or a restructuring:** all sections apply, each as far as the size calls for it. A script with one job needs section 1 and perhaps section 4. A tool with a handful of modules needs a clear direction of dependencies, but no `internal/` folders and no import check.
- **Before you finish,** go through the parts of your design and ask for each which sentence of the assignment, or which failure from section 5, needs it. Remove a state, a field, an option or a module that has no answer. This does not concern the limits, deadlines and checks of outside data or permissions that the rules of the repository or of this skill ask for, nor the versions of stored data (section 6).

Three neighboring topics have their own pages:

- The questions that come before any structure (does the main work flow through the design, who decides, who owns it, is it one more patch) are in `product-rd-workflow`, under "Settle the design before its details".
- How to cancel, stream, shut down and limit concurrency in code: `nodejs-service-dev/references/async-lifecycle-and-performance.md`.
- How to write the types that this page asks for: `typescript-dev/references/type-design-and-boundaries.md`.

## 1. Say how long the process lives and what can interrupt it

The shape of the program decides where its state can live. Settle this first, because every later answer depends on it.

| | Service or worker | Command-line tool | Desktop host process |
|---|---|---|---|
| Lives for | days, in several copies | one command | hours, usually one copy |
| Runs at the same time as | other requests, other replicas | a second call of the same command | windows, timers, child processes |
| Ends through | a deploy, a crash | the end of the work, Ctrl+C, a closed pipe | quit, crash, update, shutdown of the computer |
| State that must survive belongs in | the database or the queue | files that the next call reads | a local database or files |

Memory is only a cache of the last row. For each value that the program keeps in memory, write down what happens when the process ends at that moment: it is loaded again, computed again, or lost on purpose. "Lost on purpose" is a good answer if the design says so.

**Mistake:** a service remembers in a `Map` which jobs are running. It works until a second replica starts, or until a deploy empties the map while the jobs still run elsewhere.

**Check:** list every value that outlives one request or one command, whether it is a variable of a module, a field of a long-lived object or a closure. Name for each the answer for a restart and for a second copy of the process.

## 2. Cut modules along decisions, not along steps or file types

A module is worth having if it hides one decision that is hard or likely to change: how a loan becomes overdue, how a backup is stored, how mail is matched to a thread. The steps of a process ("load, check, convert, save") and the kinds of file ("types, utils, services") hide nothing, so one change goes through all of them.

Write the list of modules before you write or move code. For each module, one short entry:

- the concept it stands for, in one sentence without "and"
- the rules that must always hold for it
- its states, and who may change each one
- where the truth is stored
- what it offers to other modules
- the modules it depends on directly

Order the list from the bottom up, so that each module depends only on modules above it in the list.

- **Divide by domain first.** In a small program, one set of layers (entry, use cases, domain, adapters) is enough. When a layer becomes too large to know, divide the program by domain and keep the layers inside each part. A flat `domain/` folder with a hundred files is a layer that was never divided.
- **Split a file that belongs to two modules.** If you cannot say where a file goes, it mixes two concepts. Split it before you move it.
- **Do not create `common`, `shared` or `utils` for things that have an owner.** Put a function in the module whose rule it applies. What remains, such as date arithmetic without any domain rule, is a small leaf module with a real name.
- **A limit on file length does not create modules.** It produces files that are just under the limit and depend on each other everywhere.

**Mistake:** `src/services/`, `src/types/` and `src/utils/`, each with a file for loans. A new loan state touches all three, and any file may import any other.

**Check:** let the history judge the cuts. Take the changes of the last weeks and look for files of different modules that change together again and again, and for an entry that many modules import and that changes often. The first means that one decision is spread over both; the second means that the entry shows too much. Changes that cross module boundaries go together with more defects than changes inside one.

## 3. Give each module one entry, and let a gate watch the edges

TypeScript has no visibility between a file and a package. Without a rule that a program checks, every `export` is public to the whole repository.

- **One entry, and a private folder.** Other modules import only the entry file or files that a module names. Everything else lies in a folder such as `internal/` that only the owner and its tests may import. Between packages, the `exports` field does this at run time: Node.js refuses a path that it does not list. Inside one package it needs the gate below.
- **Do not build the entry as an `index.ts` that re-exports the folder.** Whoever imports one name from it loads every file behind it. That slows the start of a command-line tool, and it closes import cycles that nobody intended. An entry holds the operations of the module, or a module has two or three named entries.
- **Entry points point inward.** Routes, commands, IPC handlers and queue consumers call use cases. Use cases call the domain. The domain imports no framework, no database driver, no vendor SDK, and does not read `process.env`, the clock or the file system. It receives these values.
- **Use an interface between two modules when it has a job:** a second real implementation, or a test that cannot use the real thing. The inner side owns it and names it after its purpose, such as `LoanReminders`, not `EmailClientInterface`. One implementation and no such test: call the function.
- **Allow no cycles.** If two ES modules import each other and one uses the other's value while it loads, the program fails with `Cannot access 'x' before initialization`. Whether it fails depends on which file is loaded first, so a new command or test can break code that nobody changed. If two modules need each other, they share a concept: move it to a third one, or join them.

**Check in CI,** for a restructuring, for a new program with more than a handful of modules, or where the repository has such a check already. Write the allowed dependencies once, in a form that a program reads, and compare them with the real imports. An import that is not declared fails. `dependency-cruiser`, `eslint-plugin-boundaries` or a short script can do it; prefer what the repository has. These tools do not report a permission that nobody uses any more. If you want the list to stay true, compare it with the real imports in a script as well. Look at these points, because the defaults differ:

- Type-only imports count: they show that one module knows another. `dependency-cruiser` leaves them out unless `tsPreCompilationDeps` is set.
- Re-exports and dynamic `import()` with a fixed path count too. Prove with one forbidden import of each kind that the gate fails.
- Files that are started as a child process or a worker are entries, although nobody imports them.

## 4. Give each piece of state one owner

- **Name one holder for each fact,** and let everything else ask it. A second copy is a cache: it says where it comes from and when it is dropped. What can be computed from other facts is computed, not stored.
- **Describe the states of a thing as one value,** not as several flags. Three booleans and two optional fields allow 32 combinations, most of them impossible. A union with a `state` field allows only the real ones. With an exhaustiveness check in each `switch` (assign the rest to `never`, or turn on the lint rule `switch-exhaustiveness-check`), the compiler or the linter also reports each place that forgets a new one.
- **One value describes one fact.** What this program has decided and what another side has confirmed are two facts, since the confirmation comes later or never. Keep both, and say for each rule which of them it looks at. A rule that waits for the confirmation does nothing while the connection is down.
- **Separate deciding from doing.** A pure function takes the present state and an event and returns the next state, or a refusal with its reason. The holder calls it, stores the result and starts the effects. This makes the rules testable without a database or a timer.
- **When a feature needs to remember something new about a thing, extend its holder.** Do not add an object beside it. This is the most common way in which a design decays: each addition is small, and after eight of them nobody can say what state the thing is in.

**Mistake:** a mail client keeps the outgoing messages in one map, the ids that failed in a set, the retries in a second map and "is sending" in a flag. A message can be sent and failed at the same time, and closing an account clears three of the four.

**Better:** one `Outbox` holds `Map<MessageId, Outgoing>`, where `Outgoing` is `queued`, `sending` with its attempt, `sent` with the server's id, or `failed` with the reason.

**Check:** search for the writers of each fact. More than one module that writes it means that the owner is missing. Search for sets and maps with the same key: they usually belong together.

## 5. Go through what can happen between two steps

JavaScript runs one callback at a time, so no other request interrupts code without `await`. Only what this code calls itself can come back: a listener of `emit()` or a callback may change the same state before the call returns, so finish the change first and tell others afterwards. At each `await`, other requests, timers and events run. That is why a check before an `await` says nothing about the time after it, even in one process. Most of the concurrency bugs that were studied in real Node.js projects are of this kind, and two in five of them are about a database or a file, where a guard in memory does not help.

For each operation that changes state or has an effect outside, write its steps down and ask at every gap what a second caller, a cancellation, an error and the end of the process would leave behind. First try to remove the gap: change without an `await`, or let one statement of the database do both steps. Another flag or variable that guards the gap is new shared state with gaps of its own. Where a gap stays, choose:

| Between the steps | Decide |
|---|---|
| A second caller changes the same thing | Check and change without an `await` between them; or one queue for each key; or, across processes, a condition in the database, a unique key or a file created with the `wx` flag. An in-memory lock protects one process only |
| A value was read before a long `await` | Name the one moment at which the decision falls, usually just before the result becomes visible, and check there, once. Let the write itself carry the condition, such as `update … where version = ?`; for a file, check and replace while you hold its lock. Reading the value again and then writing leaves the same gap, only shorter. A change after that moment is a new event and does not take back a result that was right. If the work must use exactly what was read, hold on to it. A path is only a name and may lead to another file by then. An open file handle keeps the file even if the name moves on, but not its content: if somebody may write into the file in place, take a copy |
| The same work is started again while the first attempt is still open | Decide: join the first attempt, replace it, or run once more after it. If a newer attempt replaces an older one, wait until the older one has stopped, or make sure that its late answer and its late write change nothing. Several starts during one run become one further run if a run reads the whole present state; if each start brings data of its own, keep them all, in order |
| The process ends during a call to the outside and before its result is stored | If the call can be repeated without harm, run it again. If it costs money or cannot be undone, store the intention and an idempotency key first, then call, then store the result. On the next start, look for intentions without a result. If the other side honors the key, repeat the call with the same key; if it can be asked, ask it. If neither is possible, the result is unknown: show that, and do not repeat the call blindly |
| Work is cancelled | Say who learns of it, and wait until the work has really stopped before you free its files, locks or connections. A cancelled signal does not say that the work has stopped. The cause is in `signal.reason`, if the one who cancels puts it there; do not guess it from the signal alone |
| A file is replaced | Write a temporary file with a name of its own in the same folder, then rename it. A reader sees the old or the new version, never half of one. Flush the temporary file (`filehandle.sync()`) and close it before the rename. Without the flush, a power loss can leave an empty file, and on Windows a file that is still open cannot be renamed; the rename itself may still be lost, so the old version can come back. On Windows the rename also fails while another program holds the target open: try again for a short time |
| Several things are done one after the other and the third fails | Say whether the first two stay, are undone, or are finished on the next run |
| The program starts after an unexpected end | List what the last run can have left: entries marked as running, locks, temporary files, child processes that are still alive. Decide for each: continue, repeat, or remove. The recovery can be interrupted too, so running it twice must do no harm |
| Several copies run, and one of them seems to be dead | An entry marked as running, or an intention without a result, may belong to a healthy or a slow copy, also when a new copy has just started. Take it over only after a deadline that its owner has to renew, measured by one clock such as that of the database, and let a write of the old owner change nothing after that. A call to the outside cannot be taken back. If repeating it does harm, take over the entry only if the other side honors the idempotency key that is stored with it, and send that same key |

**Mistake:** `if (!(await store.has(id))) await charge(id)`. Two requests both see "not there", and both charge.

**Check:** for each operation in the table that applies, one test that stops between the two steps: a dependency that pauses on command, two callers at once, a process that is killed after the call. A test that runs the steps in their normal order proves nothing here.

## 6. Decide where data from outside becomes trusted

Requests, files, environment variables, database rows, the output of a child process and messages between processes are `unknown` until a schema has checked them. Types do not check anything at run time.

- Parse each kind of input once, where it enters, into the type that the domain uses. Inside, nobody checks it again and nobody casts.
- Convert units, time zones and names at the same place, so that the inside has one form of each.
- Data that this program wrote earlier also comes from outside: an older version may have written it. Give it a version and migrate the older versions you know. What to do with a newer one depends on who writes it:
  - *A file of one user* on one computer: refuse it with a clear message, and do not change it.
  - *Rows and messages that several copies share:* during a deployment and after a rollback, the old copy meets data from the new one and must go on working. Let it ignore fields it does not know, and write only the fields it changes, so that the others stay. A new field that depends on an old one, such as "address confirmed", goes wrong when an old copy changes the old one and leaves the new one behind. Compute it if you can; otherwise store with it the value that it belongs to, and ignore it if the two differ. Change the meaning only in steps: first all copies can read the new form, then they write it, then the old form goes. Raise the version only for a change that an old copy must not touch.
- An error of a dependency becomes one of the module's own errors at the adapter, with the original as `cause`. The entry turns it into a status code, an exit code or a message.

**Check:** search for `as` and `JSON.parse` outside the entries and adapters.

## 7. Settle what is special about the shape

### Service or worker

- One function builds the program: it reads the configuration, creates clients, connects the modules and returns something that can start and stop. No module opens a connection while it is imported, so tests and tools can load any file.
- Assume two copies. Schedules, locks, limits and caches in memory exist once for each copy. Say for each whether that is right.
- Everything that computes or uses a synchronous API holds up all other requests, and also the renewal of locks and the answers to health checks. Move long work to a worker thread or a process of its own. This includes an embedded database such as SQLite with a synchronous driver: keep its statements short or give it a thread of its own.
- A transaction belongs to the use case, and everything inside it uses the same client. With a pool, a query that goes to the pool instead of the client runs outside the transaction, without an error.
- Do not wait for another service inside a transaction. It holds a connection and its locks for as long as the other side takes.

### Command-line tool

- A command parses its arguments, calls one use case, and turns the result into output and an exit code. The use case neither prints nor exits, so that a test, another command or a program can call it.
- Two calls can run at the same time, and a call can end anywhere. Give shared files one owner module that locks and replaces them. Say what the next call does with a lock whose process is gone.
- Load on demand what a command needs, and keep `--help` and `--version` free of heavy imports. Measure the start: a count of loaded files is steadier than the time, but it says nothing about a tool that is bundled into one file; there, measure the time.
- Results go to stdout and everything else to stderr. Set `process.exitCode` and let the process end by itself; `process.exit()` can cut off output that a pipe has not taken yet.
- If the tool starts other programs, it owns their whole tree. Killing a child does not kill the children of that child. Decide three things: who ends the tree on Ctrl+C, `SIGTERM` and `SIGHUP`, after how long it is ended by force, and what is left if the tool itself is killed. A tool that catches such a signal also has to end itself after that time, since Node.js no longer does it and an open handle would keep it alive. A child that needs the terminal, such as an editor, stays in the group of the tool. A child in a group of its own (`detached: true`) can be ended together with the children that stayed in the group, also after the first process has gone, but it no longer hears Ctrl+C. Never end a leftover by its process number alone, since the system uses the numbers again. Windows has no process groups of this kind and no real `SIGTERM`.

### Desktop host process

These rules name Electron. The first four also hold for other hosts with windows and a central process.

- The host process owns the state, and a window shows a copy. A window that is reloaded must lose nothing: it can ask for the whole present state at any time. As long as the state is small, send all of it with every change, so that no window has to put changes together. The host numbers these messages, the answers to questions included, and a window keeps only the newest: an answer can arrive after a later change. Send only the differences if a measurement calls for it, and then decide how a window notices a gap.
- One slow callback in the host freezes every window. Move long computations and anything that can crash into a separate process, such as a utility process, and decide what the user sees while it restarts.
- Treat each message from a window as a request from outside. Check which frame sent it, since an embedded frame shares the window, and refuse it if that cannot be told. Check the content, and expose one narrow function for each task, never a general "send any message" function. Pages that are loaded from `file://` have no origin of their own to check; serve them from a protocol of your own that is registered as a standard scheme. Keep `contextIsolation` and the sandbox on and `nodeIntegration` off. The [security guide of Electron](https://www.electronjs.org/docs/latest/tutorial/security) has the details.
- Do not rely on a last moment. The computer may lose power, and on Windows Electron does not send `before-quit` when the system shuts down. Store each change when it happens, and let the start repair what is unfinished. A quit handler only makes the end faster. If the start can deal with a crash, it can deal with every other end as well, and there is only one path to test.
- Decide what a second start of the application does. If only one copy may own the files, take the single-instance lock before you open them.
- An update meets data from every earlier version, and a user may go back to an older one. Decide for both cases what happens to the stored data (section 6).

## 8. Restructure an existing program in small steps

1. **Measure first.** Count files for each folder, imports between folders, cycles, and exports that only their own file uses. The numbers show where to begin and later prove the result.
2. **Write the target list of modules** from section 2, and check it against ten real files that are hard to place. Correct the list, not the files.
3. **Secure the behavior** with tests at the outer edge: the command, the route, the IPC message. Tests of functions that will move help little.
4. **Break the cycles** while everything is still in its old place. Look first for code that nobody uses any more: removing it is the most common way in which cycles between two classes are resolved in practice.
5. **Move one module for each change,** without changing behavior in the same change. Behavior changes come before or after. If a part must be replaced instead of moved, put an interface in front of it, move the callers to the interface, and then exchange what is behind it, so that every state in between can be released.
6. **Turn on the gate as soon as the first module is finished.** Record the old violations in a list that may only become shorter.
7. **Remove what has lost its purpose:** the old path, the re-export for compatibility, the option that only a test sets. If a restructuring only adds, it is not finished.

Move state (section 4) before files if both are needed. A tidy folder with eight owners of one fact is still hard to change.

**Mistake:** a new structure is built beside the old one and "everything will move over time". Half a year later, both exist and each feature needs both.

## 9. What the design document contains

- the shape and lifetime of each process, and what survives its end
- the modules that are new or change, with the entries from section 2; for a new program or a restructuring, all modules and the direction of their dependencies, in the form that the import check reads if there is one
- for each important thing: its states as a union, its holder, and the function that decides on changes
- for each operation with an effect outside: its steps, and the answers for the gaps between them
- where each kind of outside data is parsed, and what happens with stored data of an older and of a newer version
- for a restructuring: the numbers before, the order of the steps, and what is removed at the end
- in one or two sentences, what you noticed but left out because the task does not need it
