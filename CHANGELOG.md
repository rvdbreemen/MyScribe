## [Unreleased]

## [0.10.0] - 2026-12-11

MyScribe can now be driven by other programs: a JSON API, a `myscribe`
command and an MCP server for AI agents. Started at login it runs in the
background on every system, with a tray icon, a systemd user unit on Linux
and a LaunchAgent that starts MyScribe itself on a Mac, and it restarts after
a crash. A stop no longer costs the running job, and two starts start one
MyScribe. The Windows installer asks where your library goes. Local AI reads
all of a long recording, and short glossary names leave small words alone.
This version moves the library database to schema 19: an older MyScribe
cannot open a library this one has used.

### Added

- **A launch icon for a clone.** `python -m scribe.desktop install` puts a MyScribe
  icon on the desktop and in the menu (Windows, macOS and Linux). Clicking it
  opens MyScribe in the browser, starting it first when it is not running, so
  there is no address or port to remember. Releases already ship their own
  icon (TASK-129).
- **A tray icon while MyScribe runs in the background.** Started at login,
  MyScribe now shows an icon in the tray (the notification area on Windows,
  the menu bar on macOS) with **Open MyScribe** and **Stop MyScribe**. Stop
  goes through the same stop as the Stop button in Settings: a running job goes
  back to the front of the queue. On Windows 11 a new icon starts in the overflow beside the
  clock. A Linux desktop without a system tray gets no icon, and the launcher's
  log says so. The icon has been seen on Windows only: the menu bar on macOS
  and a Linux desktop, with or without a system tray, have not been tried yet
  to confirm it. The installed MyScribe now includes pystray (LGPL-3.0) for the
  icon, shipped as replaceable source with its licence (TASK-112.11).
- **A JSON API for programs, under `/api/v1`.** A script or an agent can list
  and search the library, read a transcript as JSON, send a recording in
  (multipart, or a path under the browse roots), transcribe a recording again,
  queue an AI question, read and cancel jobs, download an export, read the
  settings (never a key or token), read the doctor's checks, and list, add
  and remove watch folders. `GET /api/v1/doctor` runs the checks the Settings
  page runs when it opens and returns them with the last GPU check's stored
  result; it queues nothing, and its `ok` is false when a required check of
  that run failed. `POST /api/v1/watch-folders` calls the function the
  Settings page calls, with the same refusals; a folder already watched is
  `already_watched`. Its `message` says to transcribe the files it left
  alone in Settings > Watch folders, where the page says "below";
  `POST /api/v1/watch-folders/{id}/existing` transcribes them, as that
  page's *Transcribe them* button does. Every
  route is in `/openapi.json`, and every error under `/api/v1` is JSON with a stable `code` and a `detail`; an
  unexpected server error is `internal_error`, without the exception's text.
  A re-transcribe refuses a field that is not one of the dialog's options or
  `params`; an empty body repeats the last request. An
  `Idempotency-Key` header on an upload or a re-transcribe makes a retry give
  the first answer back without queueing a second job. The same key with
  another recording or other transcription options is refused with
  `idempotency_key_reused`, and an upload is checked before the recording is
  filed, so a refused one adds nothing to the library; a different title or
  folder alone is not compared. The same key while its first upload is still
  running is refused with `idempotency_key_in_progress`. When the job a key
  answered with is gone (its recording was deleted), the key is forgotten and
  the retry runs as a new request. Keys are kept for 24 hours. There is no token: the API answers only on 127.0.0.1 and behind the
  same Host and same-site checks as the pages, and the phone door does not
  reach it. The pages and the unversioned `/api/...` routes answer as before
  (TASK-108, ADR-025).
- **A command line for the JSON API: `python -m scribe.cli`.** It talks to a
  running MyScribe on 127.0.0.1 (`--port`, default 4242), only to `/api/v1`,
  and never through a proxy. Commands: `status`, `list`, `search`, `upload`
  (the file's bytes, or `--by-path` for a file under the browse roots),
  `transcribe`, `jobs`, `cancel`, `wait`, `transcript`, `export`, `doctor`
  and `watch list|add|remove|existing`;
  `--idempotency-key` on `upload` and `transcribe`, `--json` for the API's
  own answer. `export` and `transcript --out` replace a file that is
  already there and say so on stderr. An `upload` of a file that cannot be
  read, or that disappears while it is sent, ends with `cannot read <file>`
  and the usage exit code, not with "MyScribe is not answering". Each outcome has its own exit code
  (not running, not found, conflict, refused, job not done, wait timed
  out, a required doctor check failed), listed in
  [Configuration](docs/configuration.md). `watch add` sends the folder as
  an absolute path, resolved where the command runs (TASK-108).
- **A `myscribe` command in the installed app.** Windows: `myscribe.cmd` in
  the install folder's `bin`, which Setup adds to your PATH only when you
  tick that task (off by default); an uninstall, or an update with it
  unticked, takes the entry out of PATH again. Linux: `MyScribe.AppImage cli
  <command>`. macOS: `MyScribe.app/Contents/Resources/myscribe`, to link
  into your PATH. Each runs `python -P -m scribe.cli` with the Python the
  launcher installed, in the home the launcher uses (`MYSCRIBE_HOME`, a
  moved home, or the default), and says to start MyScribe once when that
  environment is not there yet (exit 3). In a clone it stays
  `python -m scribe.cli` (TASK-108).
- **An MCP server for AI agents: `python -m scribe.cli mcp`.** An agent such
  as Claude Code or Claude Desktop starts it and talks MCP to it over stdin
  and stdout. It offers seventeen tools, each one or a few requests to a running
  MyScribe's `/api/v1`: `list_recordings`, `get_recording`,
  `search_transcripts`, `get_transcript`, `export_transcript`,
  `add_recording`, `transcribe_again`, `ask_ai`, `list_jobs`, `get_job`,
  `cancel_job`, `get_settings`, `doctor`, `list_watch_folders`,
  `add_watch_folder`, `remove_watch_folder` and `transcribe_left_alone`. Like the CLI it reaches only 127.0.0.1 and
  never opens the library itself. A failed action comes back as a tool
  result marked as an error, with the API's status, code and detail;
  arguments that do not fit a tool's schema come back the same way, with
  what was wrong, and so does a file the tool cannot read. The `path` of
  `add_recording` and `add_watch_folder`, and `save_to`, must be absolute:
  a relative one is refused, because the client
  chooses the folder the server runs in. `export_transcript` returns one text format as text; a
  docx or several formats (a ZIP) need `save_to`, and with `save_to` any
  export is written to that file or folder, replacing a file already there. `add_recording` sends the file's bytes,
  or its path with `by_path`, and takes an `idempotency_key`; a replayed
  answer is marked `myscribe/replayed`. The server is written on Python's
  standard library and adds no package to the install (ADR-033, Proposed).
  With an installed MyScribe, the client starts the `myscribe` command with
  the argument `mcp`. How to register it is in [Configuration](docs/configuration.md)
  (TASK-108).
- The library database moves to schema version 19 for the idempotency keys;
  an older MyScribe refuses a library this version has opened.

### Fixed

- **A port Windows has reserved is no longer called "used by another
  program".** Hyper-V, WSL, Docker and Windows Sandbox can reserve the port
  MyScribe uses (4242). MyScribe now says the port is reserved, how to list the
  reserved blocks (`netsh int ipv4 show excludedportrange protocol=tcp`) and
  what to do: start it on another port with `--port`, or put the dynamic port
  range back to the Windows default. A port a program answers on is still
  called used by another program, also when Windows refuses it rather than
  calls it taken. On Linux and macOS a refused port gets a sentence of its own,
  which names the rule for ports below 1024 only for such a port (TASK-120).
- **A start at login that cannot start no longer fails without a word.** On
  Windows a message box says why at once, also for the start the installer
  makes after an update; it closes by itself after 10 minutes. On every system
  the next start says it once, as before, and **Settings → Start at login**
  now shows it too, until you dismiss it or MyScribe stops (TASK-120).
- **A start at login that crashed and gave up restarting now shows the box
  too.** On Windows, a MyScribe started at login that keeps crashing stops
  restarting after 5 restarts in 5 minutes. It now says so in the same message
  box as a start that could not start. Before, only the next start said it. A
  Stop from the tray, from Settings or from `--stop` never shows the box
  (TASK-112.10, TASK-120).

- **Run checks in Settings no longer loads torch into the web process.** The
  button ran every quick check, the accelerator check among them, which
  imports torch. It now runs the checks the page runs when it opens, as
  `GET /api/v1/doctor` does; the accelerator check stays in
  `python -m scribe.doctor` and the GPU check job.

- **The first-start setup in a terminal no longer says "Transcribe them
  below".** A watch folder added there with recordings already in it now
  says to transcribe them in Settings > Watch folders; a terminal has no
  button below.

- **After a Linux update, Start at login starts the new AppImage.** Each
  release is a new file, and the login entry kept starting the old one. When
  an AppImage starts, a login entry (the systemd user unit or the autostart
  file) whose command starts a `MyScribe-<anything>-linux-x64.AppImage` in
  the same folder is now rewritten to start the running file; with a systemd
  user session, such an autostart file is moved into the unit. An entry for a
  file in another folder, or under another name, is left alone. Windows and
  macOS still rewrite only an entry that names the same program. In an
  installed MyScribe, Settings now says when the entry starts a different
  file from the one running, and says to switch it off and on (TASK-119).

- **On macOS, Start at login no longer registers a copy that is gone at the
  next login.** When macOS runs MyScribe from a temporary copy (App
  Translocation: opened from Downloads or the disk image), switching Start at
  login on is refused, and Settings says to move MyScribe.app into
  Applications and open it from there instead of offering the switch.
  Switching an existing entry off still works (TASK-119).

- **The doctor names the weights for the quality you chose.** With *Max* set
  as the transcription default, the models line asked about the *Turbo*
  weights and never mentioned the larger ones *Max* loads. It now checks the
  tier you chose, *Turbo* when you never chose one, and its fix names the
  exact download (TASK-107.04).
- **Local AI reads all of a long recording, or says it cannot.**
  MyScribe under-counted how much of a model's window a transcript fills: each
  timestamp and speaker name costs more than it allowed for. So a local model
  could get a part of a long recording too big for its window, read only the
  second half, and report the job as done. MyScribe now uses a deliberately
  pessimistic estimate, calibrated on token counts measured with qwen3.5 and
  gemma4 on Dutch text. Text written without spaces, such as Chinese or
  Japanese, can still be under-counted. It asks Ollama to refuse a prompt
  that does not fit instead of shortening it, and it refuses one that was
  shortened anyway. A
  note that stopped because the window was full now says so, instead of
  blaming the answer limit; a cloud answer that stopped before its limit says
  that too. Long recordings are split into a few more parts than before,
  locally and for cleanup in the cloud (TASK-124).
- **Notes on a long recording for a blog post, minutes, action items and
  chapters are asked for in the model's own words.** A recording too long
  for one call is read in parts, with notes taken on each. For these four
  tasks, local models wrote a part's transcript back line by line until they
  ran out of room, and the job failed. Those notes are now asked as at most
  30 points in the model's own words, each with its timestamp (for minutes
  and action items also the speaker), quoting only a few words where they
  matter. A note with more than 30 points, or one that runs out of room
  before the end of its part, is asked once more; on a cloud provider that
  is a second paid call. If the second note still has more than 30 points,
  MyScribe keeps 30 of them, spread over the whole part. A point written
  over two lines stays whole, and a point with a timestamp keeps it
  (TASK-126, ADR-040). A finished note is kept if its second ask fails. A
  note that ran out of room fails the job when its second ask runs out of
  room too or says nothing, and the error says both. Such a note that runs
  out of room with most of its lines copied from the transcript now says
  so. Notes for the other tasks are asked as before.
  The shared notes prompt changed, so notes stored by an earlier version
  are not reused: the next run of any AI task on a long recording (summary, minutes,
  blog and the others; chat is not affected) asks every part again. Earlier
  results are kept (TASK-124).
