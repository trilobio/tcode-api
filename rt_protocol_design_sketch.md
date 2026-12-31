New real-time communication protocol between server (equivalent to TCode servicer's web API) and client (e.g. a python script, compare to ./scripts/*.py). Works over socket.io, but this repo doesn't care about that layer, we just want message schemas.

Sketch:
* Goals:
    * Be as easy to reason about as possible. Keep complexity contained.
    * Add the ability of an arbitrary client, e.g. a customer-written Python script, to branch and/or pause on sensor data.
    * When the BS Compiler is ready, make it easy for it to do what it needs.
    * Keep as much validation as possible.
    * Not trying to define every edge case here, but this at least shouldn't have visible edge cases that can't be resolved by Doing Engineering.
* Two kinds of communication: messages, and the TCode queues.
* Messages:
    * Messages have schemas, like TCode commands, though we don't try to migrate them.
    * Don't worry about transport layer @ this point. Probably this will be over socket.io, but anything that can carry JSON will work.
    * Three categories:
        * Requests are unsolicited. E.g. "acquire robot locks", "subscribe to barometer data stream".
        * Responses correspond to a single request. E.g. MSG_ACQUIRE_ROBOT_LOCKS -> RESP_ACQUIRE_ROBOT_LOCKS, saying whether or not it succeeded. Not every request demands a response.
        * Events are organized in streams, and never require responses. You only get events that you've subscribed to.
    * REQ and RESP can go in either direction. EVT only goes from server to client.
    * All contain UUIDs. REQ and RESP have matching UUIDs.
    * All contain timestamps.
        * Whichever machine sends the message uses its clock to write the timestamp. If clock skew becomes problematic, we'll adjust the clocks.
    * They probably also have the ID of the currently-executing TCode command, if any.
    * Data streams:
        * Each client can (un)subscribe to each event message type. E.g. send REQ_SUBSCRIBE("EVT_BAROMETER"), now you'll get EVT_BAROMETERs.
    * If the server doesn't hear any message from a particular client ID for [30 seconds?], it unlocks all robots that it had locked.
    * A client can optionally set a request to fail if the tcode queues aren't in the state it expected when the request gets to the server.
        * Implemented using a mutation counter.
        * Maybe: choose to fail if the _tail_ has changed, but OK with the head having changed because the servicer popped and executed another instruction or two.
        * Reqs likely to use this: schedule new TCode commands; unpause; cancel. Probably not pause.
    * If a client disconnects and reconnects, it gets all of the RESPs and EVTs that it would have heard in the meanwhile. REQs probably already failed from the server's PoV, so it's on the sender to re-send them.
        * I think we can rely on every message having a unique ID, and err on the side of re-sending. If you get a second REQ with an ID you've already seen, don't _rerun_ it, but do re-send its RESP.
        * Inside the server, EVTs are stored in a single linear queue. New msgs get pushed to the top, and old messages eventually get dropped from the bottom, after either every client has heard them or it's getting too big (50MB?).
        * When a client reconnects, it sends the ID of the last EVT it heard, and the server plays back all after that. The server also says whether it dropped anything in between.
        * We never stop polling sensors, in case a client reconnects.
        * The server and client each keep track of REQs they've sent that they haven't heard the RESP to, and may choose to re-send them on reconnect.
    * Example requests:
        * REQ_ACQUIRE_ROBOT_LOCKS, REQ_RELEASE_ROBOT_LOCKS
        * REQ_ACQUIRE_TCODE_LOCK, REQ_RELEASE_TCODE_LOCK
        * REQ_UNPAUSE_TCODE, requiring the tcode lock
        * REQ_JOG_CARTESIAN, requiring a robot lock
        * REQ_SUBSCRIBE, REQ_UNSUBSCRIBE
            * Takes event type as an argument
        * REQ_CLEAR_ERROR, with some kind of ID to identify the error. REQ_CLEAR_ALL_ERRORS would be a good 80/20 early on.
        * REQ_ESTOP.
            * Only _really_ an e-stop once we have the RCMs with digital e-stop hardware, but before then we can put boards in bootloader. The whole pausing and cancelling mechanism leans towards consistency rather than immediacy.
        * REQ_HEARTBEAT. "Hey server, I have nothing to say, but I'm still here, don't free my locks"
        * Some stuff to get robot ID's and fleet geometry; I think the UI <-> TCode servicer currently do a kind of hacky version of this.
    * Example responses:
        * RESP_HEARTBEAT, basically an empty message.
        * RESP_ACQUIRE_ROBOT_LOCKS, "success" or "someone has them locked" or "I don't know that ID".
    * Example event streams:
        * EVT_TCODE_EXECUTED
        * EVT_GRIPPER. One msg per grip operation. How much force the gripper feels, where it stopped, etc. 
        * EVT_SERVER_ERROR
        * EVT_BAROMETER, which might carry one or eight readings, and probably also carries pipette ID, even though technically that's derivable from other info.
        * EVT_FTS, raw force-torque sensor data.
* TCode queues:
    * The goal is to achieve all three of:
        * Flow control is easy. You can use a real language, pull data from wherever, etc.
        * You can validate as much TCode as possible at once, so that if something is predictably going to fail, you know ASAP.
        * State is kept as simple as possible. E.g. there aren't two separate TCode queues that mean subtly different things and need different handling.
    * It's deques of TCode command objects, two per robot or integrated device, duplicated between the server and every client.
        * One for to-be-executed, one for finished-executing. An in-progress command stays in to-be-executed until it finishes. The finished-executing queue is mostly just for clients to make decisions, so "the queue" here mostly means the to-be-executed queue.
        * Aceta already has queues much like this internally; the big change is making them synchronized to clients. This means that the HTTP and RT protocols will share queues.
        * There's also a pair of queues for the fleet as a whole (cmds with no robot ID, e.g. ADD_ROBOT, ADD_LABWARE). 
            * Currently, Aceta's scheduler executes them at schedule time, even while paused, and possibly before earlier-scheduled robot commands. So the fleet-wide to-be-executed queue will always be empty. I think this is poor design in Aceta, so we may fix it at some point, but not today.
    * Entries also have indices that derive from when they were scheduled, making it possible to re-interleave the many queues back into one, if need be.
    * Always refer to commands by ID, not place in queue.
    * The finished-executing queues also store when each command finished.
    * Queues for robots get created when we create the robot. Queues for integrated devices get created when we first run a command with `module_id = [that device ID]`. This is how the servicer does it, so we'll mimic that.
    * We keep them in sync with a custom `sync-deque` package. It also uses socket.io under the hood, but apart from opening and closing connections, that should never matter from the user's PoV. Keep the complexity contained!
        * It does not share a socket.io connection with the other messages. Easier to think about.
        * Because commands have unique ID's, we can e.g. be a little casual about double-appends, and make them idempotent.
        * Maybe: send a hash of the queue along with every command. If the hash doesn't match, the server rejects the command, since the client presumably has an out-of-date copy of the queue, and might be wrong about state.
    * Clients can:
        * Remove all pending instructions from all queues.
            * Doing more complex mutation of the queues is surprisingly hard. For example, the server has to store a single ordered list of the instructions in order to know in what order to re-validate them. Also, what happens if you delete one half of a `sync_group`?
            * So, if you wanna remove just some commands, then wipe everything and re-append a subset.
            * I think for now we should disallow removing CREATE_* and ADD_*. (And REGISTER_?) They act when scheduled, so you can't undo them. At some point, they should act when executed as usual, instead of when scheduled, and we can allow removing them.
        * Append to a queue.
            * This is an atomic transaction, which either succeeds or fails.
                * Again, except for CREATE_ and ADD_. Instead, raise Exception("we don't handle this yet, please restart the servicer").
        * Mutate more generally (insert and remove from anywhere), but kind of at their own risk.
            * It's decently likely that you hit a weird validation error if you're not careful.
            * Internally, the server re-validates and re-schedules all following commands.
            * This is mostly intended for recovery situations, but I can imagine it also being useful for e.g. retrying a pickup that failed.
            * Maybe only allowed while paused.
        * Reset the servicer.
            * Clears queues and history.
                * You can re-use command ID's after resetting the servicer.
            * Clears resolution state / the mapping between ID's and hardware.
                * This is the only way to undo `CREATE_*` and `ADD_*`.
            * Clears the deck.
            * Clears transform-tree history.
            * This is currently implemented as a group of five separate requests.
    * When you append to a queue, the servicer validates and schedules the commands, using existing code.
        * If validation fails, the command doesn't get appended.
        * This supports current use-cases: just queue the whole .tc file before starting.
        * This supports frequent branching: you can queue one or two instructions at a time, while the servicer is running.
        * Also supports validating long chunks of TCode that _might_ branch but probably won't, e.g. a hundred pipette operations each of which has a 1/1000 chance of failing.  The client (e.g. customer-written Python script) is watching the EVT_BAROMETER stream, and if it looks wrong, it pauses the servicer, clears the queue, adds some recovery instructions, and unpauses.
    * New TCode command VALIDATION_BARRIER prevents validating and scheduling after it.
        * Use case: fiddling around with robots while a long protocol is paused. Don't want to have to wipe the queue, but also don't want to have to make sure the state is valid at every moment during the fiddling.
        * You're supposed to remove it before continuing. Removing it is basically equivalent to validating and scheduling the whole rest of the queue.
        * If the servicer tries to actually execute a VALIDATION_BARRIER, it cancels itself, and the cmd stays at the head of the queue.
        * We kindly ask and/or require that clients schedule one for every queue, all `sync_group`ed together.
        * It's not obvious what happens if you schedule an ADD_LABWARE or something after a VALIDATION_BARRIER. Don't do that, at least until we fix the whole "they execute when resolved" thing.
    * Synchronizing btwn robots is achieved with `depends_on` / `sync_group`, as it is now.
    * For now, have one global lock for editing any of them. Theoretically we could break them up and/or use the robot locks for this later.
        * See "Locking" in https://app.notion.com/p/TCode-Service-v2-Sketch-402fdaf821118051b23bc28f6d2b884f . I think it _mostly_ but not _totally_ still applies.
        * Unpausing also requires the lock, probably. Pausing does not. I'll have to think about error recovery.
    * You can (un)pause execution of tcode with requests. While paused, you can also cancel the currently-running command, which basically does the same thing as if the server had hit an error mid-command.
        * The cancel takes effect at the next pause gate, or in a few other spots maybe. Not instant (yet).
    * While execution is unpaused, the servicer iterates:
        * Send EVT_TCODE_STARTED(ID of next instruction).
        * Try to execute it. Wait for it to finish or fail.
            * If the command fails, pause the servicer, and leave the command on top of to-be-executed.
            * If the command succeeds, pop it from to-be-executed, and push it to finished-executing.
        * Send out the success or failure on the EVT_TCODE_EXECUTED stream.
* Eventually, we'll want ways to observe and modify servicer state, e.g. for recovering failed protocols, but that's for the future. Hopefully this design at least doesn't get in the way of that.
* The current user_input_request y/n prompt is only used for manually calibrating labware with an 8ch pipette, which is no longer used, so we can get rid of it.


First step (done):
* Implement sensor feedback, compatible with current TCode API.
    * In Aceta, start with `dev/real_time_jog` branch for the socket.io connection infrastructure and locking, but strip out everything that's for the first rt protocol design.
    * Write EVT_FTS, and the cmd+resp for subscribing to a stream.
    * Write a Python program that repeatedly picks up a plate, until the FTS hits some threshold (plate too light), then pauses the servicer. Uses the same old tcode API that the scripts in `tcode-api/scripts` use, for everything except data feedback.

Second step (done):
* Get rid of manual 8ch pipette labware calibration, and user_input_request.
* Add EVT_TCODE_EXECUTED.
* Add EVT_SERVER_ERROR.

Third step (done):
* SiLA passthrough.  See sila_passthrough_design_sketch.md.
    * Test against the official SiLA interoperability test server.
    * Test against the microbalance.

Fourth step (in progress):
* New TCode queues. The ability to validate, schedule, and run TCode using only socket.io. Also pause and unpause.
* Currently, we have one copy of state that's "at" the end of the queue. We should now store two: one with every scheduled command, and one with only commands finished so far. That way, wiping queued commands is just resetting one to the other, modulo the currently-running command.
* Also, when a client sends a chunk of tcode, copy, edit, and swap on commit, so it's atomic if it fails.
    * Except CREATE_ and ADD_, which we don't try to undo.
* Add REQs to clear the state between runs, equivalent to clear_schedule, clear_labware, clear_tcode_resolution, clear_tf_tree_history, discover_fleet.
    * Currently I think there's no way to clear resolved tools. Probably want to add that.
* Add the ability to cancel the currently-running tcode command.
    * Right now, if we pause partway thru a command, clearing the queue doesn't cancel the rest of that command, though it _does_ reset the validation state to as if it hadn't happened yet.
    * When we do this, fix a (hypothetical, untested) bug in Aceta's scheduler: `mark_queued_operation_as_completed` pops whatever is at the head of the queue, not necessarily the command that just ran. If a client clears the queue and schedules B while A is still running, then when A finishes, B gets marked as completed without running. Fix: pass in the command ID, and only pop if it matches.
    * State management is _not_ perfect. E.g. we don't yet have a way to know if there's a plate in the gripper. Just don't get _worse_ than what's already implemented.
* Drop Operation.resulting_state; it's unused and subtly wrong.

Potential further developments:
* JavaScript / TypeScript client.
* TCode command WAIT_FOR_SIGNAL, waits until REQ_FINISH_WAIT.
* State tracking. Maybe send the entire transform tree over socket.io?
* "Illegal" actions for recovery, e.g. powering off the flange, or moving a pipette before homing it.
    * CAN passthrough is a hacky version of this, but I think I'd rather have more distinct actions.
* Client CLI.