- **A local AI answer comes back in the shape it was asked for.** With
  Ollama, every AI task that answers in a fixed shape (summary, action items,
  chapters, minutes, blog post, who is speaking, labels) now sends that shape
  along, and Ollama lets the model write only JSON of that shape. Minutes on a
  long recording failed when the model wrote a timestamp without quotes.
  Timestamps are asked for as text, such as `2:16:29`, and an action item may
  still come back without one. Cloud providers are asked as before (TASK-124,
  ADR-034).
- **A local model writes a blog post on a long recording without thinking
  first.** The last step, which writes the post from the notes on each part,
  asks a local model (Ollama) not to think first, as cleanup does. With
  qwen3.5:4b that step had stopped at its answer limit after thinking once in
  two runs; with the request it finished in three runs, all on the same notes.
  Cloud providers are asked as before; OpenRouter keeps the thinking limit
  below. The notes and a recording short enough for one step are asked as
  before (TASK-124, ADR-035).
- **Known limit: timestamps on a small local model.** Minutes and action
  items with timestamps need qwen3.5:9b or larger on a local model; a 4B
  model such as qwen3.5:4b may leave them without timestamps. Settings says
  so beside the Ollama model. Measured on one 2h28m Dutch recording, where
  qwen3.5:9b gave minutes with real timestamps. On the same recording,
  chapters on qwen3.5:4b finished, but all 11 of its chapters started in
  the first 55 minutes, so the rest had none (TASK-124, TASK-126).
- **Quit no longer costs you the running job.** Quit in the MyScribe window,
  Ctrl+C in the MyScribe launcher's console and a stop signal to the launcher
  (on macOS and Linux) now stop MyScribe the way the Stop button in Settings
  does. A job that was running goes back to the front of the queue and starts
  over at the next start, unless it finishes while MyScribe is stopping. Before, on Windows
  that job came back as *interrupted* and waited for you to press Retry; on
  Linux its transcription kept running after MyScribe had closed and finished
  on its own. The window and the console say which job goes back, before and
  after the stop, and that it does not if it finishes first (TASK-112.09).
- **No transcription keeps running after MyScribe has stopped.** A stop that
  does not go through the Stop button's way now ends the running job with
  MyScribe: a stop signal sent to MyScribe's server itself, Ctrl+C or
  Ctrl+Break in a terminal running `python -m scribe` directly, and the hard
  stop used when MyScribe does not answer that way or has not stopped 80
  seconds later. That job comes back as *interrupted*, and Retry starts it
  over. Before, on Linux it kept running after MyScribe had closed (macOS
  works the same way but was not measured), and on Windows a Ctrl+Break in a
  terminal left it running too. On every OS a MyScribe that is killed without
  stopping - a crash, ending its process alone, a second Ctrl+C in its
  terminal - can still leave the job running. On Windows the hard stop ends
  the job with MyScribe; on macOS and Linux it has to kill a MyScribe that has
  not stopped 75 seconds after its stop signal, longer than MyScribe's own
  stop can take, and its message then says the job can keep running. When
  MyScribe had already been asked to stop before the hard stop, the message
  says the job is back in the queue if MyScribe got that far, and otherwise
  interrupted (or, after a kill on macOS and Linux, possibly still running).
  A stop with a job's page open no longer waits for that job to finish:
  requests still open 3 seconds into a stop are cut off. An upload still
  arriving - from the transcribe dialog (a file sent or added by its path),
  the API or a phone through *Receive from phone* - is not: it may finish for
  up to 30 seconds after the stop began, and the recording is in the library
  with its transcription queued when MyScribe starts again. One still
  arriving after those 30 seconds is cut off and has to be sent again. A file
  that had fully arrived and was still being stored at that cut is stored
  with its job: MyScribe waits up to 20 seconds for it before it closes its
  database, and leaves the database open for one that takes longer. No job
  starts once a stop has begun: one queued in those 30 seconds, or next in
  line when the running job ends inside them, waits for the next start. From
  the microphone recorder only a request already reaching MyScribe at the
  stop may finish: a five-second piece of the recording, or the save that
  follows its Stop button. A recording still in progress is not finished by
  the stop, and MyScribe does not finish it when it starts again
  (TASK-112.09, ADR-032).
- **Closing the phone door no longer cuts off a recording on its way.**
  *Close the door now* and the door's 15 minutes running out now let a
  recording the phone is still sending finish, for up to 30 seconds, as a
  stop of MyScribe does; the Close waits that long. Meanwhile the panel says
  *Closing*, that the door takes nothing new, and offers no Open. A
  recording that arrives then is named in the panel, and the library reloads
  to list it. Before, the door cut it off after 2 seconds and the phone had
  to send it again (TASK-112.09, ADR-032).
- **Two starts at once start one MyScribe.** When the start at login and a
  start by hand came within the same seconds, both could install into the
  same environment and both started the app. Now the second one waits for
  the first and opens it in your browser, also when you gave it another
  `--port`; with a window it says at once that MyScribe is already starting.
  A window left open after MyScribe stopped or could not start does not hold
  up the next start, and `--doctor` does not install into an environment
  another start is still installing. When MyScribe started on its own, at
  login or after an update, and could not start, for example because another
  program had its port, the next start you make yourself says so once
  (TASK-112.07).
  For this MyScribe keeps two small files beside your home, not in it:
  `MyScribe.lock`, and `MyScribe-at-login.txt` while such a problem waits to
  be shown, next to the default `%LOCALAPPDATA%\MyScribe`. The Windows
  uninstaller lists those two to delete; a real uninstall has not been run
  yet to confirm it. When your home is in a folder you chose, say
  `D:\Data\MyScribe`, they are
  `D:\Data\MyScribe.lock` and `D:\Data\MyScribe-at-login.txt`, and an
  uninstall leaves them there with the home.

- **OpenRouter calls ask the model to keep its thinking short.** With
  `openrouter/auto`, some picked models spent the whole answer budget
  thinking and returned nothing (speakers and minutes on a long recording).
  An OpenRouter call that does not already ask the model not to think now
  asks it to keep its thinking to two fifths of that budget, when that comes
  to 1,024 tokens or more. Cleanup, which asks for no thinking, is unchanged.
  Per OpenRouter's documentation a provider may ignore the limit or turn it
  into an effort level. A request refused with an error that names the
  reasoning field is sent once more without it. Each answer records the
  limit it was sent with (TASK-123, ADR-030).

- **A short glossary name no longer replaces small words like "het" or
  "the".** With *Hetty* or *Opa* in the glossary, a lone "het" or "op"
  anywhere in a transcript was corrected to that name. A word that stands
  alone is now left as Whisper wrote it when it has three letters or fewer,
  or when it is a Dutch or English function word such as "door" or "maar".
  The exceptions: a word you listed as a variant (capitals aside), and a
  word that differs only in case from a listed term with two or more
  capitals. With *API*, *GPU* or *NOS* listed, a lone "api", "gpu" or "nos"
  still becomes *API*, *GPU* or *NOS*. A function word never does: with
  *IT*, *US*, *BEN* or *CAN* listed, "it", "us", "ben" and "can" stay as
  written. For this "us", "will", "can", "may" and "must" are on the list
  too, so a lone "will" is no longer corrected to a listed *Will* or
  *WILL*, nor "must" to *MUST*. The cost: a short name is no longer guessed,
  and its capitals are not fixed either. "Ari" is not corrected to *Arie*
  and "ida" is not corrected to *Ida*, unless you list that spelling as a
  variant. Only a word that stands alone is protected: with *Isa* listed,
  "I saw it" still becomes "Isa it".
  A word between the parts of a name is no longer deleted: "Marieke en
  Vermeulen" stays as written with *Marieke Vermeulen* listed. A function
  word next to a name now counts as part of it only when it is spelled as
  that part. So "are Vermeulen" is no longer corrected to *Marieke
  Vermeulen*, while "Linked In" still becomes *LinkedIn*.
  With both *Niels* and *Nielsen* listed, "Niels en" is no longer joined
  into *Nielsen*. With only *Nielsen* listed it still is. A listed name is
  never joined to function words alone after it, so with both *Linked* and
  *LinkedIn* listed, "Linked In" stays as written. When more of a name
  follows, it is still joined: with *Jan* and *Jan de Vries* listed, "Jan de
  Fries" becomes *Jan de Vries* (TASK-111).

### Changed

- **The Windows installer asks where your library goes.** A page after the
  program folder asks for the folder that holds your recordings, transcripts,
  database and models, apart from the program; a silent install takes
  `/LIBRARY=<folder>`. Leave it as it is and nothing changes. An empty or new
  folder becomes the library, and a folder with other files gets a `MyScribe`
  folder inside it. A folder that already holds a MyScribe library is shown
  with its recordings at the first start and used only when you choose it. An
  update keeps the choice without asking, and uninstalling never deletes the
  library. On macOS and Linux the first start asks the same question, before
  anything is downloaded. The speech engine now always goes to the per-user
  folder; `--home` or `MYSCRIBE_HOME` still put it elsewhere. The free-space
  check before the download asks each drive for its own part. A folder the
  library cannot go in is refused with a sentence; when MyScribe starts
  without its window (at login, or from a console), it starts with the
  library in the default folder instead and says the folder asked for was
  not used. The request is kept: the next start with its window asks again,
  until the first setup questions have been answered (TASK-097).
- **A MyScribe that crashes in the background starts again by itself.** When
  MyScribe was started without a window (at login, or with `--headless`) and
  its server stops with an error, the launcher waits 5 seconds and starts it
  again, at most 5 times in 5 minutes, as the Linux systemd unit does. After
  that it stops trying, says why in `launcher.log`, and after a start at
  login your next start by hand says it too. A job that was running when
  MyScribe crashed is marked interrupted, and Retry on the jobs page starts
  it over; if its
  transcription outlived the crash, it finishes by itself. A stop you asked
  for (the Stop button in Settings, `--stop`, Ctrl+C) is never restarted.
  On Linux with the systemd user unit and on macOS with the LaunchAgent,
  the system restarts MyScribe as before and the launcher does not add a
  restart of its own (on macOS not seen on a Mac yet). A start with the
  MyScribe window open does not restart (TASK-112.10).
- **On a Mac, Start at login starts MyScribe itself.** The LaunchAgent now
  runs `MyScribe.app/Contents/MacOS/MyScribe --at-login --no-browser
  --headless` instead of `open -a`, which returned at once. launchd restarts
  it after any exit that is not 0. The launcher means one with code 70, when
  the app died under it; a clean stop, a busy port or another MyScribe
  already running exit 0. An error in the launcher itself (code 1) is
  restarted too. launchd starts it at most once every 10 seconds, but unlike
  systemd on Linux it never gives up: a MyScribe that fails every time, or
  was deleted while its plist stayed, is retried every 10 seconds, at every
  login, until the plist is removed (not seen on a Mac). launchd writes its output to
  `~/Library/Logs/MyScribe/launchd.log`. It waits 240 seconds for a
  stop before it kills MyScribe. Switching it on in Settings also loads it at
  once with `launchctl bootstrap`. If launchd refuses, the plist stays, it
  loads at your next login, and Settings shows what launchd said. A Yes in
  the first-start setup only writes the plist, which loads at your next
  login: the setup runs before MyScribe starts, and loading it then would
  start a second MyScribe. Switching it off
  deletes the plist and then runs `launchctl bootout`. That stops a MyScribe
  launchd started right away. If launchctl cannot be started, the switch is
  off all the same and Settings says MyScribe runs until you quit it or log
  out. A plist that will not parse is removed too. A job that is running goes back to the front of the
  queue, unless it finishes first: bootout stops MyScribe through its stop
  route (TASK-112.09). The card warns about the stop first. A MyScribe opened from the disk image or Downloads
  runs from a temporary copy (App Translocation). It is not registered, and
  Settings says to move it to Applications. A plist an earlier version wrote
  for the same app is rewritten at the next start. None of this has been run
  on a Mac yet (TASK-112.05).
- **On Linux, Start at login is a systemd user unit.** Where your login runs
  a systemd user session, switching it on writes
  `~/.config/systemd/user/myscribe.service` and enables it. MyScribe then
  starts without a window, is restarted after a crash (it gives up after five
  crashes in five minutes), and logs to `journalctl --user -u myscribe`. An
  `XDG_DATA_HOME` you set is written into it, so it opens the same library.
  Without a user session, and from a checkout, the autostart file stays as it
  was. An autostart file an earlier version wrote for this same AppImage
  path is moved into the unit at the next start. One for another path, such
  as an AppImage you renamed, is left alone. While no unit is on, Settings
  shows Start at login as on with that file's path; switching it off or on
  there removes the file (TASK-112.06).
- **The setup window is shorter.** Its first step lists each thing MyScribe
  found on one line and everything it did not find on one more. Under each
  question there is now one sentence about Skip, with what skipping costs and where
  to answer it later behind a **Details** link. The summary names each question
  by the sentence that asks it. A library at a long path no longer makes the
  window wider than the screen, and every step was measured to fit a 1080p
  screen (TASK-098).

## [0.9.1] - 2026-10-23

Fixes found by installing the 0.9.0 release on Windows and running its
AppImage on Linux, and by running the AI tasks on a local model: a MyScribe
the Windows installer starts can start again, an update stops it the way a
Quit does, a start right after a stop is no longer refused on Linux and
macOS, and AI failures say what happened. Installing MyScribe now ends with
it open in your browser, and the jobs page says what each job does.

### Fixed

- **A MyScribe the Windows installer starts can start.** Since 0.8.0, the
  MyScribe that the installer starts - **Start MyScribe** on its last page, and
  the restart after an update when *Start at login* is on - inherited a
  Windows protection the installer switches on for itself (RedirectionGuard).
  Under it, Windows refuses the folder link the speech engine's Python lives
  behind, and the first start failed with "untrusted mount point (os error
  448)" (GitHub #16). The installer no longer switches it on. On 0.9.0 or
  earlier: close that MyScribe and start it from the Start menu, which works
  (TASK-116).
- **An update on Windows stops a running MyScribe through its stop route.**
  The installer did not recognise MyScribe's own server as this install's and
  ended it, so a job that was running was marked interrupted instead of
  starting over. It now asks it to stop, also when the MyScribe running is
  0.9.0, and the job starts over after the update (TASK-117, ADR-028).
- **On Linux and macOS, MyScribe starts again right after a stop.** For about
  a minute after MyScribe stopped, a new start said "Port 4242 is used by
  another program" and gave up, because the connections the old server had
  just closed were still winding down on its port. The launcher now checks
  the port the way the server binds it (TASK-118).
- **The last card beside a transcript is fully visible.** With several
  speakers, the right-hand column grew taller than the window, and its last
  card, *This transcript*, ended under the player at the bottom of the page,
  where even scrolling the column could not reach it. The column now ends
  above the player (TASK-121).
- **A failed AI answer says why.** An answer that ran out of room at its
  token limit now says so, instead of "did not answer with a JSON object",
  and every such message - and the job's live log - names the model that
  actually answered, which matters with OpenRouter's *Auto* router, where
  each request can go to a different model (TASK-123).
- **A local model that thinks too long still answers.** When an Ollama model
  such as gemma4 spends its whole answer budget thinking and writes nothing,
  MyScribe now asks it once more without thinking, which answered the same
  question in a fifth of the time, instead of failing the job (ADR-029).

### Changed

- **Installing MyScribe ends with it open in your browser.** On Windows the
  installer now always starts MyScribe when it is done - also when it runs
  silently - and MyScribe opens in the browser as soon as it is ready: the
  first start's window shows the download first, and after an update with
  *Start at login* on it comes back without a window and opens the browser
  itself. The *Start MyScribe* checkbox on the last page is gone (TASK-125).
- **The jobs page says what each job does.** Every job now shows its kind -
  *Transcribe*, *AI · Summary*, *Download link*, *Glossary corrections*,
  *Machine check* - on the running card, in a *Job* column in the queue and
  the history, and on its own page, so two jobs on the same recording are no
  longer told apart only by their number (TASK-122).

## [0.9.0] - 2026-10-22

MyScribe runs in the background from login and can be stopped, and this
release carries the fixes from an outside audit of the code (GitHub #29-#52).

### Added

- **MyScribe can be stopped.** Settings > *Start at login* has a **Stop
  MyScribe** button, and the launcher takes `--stop`. A job that is running
  goes back to the front of the queue and starts over the next time MyScribe
  starts, so a stop loses no recording (TASK-112.03, ADR-028). If MyScribe does
  not stop within a minute, `--stop` ends it; that job is then marked
  interrupted. See *Stopping MyScribe* in `docs/installation.md`.
- **MyScribe is licensed under the EUPL-1.2.** The licence text is in
  `LICENSE.md`, which the app and the release payload now carry (PR #66).

### Changed

- **An update or uninstall on Windows stops a running MyScribe first.** A
  MyScribe started at login used to keep serving the old version after an
  update. The installer now asks it to stop - its running job starts over
  afterwards - or, for 0.8.x and earlier, which have no stop, ends it; a job
  that was running is then marked interrupted, and Retry starts it over. It
  starts MyScribe again without a window when *Start at login* is on. A server
  from a clone or another install on the same port is left alone
  (TASK-112.04).
- **Started at login, MyScribe runs without a window.** The login entry now
  starts the launcher with `--headless`, so there is no window to keep open;
  open MyScribe from its shortcut or at `http://127.0.0.1:4242`. An entry an
  earlier version wrote is brought up to date at the next start, and one you
  switched off stays off (TASK-112.01, ADR-026).
- **The launcher's exit code says whether MyScribe crashed.** A server that
  dies under a headless launcher now ends it with exit code 70, so whatever
  started it can start it again. A clean stop, another MyScribe already
  running, and a problem a restart cannot fix (an unplugged library drive, a
  busy port, an install that failed offline) end with 0 and say why in
  `launcher.log`. A start that stops before MyScribe knows its folder writes
  the reason to `MyScribe-launcher.log` beside `MyScribe.location`, where it
  used to go nowhere. `--sync-only`, `--doctor` and `--smoke` still exit 1 on
  a failure (TASK-112.02).
- **`/api/jobs` no longer returns the whole job history.** It answers the
  newest 200 jobs, or up to 1000 with `limit`. The jobs page is not affected
  (GitHub #48).

### Fixed

- **A crash no longer leaves the queue stuck.** A job claimed just before a
  crash, before its runner started, kept every later job waiting for good; it
  is now marked interrupted after a minute, and Cancel ends it. A job whose
  process number the system has given to another program no longer stays
  "running", and Cancel never signals that program (GitHub #29, #32).
- **An interrupted library upgrade leaves the library as it was.** Each
  upgrade step is now all or nothing, so a crash halfway no longer leaves a
  library that MyScribe cannot start on (GitHub #30).
- **MyScribe refuses a library from a newer version** and says what to do,
  instead of using a schema it does not know. The export command refuses it
  too (GitHub #31).
- **A busy library no longer fails a job.** A database write that waited more
  than 5 seconds behind another one failed the running job; it now waits up to
  30 seconds (GitHub #38).
- **A stuck ffmpeg no longer hangs a page.** Saving a browser recording and
  making a playback copy now have a time limit that grows with the recording;
  when it runs out, the step fails and its temporary file is removed. A
  recording whose playback copy timed out is not tried again on every play;
  the backfill command (`python -m scribe.proxies`) retries it
  (GitHub #34, #35).
- **Leftovers are cleaned up.** At start and every hour while MyScribe runs,
  it removes the work folders of jobs that ended without cleaning up, partial
  files older than a day, and a browser recording left idle for a day
  (GitHub #33, #39).
- **One slow feed no longer holds up the others.** A feed that does not
  answer within 150 seconds is left for later and the other feeds are checked.
  When its listing arrives late, the next check uses it, so a large channel is
  still followed (GitHub #36).
- **A watch folder with a link back into itself is walked once.** A junction
  or bind mount inside the folder used to produce the same files under ever
  longer paths, and a junction to another folder inside it took that folder
  in twice (GitHub #40).
- **Replace all is quicker.** Correcting every occurrence of a word teaches
  the glossary once instead of once per occurrence (GitHub #50).
- **An AI provider can be unset.** The provider list in Settings offers **No
  provider - nothing is sent anywhere** once one is chosen (GitHub #49).
- **Asking questions no longer leaks a connection per question** to the AI
  provider (GitHub #37).
- **Quit on a Mac no longer raises `PermissionError`** when the app's
  processes have just exited (PR #68).
- **A first start on Windows no longer stops when uv cannot make its Python
  folder link.** uv downloads Python and then makes a junction beside it;
  where Windows refuses that (`os error 448`, GitHub issue #16) the install
  stopped. The launcher now syncs once more with the Python uv already
  downloaded, and says so (TASK-113.01, ADR-027).
- **A failed install says what failed.** The advice to check the internet
  connection now appears only when the download was the trouble; a failure on
  the computer itself says so and names the log. The Setup button before the
  speech engine is installed says that, instead of `[WinError 2]` and
  "MyScribe starts anyway" (TASK-113.02, GitHub issue #16).

### Security

- **A feed can no longer reach this computer or your local network.** A
  followed feed or playlist was checked only by the address as written; a
  redirect, or a host name that resolves to a private address, got past it.
  Every redirect and the address a host resolves to are now checked too, and
  such a feed is refused. Behind a proxy, the address and every redirect are
  still checked, but the proxy does the lookup. A followed feed's episodes are
  downloaded by yt-dlp itself: a live stream, or a format only ffmpeg or
  another program can fetch, is refused. A link you paste yourself keeps the
  existing rules.
  When the back catalogue of a followed feed cannot be fetched for this
  reason, or because its host is gone, the Feeds page names the feed's
  address and the reason instead of a server error; nothing is queued, and
  the same button works later (GitHub #41).
- **On Linux and macOS other accounts can no longer read your library.**
  `myscribe.db` holds every transcript and the stored API keys, and it was
  written readable for every account. That counted wherever the folders above
  it let other accounts through: a library on another drive, or a home folder
  left open. The database and its `-wal` and `-shm` files, `app.log` and
  `launcher.log` are now written for your account only, and a new home, its
  data folder and its `.env` are created the same way. `app.log` matters
  because it keeps the addresses of the pages you open, search terms
  included. At every start MyScribe now removes access for everyone outside
  the library folder's owner and group, and on a Mac also for the staff group
  every account is in. To share the library, for example with a media server,
  give the folder a group of its own (`chgrp`); that group's access is left
  alone. On Windows a home or library on another drive keeps that drive's
  permissions; `docs/configuration.md` says what to check (GitHub #42).
- **Pillow 13.0.0, aiohttp 3.14.4 and certifi 2026.10.19**, with yarl 1.25.1.
  certifi drops the emSign root certificates whose intermediate keys were
  compromised (GHSA-6q48-6c7w-9gw2, critical). Pillow and aiohttp close the
  advisories GitHub listed against the versions before (28 and 8); MyScribe's
  own code calls neither directly (PR #72).

### Maintenance

- A weekly check watches for a CTranslate2 build on CUDA 13, the change that
  would let the torch pin move; the issue stays open until then (GitHub #43).
- Tidy-ups from the same audit with no change you can see. Among them, a job
  type meant for the tests no longer runs in an installed copy (GitHub #44-#47,
  #51, #52).

## [0.8.6] - 2026-10-19

### Fixed

- **A glossary correction no longer deletes the word next to a term.**
  "Ik woon in Amsterdam" kept its "in", and "My Scribe" with the term
  MyScribe becomes one MyScribe instead of "My MyScribe". A word already
  spelled the way the glossary wants is left alone, so "MyMyScribe" and
  "NotebookLMLM" no longer appear (TASK-103, TASK-110).
- **AI answers are written in the transcript's language.** Every prompt now
  names it, so a model that summarised a Dutch recording in English answers
  in Dutch. A translation is still answered in English (TASK-105.01).
- **Action items and minutes see who speaks**, with the names shown on the
  page, so they can name an owner. Notes of a long recording keep each
  line's speaker (TASK-105.03).
- Changing a prompt's instructions now always asks the question anew instead
  of reusing an answer to the old one (TASK-105.02).
- **Watch folders say when they are stopped.** With `--no-supervisor` the
  Watch folders card shows a warning, and `--help` says that watch folders
  and feeds stop with the supervisor (TASK-107.07).

## [0.8.5] - 2026-10-06

### Fixed

- **Switching video on later no longer sweeps in old videos.** A watch folder
  added for audio left its existing audio alone but not its videos, so
  **Take video too** made the next start transcribe every video already in
  the folder - 761 jobs in a Downloads folder. Old files of every kind now
  stay left alone until you press **Transcribe them**, and that button takes
  only what the folder takes (TASK-107.06).
- **A model download shows on the progress bar** instead of a job that seems
  stuck: the first 30% of the bar is the download, and it is said in the job
  log. A model already in the Hugging Face cache at another revision is used,
  not fetched again. Two jobs never download the same model at once.
- **The setup window says when a choice is waiting**, in its own text as well
  as in the dialog, and says where the app is if the browser does not open.
- The **Doctor**'s model test says what it is downloading and, when that
  fails, why.

### Changed

- **The transcript page opens on the recording**: its title and the way back
  come first, above the AI tasks.
- **Each AI task is named once.** The row of Ask buttons is gone: click the
  tab of a task to ask it, or **Ask again** on an answer to ask it anew.
- **Every screen fits a phone** (390 px wide), and a long title wraps instead
  of pushing the library off the page. On a phone the library shows title,
  duration and status.
- **Choose a provider** links open Settings on the AI providers card.
- The large-v3 tier is called **Maximum** (it was Maximaal); the interface is
  English throughout.
- A question being typed in Chat survives while an answer is being written,
  and the jobs board keeps the keyboard focus where it was.
- The **Open me first** note in the macOS disk image leads with the route
  macOS 15 and later take: System Settings > Privacy & Security > Open Anyway.

## [0.8.4] - 2026-10-05

### Changed

- **A watch folder watches for new recordings.** A folder you add now takes
  the files that arrive in it from then on. What it already held is counted,
  said, and left alone until a file changes or you press **Transcribe them**
  on its row in Settings > Watch folders. A second outside walk on a Mac
  answered yes to Downloads and got 882 transcription jobs (TASK-107.01).
- **Audio only, unless you switch video on.** A new watch folder takes audio
  files; video is a switch on its row (**Take video too**) or a box when you
  add it. Folders you were already watching keep doing what they did, video
  included. The library upgrades itself (schema 18).
- The first-start question about a watch folder says this, and its Browse
  button opens at your home folder.

### Fixed

- **No speaker that is not there.** An AI answer about a speaker the
  recording does not have (SPEAKER_07 on a two-voice recording) no longer
  appears as an extra speaker with no words (TASK-104.01).
- **Automatic names need support in the recording.** A name is written by
  itself only when one of its words is in the transcript, the title or the
  file name; otherwise it stays a suggestion in the AI panel (TASK-104.02).
- **A recording with speakers but no AI provider says so**, and where to
  choose one, instead of showing Speaker 1 and Speaker 2 with no hint
  (TASK-104.03).
- A folder added to a running MyScribe was only looked through at the next
  start; **Transcribe them** now looks at once.

## [0.8.3] - 2026-10-04

The smaller findings of an outside walk of 0.8.0 on a Mac
(`docs/reports/2026-10-03-macos-0.8.0-acceptance.md`, TASK-102).

### Fixed

- **The Mac app shows its own version.** Finder's Get Info said 0.0.0; the
  app now carries its real version, and the build checks its signature.
- **Stopping the launcher stops MyScribe.** Ending the launcher with `kill`
  or `pkill` (SIGTERM) left the app serving in the background; it now stops
  the app the way Quit does. A forced kill (SIGKILL) or a crash still cannot.
- **"MyScribe" is spelled right in a transcript.** Whisper wrote the app's
  own name as "MiScribe" and similar. The correction pass now fixes those
  exact spellings, below anything in your own glossary, without steering
  Whisper towards the name; the transcript marks it "App name" on hover.
- **`--sync-only` says what it did**, ending on one sentence, and records it
  in `logs/launcher.log`.
- **`SHA256SUMS` lists only the downloads**, so `shasum -c SHA256SUMS` works
  without `--ignore-missing` when you have all three.

### Documentation

- The dmg's *Open me first* note gives the sizes a Mac measured: about 2.7 GB
  for the speech engine and 1.5 GB for the models, not "about 1 GB".
- The install guide's verification examples no longer name 0.7.2, and say
  that `gh attestation verify` prints nothing when a file verifies.
- The install guide says where the speech models live: in the library, or in
  the Hugging Face cache when the engine fetched them itself.

## [0.8.2] - 2026-10-03

### Security

- **urllib3 2.8.0.** The HTTP library under the model downloads, the AI
  providers and the link downloads moves from 2.7.0 to 2.8.0, which fixes
  three advisories: an HTTPS proxy's TLS settings that could be ignored
  (GHSA-8988-9cw3-xx77, high), an unbounded chunk-size line read into memory
  (GHSA-vxq7-64xx-v4gw, high) and an endless loop on chunked deflate data
  (GHSA-gh4c-6fx4-qh6g, moderate). Nothing else changes.

## [0.8.1] - 2026-10-03

### Fixed

- **On a Mac, the first start asks its questions again.** The window
  installed the speech engine and then waited for ever: the questions never
  opened and MyScribe never started. The launcher's Python treated the Tcl/Tk
  it ships on macOS (Tcl 9) as single-threaded, so the request to open the
  questions never reached the window. The window now opens the questions
  itself instead of being asked from another thread. Linux carries the same
  Tcl and gets the same change; Windows was not affected (TASK-101, found by
  an outside walk of 0.8.0 on macOS 26.0). The cause is fixed and tested on
  Windows; nobody has yet walked this release on a Mac.
- **An error in the launcher's window leaves a trace.** The installed app has
  no console, so an error there used to vanish; it is now written to
  `logs/launcher.log` in the MyScribe folder, and the window says so.

## [0.8.0] - 2026-09-28

The stable release of 0.8.0b1, with the same code: Ollama may run on another
computer in your local network. The changes are listed under 0.8.0b1 below.

## [0.8.0b1] - 2026-09-28

A beta: published as a pre-release, so the download link keeps pointing at
0.7.2.

### Added

- **Ollama on another computer in your local network.** Settings → AI
  providers has an **Ollama address**: leave it empty for this computer, or
  type the address of a machine in your local network (`192.168.1.50`,
  `gpu-box.local`) whose Ollama listens on the network. Every Ollama call -
  questions, analysis, labels, naming speakers, the test and the model list -
  uses it. Only this computer and the local network are accepted; an address
  on the internet is refused. A recording pinned private may be sent to that
  Ollama, so its text then stays within your local network rather than on this
  computer (TASK-100, ADR-024 Proposed).

### Changed

- A tag with a pre-release version (such as `v0.8.0b1`) is published as a
  GitHub pre-release that does not become Latest.

## [0.7.2] - 2026-09-27

### Fixed

- **Naming speakers on a long recording no longer comes back empty.** A
  cloud model reached through `openrouter/auto` could spend its whole answer
  budget thinking and return nothing, so the speakers stayed unnamed. Such an
  answer is now asked once more with the request not to reason first, and
  the speakers pass may answer in up to 16,000 tokens instead of 8,000. The
  first request is unchanged, and a failure now says what both attempts
  spent (TASK-099, ADR-023).

### Changed

- The documentation is reorganised. The README is a short introduction with
  a quick start; installing, configuration, receiving from a phone,
  troubleshooting and development each have their own guide under `docs/`,
  with an index in `docs/README.md`. Outdated statements are corrected: the
  default library folder, the build-provenance attestation that every
  download now has, and the setup that asks one thing per step.

## [0.7.1] - 2026-09-27

### Changed

- **The first-start setup asks one thing per step.** A welcome step shows
  what MyScribe found on this machine; then each open question has its own
  step with Back, Skip and Next, and a follow-up (the folder of an existing
  library, the key of a cloud provider) comes right after the answer that
  needs it. The last step sums up the answers, a secret shown only as
  "given", and Save and start applies them. Skip is a button that moves on;
  answering the question again takes the skip back (TASK-098).

### Fixed

- The setup window could be taller than the screen, with Save and start
  below its bottom edge, so it could only be closed - and closing it meant
  "ask me next time", which silently dropped a library that had just been
  chosen. Every step now fits, and closing the window asks first (TASK-098).

## [0.7.0] - 2026-09-27

A phone can send a recording to the laptop without any cloud in between, and
the Ollama offer follows Ollama's newest release.

### Added

- **Receive from phone.** A button in the library opens a door through which
  a phone on the same Wi-Fi sends one recording to the laptop: scan the QR
  code, pick a file, press Send. The phone shows a progress bar from 0 to
  100%, then the laptop's answer for three seconds, then a done screen
  (Safari does not let a page close its own tab, so it says the tab can be
  closed). The door closes itself once the file is in; a refused file leaves
  it open for another try. On the laptop the panel names the file and
  whether its transcription has started or is queued, and three seconds
  later the library reloads with the recording in it. The phone sees an
  upload page and nothing of the library. The door is a separate listener on
  port 4243 behind a one-time secret URL, audio and video only up to 4 GB,
  published as myscribe.local while it is open, and it also closes after 15
  minutes, on Close, or when MyScribe stops. MyScribe itself still answers
  this machine only (TASK-096, ADR-022, Proposed). New dependencies: segno
  and zeroconf.

### Changed

- The Ollama install offer follows Ollama's newest release instead of a pinned
  one. When the offer is made, MyScribe asks GitHub for the newest release and
  shows its URL, size and sha256 before the question. The download must match
  both GitHub's digest and the release's own sha256sum.txt, and on Windows the
  Ollama Inc. signer. When GitHub cannot be reached, is rate-limiting, or the
  two digests disagree, the sitting says so in one sentence and offers
  ollama.com/download and Check again. A start whose sitting already put the
  question asks GitHub nothing. The pin, its CI check and its release step are
  gone. The launcher's Ollama figure is now labelled an estimate (TASK-095,
  ADR-021).

## [0.6.0] - 2026-09-24

The installer release: one installer on every platform that looks at what the
machine already has, asks only what is still open, and ends on a proof of what
it measured.

### Added

- `python install.py` installs a clone with one command on Windows, macOS and
  Linux: the uv that `packaging/tools.json` pins, checked by sha256, a frozen
  sync from `uv.lock` (never the uv on `PATH`, which rewrites the lock), the
  setup questions, and the proof report. It refuses a sync over a MyScribe that
  serves this checkout, and says both numbers when the disk is too small. The
  start scripts send you back to it after a pull that moved the lock
  (TASK-089.17).
- When no Ollama is on the machine, setup offers to install one and a model
  that fits, from one pinned and sha256-checked release, showing the URL, the
  size and the exact command before it asks. An Ollama that is already there,
  in any state, is left alone. Windows also checks the installer's signer; on
  macOS the checked image is opened; on Linux the commands are shown for you to
  run. CI checks every run that the pin still matches its release (TASK-089.18,
  ADR-017).
- An existing MyScribe library - in a clone, the per-user folder, or a folder
  you name - is found and offered at the first sitting. Looking changes nothing
  in it; adopting it migrates it in place and sends nothing to a provider
  nobody chose. A library with a newer schema, or one a running MyScribe
  serves, is refused (TASK-089.19, ADR-019).
- Setup asks for a folder to watch and whether MyScribe starts when you log in
  (default No). Both answer through exactly what Settings does, so the two can
  never disagree (TASK-089.20, TASK-089.22).
- `docs/macos-acceptance.md`: every macOS point that needs a person at a Mac,
  as one list to run in one sitting, with the command and the expected output.

### Changed

- A machine with an NVIDIA card whose driver cannot reach it no longer
  transcribes on the CPU by itself, thirty times slower and without a word. The
  job stops with a sentence naming the driver and `nvidia-smi`, and a Settings
  switch, off by default, allows the CPU when you want it. A machine without
  NVIDIA hardware runs on the CPU as before (TASK-092, ADR-018).
- An AI action, a chat turn and the library's bulk action that cannot be
  answered - no key, Ollama not running, the model never pulled - now say what
  is missing and where to fix it, instead of queueing a job that fails
  (TASK-089.10, TASK-089.26).
- The installer and the README say what an uninstall leaves behind and whose
  it is: the library stays, the login item goes, and an Ollama MyScribe
  installed is yours to remove with its own uninstaller (TASK-089.23).
- CI installs the way a person does, through `install.py`, on all three
  operating systems, and neither workflow uses the floating uv install script
  any more. The Windows release build is about three minutes faster
  (TASK-089.24).
- ADR-010 is superseded by ADR-020, which carries the same decision with the
  copied-part rule described as built. ADR-018 and ADR-019 are Accepted.

### Fixed

- A cleaned part that is a copy of its source is refused when the source has a
  line continuing the speaker before it, and a rerun asks the parts of a
  refused reading again instead of reusing them, so it can be repaired
  (TASK-088).
- A feed's disk-floor refusal kept only the start of its sentence when the data
  path was long; it now keeps how much is free, how much is needed and that
  nothing was downloaded (TASK-091).
- A doctor that dies in native code no longer leaves an empty terminal: it names
  the check it was in (TASK-093).
- The test suite can no longer reach the developer's own library or local
  Ollama, whatever a test forgets to patch (TASK-090).
- The first CI runs off Windows found tests that assumed Windows - and one
  inconsistency in the product: a Windows install plan built on a Mac named Mac
  paths. All fixed.

### Changed (the first-run work)

- The first-run dialog shows what this machine already has and asks only
  what is open. It was a fixed form: always a token field, even for somebody
  whose token was already found, so they went and minted a second one; and
  two radios preselected, so somebody on OpenRouter who reopened it only to add
  a token pressed Save and was moved to Ollama at Turbo. It is now drawn from
  `python -m scribe.setup --plan` - a "Found on this machine" block naming
  sources and never values, then one question per thing nobody has answered,
  each with its own Skip and a sentence saying what skipping costs, radios
  opening on what is stored. A Setup button beside Open, Open data folder and
  Quit reopens it, and a question you skipped is asked again there
  (TASK-089.15).

- No answer travels on a command line any more. The token used to ride on
  `--hf-token`, where it sat in the process list for the length of a 1.6 GB
  download - and after the engine started refusing that flag, typing a token
  cost the whole sitting: no setting, no stamp, the questions again at every
  start, and one line saying "exit code 2". The answers now go to the engine as
  one JSON document on its standard input. Every line the launcher reports is
  kept in `<home>/logs/launcher.log` with secrets redacted, the download is a
  progress bar instead of a log line per megabyte, and a setup that fails is a
  visible error with Retry and Continue without, naming the gated model or the
  full disk. Quit during a download stops the setup child alone - never by its
  process tree, so a stop can never take down an Ollama an installer has just
  started (TASK-089.15).

- An install ends on a proof instead of on the word "done".
  `python -m scribe.setup --prove` reports what this machine is - the
  environment, ffmpeg and ffprobe with where each came from, the machine
  checks, the credentials by source, Ollama, the AI provider, transcription
  and the app - and exits 0 only when every required line is ok. A line
  nobody measured says "not tested" and where to finish it; it never says
  "ok". Nothing was checking any of this after a setup before: no code path
  ran the doctor, and from a clone there was no "it serves" check at all
  (TASK-089.13).

- Asking for that report does not disturb the library it reports on, or the
  card. It reads the schema version, the credential rows and the provider
  without moving a byte - proven on the shape this library is in, where a
  read appears no file and moves no mtime - and it starts no app on the real
  data directory, because the app's own startup migrates the database and
  queues a speaker pass for every diarized recording that never had one. The
  serve check gets an empty folder of its own and a port nobody was using.
  And it loads no model beside something that might be using the GPU: with
  MyScribe answering it queues the same doctor job Settings queues and names
  it, with any job running it loads nothing, and only with neither does it
  measure here - which is what `python -m scribe.doctor` has always done from
  a terminal (TASK-089.13).

- A release install asks where everything should go, before it writes anything
  or downloads a byte. Everything hung off one home that only `MYSCRIBE_HOME`
  or `--home` could move and nothing remembered, so 12 to 15 GB landed on the
  system drive whether it fitted or not. The first start now shows the default
  folder, the free space on each drive, what this install will download and the
  disk it needs, and keeps the answer in a small `MyScribe.location` file beside
  the default home. Skipping keeps today's location. A folder inside the install
  directory is refused, because the uninstaller owns that folder and the welcome
  text promises your recordings are left alone. A pointer naming a folder that is
  gone says so and asks again instead of quietly falling back to the default,
  which would have looked like an empty library (TASK-089.14).

- Nothing is downloaded onto a volume that cannot hold it. The sync used to
  start regardless and leave a half-built environment when the disk ran out.
  The sizes are computed rather than written down: the weights are real bytes
  from `scribe/models.json`, and the rest comes from a new
  `scribe/footprint.json` where every figure carries what it measured, when,
  and where it came from - with a null, and a sentence, where nobody has
  measured yet. `--smoke`, `--sync-only` and `--doctor` are asked only for the
  install they make, not for the room MyScribe keeps free to run with a library
  of recordings, because they install and then stop (TASK-089.14).

- The weights MyScribe offers to download are the ones this machine would
  actually load. The catalogue pinned only the Apple MLX conversion of Whisper,
  so on Windows and Linux the doctor demanded 1.6 GB for ever - on a machine
  that transcribes fine, with the real weights already in the cache two lines
  below the message - and `python -m scribe.models --fetch` would have
  downloaded them. The entry faster-whisper actually requests is pinned now,
  with Systran's large-v3 for the Maximum setting and the MLX pair for Apple
  Silicon, each by revision, per-file sha256 and size. A row that this platform
  or this quality setting does not load says which of the two it is instead of
  being counted as missing (TASK-089.16).

- Downloading the weights is harder to get wrong. The gated pipeline is
  fetched first, so a machine with no Hugging Face token is refused before
  1.6 GB of public weights arrive rather than after; free space is checked on
  the volume the files land on before the first byte, with both numbers in the
  sentence; a connection that drops mid-file is reported as a connection that
  dropped and resumed with a Range request, where it used to read as the file
  not matching its pin, which sounds like tampering; 401 and 403 no longer
  share one sentence; and the Authorization header is dropped on a redirect
  that changes host or scheme (TASK-089.16).

- The doctor no longer fails a machine for not having an NVIDIA card. A CUDA
  build that cannot reach a device used to be one required failure whether the
  machine had a card behind a broken driver or no card at all, and it told both
  to "check the NVIDIA driver with nvidia-smi" - advice a laptop that never had
  a driver cannot follow, on a machine that would in fact transcribe, because
  CPU transcription is a supported mode. It now asks whether there is NVIDIA
  hardware at all, from nvidia-smi being installed and the PCI vendor id the
  firmware enumerated, and only then reads as information. A card that is
  present and unreachable stays a required failure and says so loudly: that one
  must be impossible to miss. Every doubt counts as hardware present, and
  `CUDA_VISIBLE_DEVICES` never softens anything - it hides a working card
  exactly as a dead driver does - but the line now says when it is set
  (TASK-089.12).

- The doctor's advice names tools that exist: `uv sync` where it used to say
  `pip install` in an environment that has no pip, and winget, brew or apt for
  ffmpeg instead of winget on every operating system. Its closing line says
  what each skipped check costs - "speaker separation not set up", "weights not
  downloaded" - where it used to read "optional check(s) not wired yet", which
  sounded like unfinished work rather than something to do. `--json` prints one
  object per check with name, ok, optional, detail and fix_hint, and each
  check's name appears as it starts, so a cold gpu-smoke is no longer a blank
  terminal for a minute (TASK-089.12).

- Somebody who already finished the old setup is asked the questions this
  version added, once, and never the ones they answered. The first-run sitting
  used to appear or not on "does `setup.json` exist", so a finished old setup
  hid the key question and the Ollama question for good - including from the
  people who pressed Save on a preselected "Ollama, on this machine" without
  having Ollama, who are who this work is for. The stamp now records one state
  per question - answered, skipped, not needed because the answer was found,
  or still open after a failure - and the launcher compares its contract number
  with the one the payload ships. Skipping a question on purpose is recorded
  and does not nag; `--setup` still asks it. Reading the gate costs no child
  process and about a millisecond, against the four seconds a `--plan` child
  would take at every start. A token removed after the sitting does not reopen
  it: the gate is about what was asked, `--plan` is about the machine now
  (TASK-089.11).

- First run no longer asks four things: it asks what is still open on this
  machine, which is usually fewer. `python -m scribe.setup` is now the one
  engine behind the questions - `--plan` prints what was found and where (never
  a value), what Ollama is, what this platform would download and only the
  questions nobody has answered yet; `--apply-stdin` takes the answers back as
  one JSON document. The launcher's dialog, a clone's installer and the console
  all render that one list, so a question exists once. "Four answers, and no
  more than four" was right about the reason - each question is something the
  app cannot work out for itself - and wrong about the number; the 0.4.0 entry
  below records what that release did and stays as it is (ADR-015, TASK-089.09).

- A typed Hugging Face token is saved to its settings row and to nothing else.
  It used to be written to `.env` as well, which TASK-040.06 recorded as the
  point: the first run happens before there is a browser to type into. The row
  is what Settings can show and clear and what every lookup reads first, so the
  second copy only aged - and `.env` is the less protected of the two files. A
  token found somewhere is used where it is and never copied (TASK-089.09).

- A token never travels on a command line. `--hf-token` is still recognised and
  is refused with a sentence and exit 2: a token in a command line can be read
  by any process that can list this machine's processes, and the shell writes
  it to its history. Put it in `HF_TOKEN`, in the environment or `.env`, where
  setup now finds it by itself, or answer the question in the document piped to
  `--apply-stdin`. `--diarize/--no-diarize` stays, as an explicit choice and
  the one writer of the speakers default setup keeps (TASK-089.09).

- A first run's questions now come after the environment is installed, not
  before it, so the first minutes look different: the download runs first and
  the dialog opens when it is done. The answers can only be applied by a python
  the sync makes, which is why they waited. Starting again with `--setup` while
  MyScribe is already running no longer opens the dialog beside a window that
  closes three seconds later - it says to quit first and start again
  (TASK-089.01).

- ADR-015 and ADR-017 are Accepted, so every decision behind the installer is
  settled: setup is one engine behind a JSON contract that the launcher, a
  clone's installer and the console only render, and third-party software is
  installed only when it is absent, shown and agreed to, with an Ollama that
  is already there left alone. ADR-015's open question was measured first
  rather than waved through, and the measurement found a defect that stands
  today (see Fixed). ADR-017's is recorded as deferred and not as answered:
  it needs a Windows machine without Ollama, and the rule it bears on is
  written the safe way whichever the answer.

- ADR-016 is Accepted: a missing `llm_provider` row selects no provider, and
  nothing is sent until somebody has chosen. Today a missing row falls through
  to OpenRouter, and the widest path there is not a button but the sweep that
  runs at every app start over the whole back catalogue with no ceiling. It
  reverses the recorded decision "Defaults: commercial providers", which was
  safe while choosing was something a person did; every setup question is
  skippable now, so the skip is what most installs get. A machine whose row
  exists behaves exactly as before. The record's tripwire only flags a
  fall-through somebody adds, never the four that stood on 2026-09-20.

- ADR-016 is built (TASK-089.07). `default_provider()` answers `""` for a
  missing row and for a stored name this version no longer registers;
  `DEFAULT_PROVIDER` is gone and the runner refuses a job whose params name
  no provider, with a sentence, instead of sending it to OpenRouter. The AI
  panel, the chat page and the Settings line preselect nothing and say where
  to choose; the bulk labels pass and the startup sweep queue nothing. The
  sweep marks nothing asked, so the recordings it skipped are queued at the
  first start after somebody chose. Jobs the fall-through queued before this
  keep `openrouter` in their parameters and are not recalled.

### Fixed (the first-run work)

- Asking what setup would ask no longer changes the machine it asks about.
  Setup created the data directory and migrated the database before it answered
  any question, so asking about a fresh machine made a library nobody asked
  for; `--plan` now opens the library read-only, and `mode=ro&immutable=1` where no
  `-wal` stands beside it, because a plain read-only open of a cleanly closed
  WAL database creates a `-shm` and a `-wal` and leaves them there (measured,
  32,768 and 0 bytes) (TASK-089.09).

- A tier answer no longer writes the speakers default as a side effect. The
  tier was saved through the dialog's `save_defaults`, which writes language,
  tier and diarize in one statement, so a first run that answered "Maximum"
  also wrote a `default_diarize` nobody chose - a row every upload rewrites and
  seven call sites read (TASK-089.09).

- An answer is checked before anything is written. `--provider` with a
  misspelled name used to save the token first and refuse the provider after,
  which left half a sitting applied with an exit code that said nothing was
  saved. Unknown providers are now refused by the flag itself and by the
  stdin document, before the first write (TASK-089.09).

- A cloud provider saved without a key now says what that costs: Summary and
  Chat will show a no-key card until it has one, and where to add it. It used
  to exit 0 with "saved: provider", and the first Summary became a failed job
  on the board (TASK-089.09).

- Run with no answers and nobody at the terminal, setup no longer stamps itself
  done having asked nothing - which made the launcher never ask again. It
  prints what it found and what is open, and writes no stamp; on a terminal it
  asks the questions itself, with `getpass` for secrets, a word that is on none
  of the lists asked again rather than applied, and a download that fails
  ending in the same sentence and the same exit code as everywhere else
  (TASK-089.09).

- A first run wrote down an answer nobody gave. The setup dialog opened with
  "Ollama, on this machine" and "Turbo" already filled in, so "Save and start"
  wrote `llm_provider = ollama` for somebody who only touched the button - on
  a machine that may have no Ollama at all, and that then fails with a
  provider nobody chose and is never asked again, because a row exists. Both
  questions now open on a skip of their own ("Decide later", "Leave as it is")
  and a question left there writes nothing; the heading says what picking
  decides: "Who answers questions about a transcript?". Nothing changes for
  somebody who does pick. Tk had a trap in the same corner: it draws every
  circle in a group filled while the group's answer is the empty string (its
  `-tristatevalue` default), which would have made a dialog that fills nothing
  in look like one that filled everything in, so both groups now name a
  tristate value no answer can take. The download checkbox is deliberately
  not given a skip - a checkbox has no unanswered state - so it still starts
  on yes and a first "Save and start" fetches the weights; the intro sentence
  now names the two questions that do have a skip instead of implying all
  four do (TASK-089.25).

- A first "Save and start" never started anything. On a machine with no
  environment the launcher asked the four questions, then ran
  `scribe.setup` from an environment that did not exist yet: the Popen died on
  a worker thread with `FileNotFoundError [WinError 2]`, `launch.run` was never
  reached, and the window sat on "Saving your answers..." for ever. Only "Skip
  for now" produced an app, and because a skip writes no stamp the dialog came
  back on the next start - where Save then worked. So the happy path only
  worked on the second attempt, after a skip, and every release user walked it.
  The sequence is now prepare, install, sync, ask, apply, start, in one plain
  function the window only calls, and a setup that fails is reported with its
  exit code while the app starts anyway (TASK-089.01).

- Behind an `HTTP_PROXY` variable, MyScribe cannot see what runs on this
  machine. Measured on 2026-09-21: `OllamaProvider.available()` spends its
  two seconds and reports a running Ollama as "not running at
  http://127.0.0.1:11434 (start it ...)", and the launcher's single-instance
  probe reports a MyScribe that is answering as absent, so it would start a
  second one. `NO_PROXY=127.0.0.1,localhost` restores both. TASK-089.05 owns
  the fix; the probe and its output are in the installer evidence folder.

- A data directory moved through `.env` - the documented way
  (`.env.example`) - was the app's library and nobody else's.
  `python -m scribe.setup`, `scribe.models` and `scribe.doctor` import
  `scribe.paths` before they read the file, so `SCRIBE_DATA_DIR` arrived
  after `DATA_DIR` was fixed: setup wrote its settings, its stamp and the
  weights into `./data`, and the app, reading the other directory, behaved as
  if setup had never run. Run as commands, the three now read `.env` first
  and then work the paths out again (`paths.refresh()`); imported as
  libraries they still read no file (TASK-089.03).
- A blank variable no longer hides a value in `.env`. `load_dotenv` used
  `os.environ.setdefault`, so an `export HF_TOKEN=` in a shell, a compose file
  or a service unit kept the real token in the file from ever arriving. A
  process value that says something still wins. The other way round, a blank
  line in the file (`HF_TOKEN=`, as `.env.example` ships it) is no longer
  exported as an empty variable.
- Saving the Hugging Face token could leave two `HF_TOKEN` lines in `.env`,
  where the last silently wins: the writer read plain utf-8 and matched only
  the exact prefix `HF_TOKEN=`, so a file Notepad saved with a BOM, or a line
  written `HF_TOKEN = old`, was not recognised. It now recognises a line the
  way the reader does, and collapses a file that already had two. On Windows
  that includes a line spelled `hf_token`: one variable there, and the line
  the reader would have gone on filling it from.
- The README's list of architecture decisions named ADR-007 and ADR-009 as
  accepted. Both were superseded in 56d92e1 - by ADR-014 and ADR-013 - so
  the README had been pointing readers at the retired versions of the
  logging and coordination rules.
- ADR-011 is Accepted. The per-OS launcher it decides has been built and
  started by CI on all three platforms and shipped in v0.5.0 and v0.5.1,
  which left a decision in production carrying the status of a proposal. Its
  one open question - which LGPL ffmpeg to ship for macOS arm64 - was
  answered by the build script that made those artifacts.
- ADR-008 and ADR-010 are Accepted, which leaves nothing Proposed in
  `docs/adr/`. Both were already running: the feed poller is `FeedWatcher`
  in `scribe/ingest/feeds.py` with its own page and two test files, and the
  reasoning hint travels from `TaskSpec` to every provider's own wire field.
  ADR-010's two remaining questions were settled first - the ban on
  `effort: low` stands as the cautious default with its single-sample basis
  now stated in the record, and a cleaned part that came back a copy of its
  source is refused, with the reuse path fixed in the same change (TASK-088).

### Documentation (the first-run work)

- The README lists two things it did not before: every command the app has
  outside the browser (`scribe.setup`, `scribe.models`, `scribe.export`,
  `scribe.proxies`, each verified against its own `--help`), and a table of
  what goes wrong with what to do about it - SmartScreen, Gatekeeper, a CPU
  torch where CUDA was meant, a diarization fallback, the Windows suite
  stall. It also says what the data directory holds and what of it is worth
  backing up, how a download is verified on each OS, and why an app that
  binds localhost still needs the two guards in `scribe/guard.py`.

### Added (the first-run work)

- `<repo>/.tools/bin` is first on `PATH` for `python -m scribe`,
  `scribe.setup`, `scribe.models` and `scribe.doctor` when the directory
  exists, and `.tools/` is gitignored. It is where an installer will put the
  tools it fetches for a clone; a checkout without it keeps its `PATH`
  untouched (`env.bootstrap()`, TASK-089.03).
- `env.write_env(name, value)` sets one line in `.env` - any name, through a
  temp file and `os.replace`, a new file 0600 on POSIX, an existing one
  keeping its mode, owner and group - and `env.applied()` says which names
  `.env` supplied, never their values.

## [0.5.1] - 2026-09-19

### Documentation

- `docs/RELEASING.md`: what cutting a release does, in what order, and the
  four things that went wrong on the way to v0.5.0 - a smoke test that ran a
  directory, an Inno Setup directive in the wrong section, a Linux runner out
  of disk, and attestation that a user-owned private repository cannot have.
- The release notes for v0.5.0 on GitHub were the auto-generated stub; they
  now carry the install table, the first-open steps per OS and the reason
  there is no attestation. This changelog no longer claims the repository
  carries no tags.

## [0.5.0] - 2026-09-19

### Added

- A word corrected by hand teaches the glossary: the name typed becomes a
  term and what Whisper produced becomes a variant, so the correction pass and
  the hotword bias both improve from a person's feedback. Only names are
  learned, a term somebody weighted keeps its weight, and a spelling another
  term already answers for is left alone - the guard that keeps one correction
  from rewriting a library.
- The live log of an llm job reads as a conversation: what is being asked
  while it is being asked, the reply with its token counts when it arrives,
  and the conclusion in the kind's own terms.

### Fixed

- A cancel reaches the runner, whoever spawned it. A runner left behind by an
  earlier app was watched by nobody, so nothing read the cancel flag for it:
  the board said "cancelled" while the work carried on, once for twenty-eight
  minutes with a 27B model resident. And the verdict is now the one that was
  asked for, where the supervisor's own reconcile used to race it and leave a
  cancelled job saying "interrupted".
- A local call is planned against the window the model reports, up to a memory
  ceiling that is now a setting (`llm_num_ctx`). Capping every model at the
  shipped default made choosing a bigger one do nothing at all, while the
  error message recommended exactly that.
- A completion's timeout grows with the window it was planned for. Five
  minutes was measured with a 9B model against 8192 tokens; a 27B at q8
  against 32768 has four times the prompt to read and three times the weights
  to read it with.
- `reconcile` can see a recycled pid on macOS and Linux, not only on Windows.
  The guard TASK-065 added had been firing nowhere else, because
  `process_started_at` answered only there - `/proc/<pid>/stat` and
  `ps -o lstart=` both answer it.
- Four tests asserted bit-equality on mel features, which is a claim about
  whichever FFT and matrix multiply are underneath rather than about this app.
  They were the whole of the Windows failure and half the Linux one.

## [0.4.0] - 2026-09-19

### Added

- A podcast page that yt-dlp has no extractor for is read once for the feed it
  announces, and that feed is imported instead. A Castopod profile page went
  from "Unsupported URL" to a 47-episode listing. The discovered address is the
  page author's text, so it must pass the public-host guard before anything
  fetches it.
- The model weights are a download this app makes for itself, pinned by
  revision and sha256, into the directory the stages already look in.
  `python -m scribe.models` says what is here and what it would cost;
  `--fetch` downloads it with progress. Nothing gated is redistributed: the
  pyannote pipeline comes down with the user's own token under conditions they
  accepted.
- First run asks four things - the Hugging Face token, who answers questions
  about a transcript, the model tier, and whether to fetch the weights now.
  All four are skippable, all four are in Settings afterwards, and `--setup`
  asks again.
- Settings has a field for the Hugging Face token the diarize error has always
  told people to set, and a line saying what actually answers a question, with
  which model and window, and whether that leaves this machine.
- The doctor checks that speaker separation can actually start, and says how
  much is still to download. It also reads `.env`, without which it was
  answering about a different machine than the app runs on.
- An llm job shows its work in the live log: the prompt that went out, the
  reply that came back with its token counts, and the conclusion in the kind's
  own terms - for speakers, which cluster became which name. Excerpted, so a
  dozen calls cost kilobytes.
- CI on Windows, macOS and Linux, and a release workflow that checks the tag
  against the version, builds the three artifacts, proves each one starts, and
  publishes only on a tag.

### Fixed

- "Who is speaking" could not run on a local provider at all: its answer budget
  alone exceeded the window it was planned against, so every run failed at the
  prepare stage before a model was called. A kind's answer budget is now
  clamped to what the window affords - which is what every spec already meant
  by "a cap, not a spend".
- A long recording shortens its notes to fit the combine call instead of being
  refused. When even the floor does not fit, the job's outcome is
  `MODEL_UNSUITABLE` - a verdict about the model rather than a failure - and
  the message names a model installed here that would fit.
- A local call is planned against the window the model really has, downwards
  only: the daemon answers 200 to a prompt it quietly truncated, so a plan that
  assumed more would never find out.
- Weights already in the huggingface_hub cache are no longer reported as
  missing, which would have sent a user to download 1.6 GB they had.
- `scribe.__version__` and `pyproject.toml` agree again, and so does the
  lockfile.

## [0.3.1] - 2026-09-16

### Changed

- ADR-013 and ADR-014 supersede ADR-009 and ADR-007: the claim SQL as the
  code has it, current anchors, and enforcement rules the judge can apply
  (the old globs matched no file). Accepted by Robert on 2026-09-16.

## [0.3.0] - 2026-09-16

The fixes below came out of a
whole-codebase review on 2026-09-16: six reviewers over the real code, every
finding put to an independent reviewer told to refute it, and 28 confirmed.
Each fix shipped with the test that failed before it and passed after.

### Fixed

- A rename, move or label in the library rendered the table two cells short
  per row - the upload date under Category, the duration under Labels -
  because the whole-table answer marked the row cells out of band. The
  sidebar and the flash keep that flag; the row cells no longer inherit it.
- `POST /api/media` with a path took any file under the browse roots (the
  whole drive on Windows) and the library served the bytes back. The door
  now wants an audio or video suffix before it reads anything.
- A failure after the transcript was committed - the speaker pass could not
  be queued - marked a finished, current transcript as failed and offered a
  Retry that spent a second GPU pass. The work after the commit is caught and
  recorded in the log and the job's events instead.
- A segment with no words that ran past the window's cut kept the decoder's
  end and text, so the same speech landed in two segment rows - what search,
  the chat tool and the JSON export read. Such a segment is left to the next
  window, which decodes it with its words.
- The proxy stage and the audio route caught `ProxyError` only; a full disk,
  an unwritable proxy directory or Windows refusing to replace an open file
  failed a transcription, or answered a 500 with an empty player. Both now
  treat a disk error as what it is: the original is still playable.
- A job claimed but not yet spawned (`pid` still NULL) was declared dead by
  the startup reconcile, and its own verdict then refused. Reconcile leaves
  a claimed row alone as long as it carries a start time.
- After a power cut, a job's pid could belong to an unrelated process on the
  next boot, and the row sat on `running` for ever. Reconcile now asks the
  process when it started: one that started well after the job cannot be its
  runner. Where that cannot be read, nothing changes.
- An AI card's two-second poll wiped the reader's word selection and search
  on every swap, because the transcript listener asked whether the panel
  existed rather than whether it was the thing replaced.
- Cancelling a job killed the runner but not the ffmpeg it had started, and
  left the job's scratch behind. The runner now gets its own process group,
  the cancel ends the whole tree, and the supervisor removes the scratch the
  runner can no longer remove itself.
- Every line a model read was Whisper's segment row, which nothing rewrites;
  the glossary's corrections and a reader's retypes live on the words, and
  the view and every export print words. A name the correct stage fixed was
  right everywhere the reader looked and wrong in every summary, cleaning
  and speaker pass. The model now reads the words inside each segment's
  boundaries, corrections included (ADR-003 as written).
- One runner at a time was the supervisor's habit, not SQLite's rule: a
  second app instance on the same data, or a runner that outlived a stopped
  app, claimed the next job beside the running one and put two children on
  one card. The claim is now refused inside the same statement while any job
  is running, and the loop reconciles when it finds nothing to claim, so a
  runner that died does not hold the queue until the next restart.
- A cleaned reading kept showing text cleaned from words that had since been
  corrected, and said nothing. It now records a fingerprint of the words it
  was made from; when they no longer match, the page says the words were
  edited after the reading was made and how to refresh it. The reading
  itself stays: it is a paid answer, not a cache (schema v17).
- A followed feed is polled unattended, and its author could publish an
  enclosure at `127.0.0.1:11434` or `192.168.1.1/admin` and have the app
  fetch it from inside the network. An address a feed or playlist wrote down
  may no longer point at this machine or the local network; an address a
  person pastes is still theirs to choose.
- A shutdown that landed while the supervisor was ending a cancelled runner
  forgot the loop that was still running, and a later start would have
  begun a second one beside it. Like the watch-folder thread, it now says
  so and keeps the handle.
- "Test now" on an AI provider said "Saved ✓" beside a card saying the test
  was queued; it queues a job and saves nothing. A settings form that saves
  nothing now says so, and gets neither mark.
- A playable copy the duration check refused was forgotten, so every play
  of that recording ran the whole transcode again - 80 s for 39 minutes,
  on every page load. The refusal is now kept beside the proxy and read
  instead; `python -m scribe.proxies` is the retry and forgets it first.
- A speaker's colour did not follow their name across a re-transcription.
- A cleaning refused for coming back in the wrong number of parts was
  stored with word counts over the parts that happened to line up, and with
  reasons compared across parts that were not each other's. The counts now
  cover every part on both sides, and nothing is compared across a wrong
  pairing.
- With scripting off, a save on the Settings page came back to the Defaults
  card with the saved card hidden behind it; every plain-form save now lands
  on the card it saved.
- With scripting off, renaming, moving or trashing a recording from its own
  page dropped the reader into the library; it now comes back to the page.

### Added

- Per provider, the model is picked from the list that provider last
  returned, grouped by vendor for OpenRouter, with a box for an id the list
  does not have. A saved model the list has never heard of stays pinned as
  its own option, so a Save that touches nothing else cannot replace it.
- A VBR MP3 seeks by estimate in every browser and lands seconds away from
  where the clock says. The pipeline now makes an AAC copy at ingest for
  media that does not seek exactly; `python -m scribe.proxies` makes them
  for a library that predates it. Measured on the same recording: a seek that
  landed +3.7 s late in Firefox now lands within 30 ms in both browsers.
- The recording view: the AI menu above the words with tabs and one panel,
  the player carrying the shape of the recording, follow-along sampled sixty
  times a second instead of four, and the library table as the page rather
  than a box one screen tall.
- The DOM test harness understands descendant selectors, tag names with a
  digit and `classList.toggle`, which is what it takes to drive the
  transcript half of `app.js` rather than read its source text.
- The MP3 header helper writes CRC-protected frames, so the seek rule's
  CRC term is covered: dropping it now fails two tests instead of none.
- A golden run under `SCRIBE_UPDATE_GOLDENS=1` is red for every golden that
  moved, with its diff; a green run always means the goldens matched.

### Changed

- `duration_after_vad` counts each look-ahead's speech once. The stored
  value for a 64-minute recording went from 4030.9 s to 3852.2 s; historical
  runs are left as they are, and the MLX backend records nothing rather than
  a number it cannot measure.
- A cleaning that the gate refused, or that was never checked, says so under
  the transcript instead of showing nothing.

## [0.2.1] - 2026-09-14

### Fixed

- The whale icon outlived its own rename: the two tier icons are named once.

## [0.2.0] - 2026-09-14

### Added

- Every label on a library row, labelling a whole selection at once, and new
  tier icons. The row says where a file lives and what it is about, and
  updates itself when a job changes its labels or its folder.
- A floor under downloads at the doctor's own measure of free disk, a
  question per new feed about how to go on, and a queue you can steer: move a
  job, change its priority.
- A posted feed length is capped; a refused download no longer costs a
  whole back catalogue; a feed can be followed without ticking anything.

### Changed

- ADR-012 accepted after the RTX 3080 run: one `pyproject.toml` and one
  universal `uv.lock` with a per-platform torch source replace the three
  requirement files. ADR-006 is superseded by it.
- ADR-009 accepted: SQLite in WAL mode is the only coordination between web,
  supervisor and runner, restated with import rules that match the imports.
  ADR-002 is superseded by it.
- The macOS branch and the feed-episode import are merged into `main`.

## Before 0.2.0 - 2026-09-06 to 2026-09-13

The first commit, on 2026-09-06, is the app as a whole: local transcription
with speakers, corrections, exports and an AI panel, one web process on
`127.0.0.1:4242`, a runner child per job, SQLite for everything. What was
added in the week after, in the order it landed:

- Linux and macOS alongside Windows; on Apple Silicon, transcription on MLX
  and diarization on MPS, accepted on an M2.
- A pasted link can be a podcast feed, a YouTube channel or a playlist: the
  episodes are listed with a filter, each ticked one becomes its own job, a
  subscription is a row that is polled on a due-date, and an episode keeps
  its name and provenance through the download.
- Labels as a facet in the library, labelling by hand, and a bulk pass that
  skips private recordings rather than refusing the batch.
- The speaker pass runs itself after every transcription, applies what it is
  sure of and says why, never writes over a name a person typed, and asks
  again after a re-transcription; names follow their voice across one.
- A cleaned reading beside the words, one click away, behind a gate that can
  refuse it.
- Each transcription window hears 30 s past its cut so a cut is not an
  ending; a word both decodes wrote at a seam is written once; a look-ahead
  never raises the window's log-mel floor; a second opinion where the decode
  failed by its own measure.
- The AI panel asks the model not to reason where the endpoint enforces the
  cap, and every row says whether it listened.
- The params door takes a transcribe job's keys and nothing else, and a
  retry sieves every stored request, model included.
- torch 2.10.0 and lightning 2.6.6 close the advisories that were reachable
  here; the one that needs torch 2.13 is blocked by CTranslate2's CUDA 12
  dependency and stays open by choice.
- A launcher per OS that prepares a home, syncs the locked environment when
  it changed and runs the app; a macOS dmg that installs and runs;
  `scripts/start.ps1` and `scripts/start.sh` with a detached mode.
- The settings page and the doctor's accel check no longer import torch into
  the web process.
